"""Primitivas de dibujo sobre ezdxf. Modelo en metros; papel en mm.

Reglas de compatibilidad AutoCAD aprendidas:
  * Partir SIEMPRE de la plantilla Andes (plantilla/ANDES_A1.dxf, AC1032 guardada antes por AutoCAD/ezdxf
    sin entidades de proxy). No portar DXF convertidos desde DWG con libredwg.
  * Cotas: dibujarlas como líneas + ticks a 45° + texto (función cota) — los DIMENSION se redondean
    distinto según el dimstyle del archivo destino.
  * Nada de fuentes SHX externas: estilos ANDES / ANDES_B / ARIAL / ARIAL_B de la plantilla.
"""
import math
import ezdxf
from ezdxf.enums import TextEntityAlignment as TA

CAPAS = {  # nombre: (color ACI, tipo de línea, grosor 1/100 mm)
    'S-EJES': (8, 'CENTER', 13), 'S-EJES-TXT': (7, 'CONTINUOUS', 18), 'S-COTA': (3, 'CONTINUOUS', 13),
    'S-COLUMNA': (1, 'CONTINUOUS', 35), 'S-HATCH-COL': (8, 'CONTINUOUS', 9), 'S-VIGA': (4, 'CONTINUOUS', 25),
    'S-VIGA-OCULTA': (4, 'DASHED', 18), 'S-LOSA': (7, 'CONTINUOUS', 18), 'S-HATCH-LOSA': (9, 'CONTINUOUS', 9),
    'S-VACIO': (8, 'CONTINUOUS', 13), 'S-ZAPATA': (5, 'DASHED', 25), 'S-AMARRE': (6, 'DASHED', 25),
    'S-ETIQ': (7, 'CONTINUOUS', 18), 'S-TEXTO': (7, 'CONTINUOUS', 18), 'S-TITULO': (7, 'CONTINUOUS', 35),
    'S-NIVEL': (2, 'CONTINUOUS', 13), 'S-CONCRETO': (7, 'CONTINUOUS', 30), 'S-TERRENO': (8, 'CONTINUOUS', 13),
    'S-DESP-CAJON': (8, 'CONTINUOUS', 25), 'S-DESP-APOYO': (8, 'DASHED', 13), 'S-DESP-BARRA': (1, 'CONTINUOUS', 40),
    'S-DESP-BASTON': (6, 'CONTINUOUS', 40), 'S-DESP-ESTRIBO': (2, 'CONTINUOUS', 18), 'S-DESP-SECCION': (7, 'CONTINUOUS', 25),
    'P-VIEWPORT': (8, 'CONTINUOUS', 9), 'TABLA': (7, 'CONTINUOUS', 18),
}


class Dib:
    def __init__(self, doc):
        self.doc, self.msp = doc, doc.modelspace()
        for lt in ('CENTER', 'DASHED'):
            if lt not in doc.linetypes:
                doc.linetypes.add(lt, pattern={'CENTER': [2.0, 1.25, -0.25, 0.25, -0.25], 'DASHED': [0.75, 0.5, -0.25]}[lt])
        for n, (c, lt, lw) in CAPAS.items():
            if n not in doc.layers:
                doc.layers.add(n, color=c, linetype=lt, lineweight=lw)
        self.ST = 'ANDES' if 'ANDES' in doc.styles else 'Standard'
        self.STB = 'ANDES_B' if 'ANDES_B' in doc.styles else self.ST
        self.barras = []   # cartilla: (marca, cantidad, #, longitud, forma)

    # ---------------------------------------------------------------- básicas
    def L(self, p, q, layer='S-TEXTO', color=None, lt=None, ltscale=None, w=None):
        a = {'layer': layer}
        if color is not None: a['color'] = color
        if lt: a['linetype'] = lt
        if ltscale: a['ltscale'] = ltscale
        if w is not None:
            return self.msp.add_lwpolyline([p, q], dxfattribs=dict(a, const_width=w))
        return self.msp.add_line(p, q, dxfattribs=a)

    def PL(self, pts, layer, close=False, color=None, w=None, lt=None, ltscale=None):
        a = {'layer': layer}
        if color is not None: a['color'] = color
        if w is not None: a['const_width'] = w
        if lt: a['linetype'] = lt
        if ltscale: a['ltscale'] = ltscale
        return self.msp.add_lwpolyline(pts, close=close, dxfattribs=a)

    def rect(self, x0, y0, x1, y1, layer, **k):
        return self.PL([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layer, close=True, **k)

    def T(self, s, x, y, h=0.1, al=TA.MIDDLE_CENTER, layer='S-ETIQ', bold=False, color=None, rot=0):
        a = {'layer': layer, 'style': self.STB if bold else self.ST, 'rotation': rot}
        if color is not None: a['color'] = color
        t = self.msp.add_text(str(s), height=h, dxfattribs=a)
        t.set_placement((x, y), align=al)
        return t

    def MT(self, s, x, y, w, h=0.1, layer='S-TEXTO'):
        m = self.msp.add_mtext(s, dxfattribs={'layer': layer, 'style': self.ST, 'char_height': h, 'width': w})
        m.set_location((x, y), attachment_point=1)
        return m

    def solido(self, pts, layer, color=None):
        hh = self.msp.add_hatch(color=color or 8, dxfattribs={'layer': layer})
        hh.paths.add_polyline_path(pts, is_closed=True)
        return hh

    def patron(self, pts, layer, pat='ANSI31', esc=0.02, ang=0, color=None):
        hh = self.msp.add_hatch(color=color or 8, dxfattribs={'layer': layer})
        hh.paths.add_polyline_path(pts, is_closed=True)
        hh.set_pattern_fill(pat, scale=esc, angle=ang)
        return hh

    def punto(self, x, y, r):
        hh = self.msp.add_hatch(color=1, dxfattribs={'layer': 'S-DESP-BARRA'})
        hh.paths.add_edge_path().add_arc((x, y), r, 0, 360)
        self.msp.add_circle((x, y), r, dxfattribs={'layer': 'S-DESP-BARRA'})

    def rbox(self, x0, y0, x1, y1, r, layer):
        bg = math.tan(math.radians(22.5))
        pts = [(x0 + r, y0, 0, 0, 0), (x1 - r, y0, 0, 0, bg), (x1, y0 + r, 0, 0, 0), (x1, y1 - r, 0, 0, bg),
               (x1 - r, y1, 0, 0, 0), (x0 + r, y1, 0, 0, bg), (x0, y1 - r, 0, 0, 0), (x0, y0 + r, 0, 0, bg)]
        self.msp.add_lwpolyline(pts, format='xyseb', close=True, dxfattribs={'layer': layer})

    # ---------------------------------------------------------------- cotas manuales
    def cota(self, p1, p2, off, txt=None, h=0.08, tick=None, layer='S-COTA', ext=True):
        """cota alineada p1-p2 desplazada `off` (positivo a la izquierda del vector p1→p2)."""
        (x1, y1), (x2, y2) = p1, p2
        dx, dy = x2 - x1, y2 - y1
        ln = math.hypot(dx, dy)
        if ln < 1e-6:
            return
        ux, uy = dx / ln, dy / ln
        nx, ny = -uy, ux
        a = (x1 + nx * off, y1 + ny * off); b = (x2 + nx * off, y2 + ny * off)
        tk = tick or h * 0.5
        self.L(a, b, layer)
        if ext:
            sg = 1 if off >= 0 else -1
            self.L((x1 + nx * sg * 0.02, y1 + ny * sg * 0.02), (a[0] + nx * sg * tk, a[1] + ny * sg * tk), layer)
            self.L((x2 + nx * sg * 0.02, y2 + ny * sg * 0.02), (b[0] + nx * sg * tk, b[1] + ny * sg * tk), layer)
        for (px, py) in (a, b):
            self.L((px - (ux + nx) * tk * 0.7, py - (uy + ny) * tk * 0.7), (px + (ux + nx) * tk * 0.7, py + (uy + ny) * tk * 0.7), layer, color=7)
        ang = math.degrees(math.atan2(dy, dx))
        if ang > 90.01 or ang < -89.99:
            ang += 180
        mx, my = (a[0] + b[0]) / 2 + nx * h * 0.75 * (1 if off >= 0 else -1), (a[1] + b[1]) / 2 + ny * h * 0.75 * (1 if off >= 0 else -1)
        self.T(txt if txt is not None else f'{ln:.2f}', mx, my, h, layer=layer, rot=ang)

    def cota_h(self, x1, x2, y, yl, txt=None, h=0.08):
        """horizontal: puntos a la altura y, línea de cota en yl"""
        self.cota((x1, y), (x2, y), yl - y, txt, h)

    def cota_v(self, y1, y2, x, xl, txt=None, h=0.08):
        self.cota((x, y1), (x, y2), x - xl, txt, h)

    # ---------------------------------------------------------------- símbolos
    def burbuja(self, x, y, lab, r=0.30, layer='S-EJES-TXT'):
        self.msp.add_circle((x, y), r, dxfattribs={'layer': layer})
        self.T(lab, x, y, r * (0.9 if len(lab) < 3 else 0.6), layer=layer, bold=True)

    def nivel(self, x, y, txt, h=0.10, lado=1):
        s = h * 0.9
        self.PL([(x, y), (x - s * 0.6, y + s), (x + s * 0.6, y + s)], 'S-NIVEL', close=True)
        self.L((x, y), (x + lado * h * 9, y), 'S-NIVEL')
        self.T(txt, x + lado * h * 1.0, y + s + h * 0.25, h, al=TA.BOTTOM_LEFT if lado > 0 else TA.BOTTOM_RIGHT, layer='S-NIVEL')

    def titulo(self, x, y, s, sub=None, h=0.25):
        self.T(s, x, y, h, layer='S-TITULO', bold=True)
        w = len(s) * h * 0.95 / 2
        self.L((x - w, y - h * 0.9), (x + w, y - h * 0.9), 'S-TITULO', w=h * 0.08)
        self.L((x - w, y - h * 1.15), (x + w, y - h * 1.15), 'S-TITULO')
        if sub:
            self.T(sub, x, y - h * 1.75, h * 0.55, layer='S-TITULO')


def abrir_plantilla(path):
    from ezdxf import recover
    doc, aud = recover.readfile(path)
    return doc
