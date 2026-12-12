"""Láminas A1 (841x594 mm) con marco 20..831 x 10..584 y rótulo ROTULO_ANDES (180x84) en (651, 10).
Zona útil: todo el marco excepto el rótulo (x > 651, y < 94)."""
from collections import defaultdict
from ezdxf.enums import TextEntityAlignment as TA
from . import nsr

GREEN = 287285  # color verde de las bandas de título de tablas (true color)


class Laminas:
    def __init__(self, doc, atributos, total):
        self.doc, self.att, self.total = doc, atributos, total
        self.n = 0

    def nueva(self, nombre, t1, t2, esc):
        self.n += 1
        lay = self.doc.layouts.new(nombre)
        lay.page_setup(size=(841, 594), margins=(0, 0, 0, 0), units='mm', offset=(0, 0), rotation=0, scale=1)
        lay.add_lwpolyline([(20, 10), (831, 10), (831, 584), (20, 584)], close=True, dxfattribs={'layer': 'ROT-MARCO', 'const_width': 0.5})
        a = dict(self.att)
        a.update(TITULO1=t1, TITULO2=t2, ESCALA=esc, PLANO=nombre, HOJA=f'{self.n:02d} DE {self.total:02d}')
        lay.add_auto_blockref('ROTULO_ANDES', (651, 10), a, dxfattribs={'layer': 'ROT-MARCO'})
        return lay

    @staticmethod
    def vp(lay, cx, cy, w, h, mcx, mcy, esc):
        v = lay.add_viewport(center=(cx, cy), size=(w, h), view_center_point=(mcx, mcy), view_height=h * esc / 1000.0,
                             dxfattribs={'layer': 'P-VIEWPORT'})
        v.dxf.flags = v.dxf.flags | 16384   # bloqueado
        return v

    @staticmethod
    def PT(lay, s, x, y, h=2.5, al=TA.BOTTOM_LEFT, style='ANDES', color=None):
        t = lay.add_text(str(s), height=h, dxfattribs={'layer': 'TABLA', 'style': style})
        if color is not None:
            t.dxf.color = color
        t.set_placement((x, y), align=al)
        return t

    @staticmethod
    def PM(lay, s, x, y, w, h=2.2):
        m = lay.add_mtext(s, dxfattribs={'layer': 'TABLA', 'style': 'ANDES', 'char_height': h, 'width': w})
        m.set_location((x, y), attachment_point=1)
        return m

    def banda(self, lay, x, y, w, titulo, hb=6.4):
        hh = lay.add_hatch(dxfattribs={'layer': 'TABLA'})
        hh.paths.add_polyline_path([(x, y - hb), (x + w, y - hb), (x + w, y), (x, y)], is_closed=True)
        hh.set_solid_fill(color=94)
        hh.dxf.true_color = GREEN
        self.PT(lay, titulo, x + 2.0, y - hb + 1.6, 2.6, style='ARIAL_B', color=7)

    def tabla(self, lay, x, y, titulo, heads, rows, ws, rh=5.0, th=2.0):
        W = sum(ws)
        self.banda(lay, x, y, W, titulo)
        y0 = y - 6.4
        n = len(rows) + 1
        lay.add_lwpolyline([(x, y0 - n * rh), (x + W, y0 - n * rh), (x + W, y0), (x, y0)], close=True, dxfattribs={'layer': 'TABLA'})
        for i in range(1, n):
            lay.add_line((x, y0 - i * rh), (x + W, y0 - i * rh), dxfattribs={'layer': 'TABLA'})
        cx = x
        for j, w in enumerate(ws):
            if j:
                lay.add_line((cx, y0), (cx, y0 - n * rh), dxfattribs={'layer': 'TABLA'})
            self.PT(lay, heads[j], cx + w / 2, y0 - rh / 2, th, TA.MIDDLE_CENTER, 'ARIAL_B')
            for i, r in enumerate(rows, 1):
                self.PT(lay, r[j], cx + w / 2, y0 - rh * (i + 0.5), th, TA.MIDDLE_CENTER)
            cx += w
        return y0 - n * rh

    def notas(self, lay, x, y, w, titulo, texto, h=2.1):
        self.banda(lay, x, y, w, titulo)
        self.PM(lay, texto, x + 2.0, y - 8.6, w - 4.0, h)

    def titulo_vista(self, lay, x, y, s, sub=''):
        self.PT(lay, s, x, y, 4.0, TA.MIDDLE_CENTER, 'ARIAL_B')
        w = len(s) * 1.45
        lay.add_line((x - w, y - 3.0), (x + w, y - 3.0), dxfattribs={'layer': 'TABLA'})
        if sub:
            self.PT(lay, sub, x, y - 5.8, 2.4, TA.MIDDLE_CENTER)


def cartilla(barras):
    """agrupa (marca, cant, #, L, forma) -> filas y resumen por diámetro (kg)"""
    rows, res = [], defaultdict(float)
    for m, c, b, L, f in barras:
        kg = c * L * nsr.PESO[b]
        rows.append((m, c, f'#{b}', f'{L:.2f}', f, f'{kg:.1f}'))
        res[b] += kg
    return rows, dict(sorted(res.items()))
