"""Plantas estructurales (entrepisos/cubierta) y planta de cimentación. Modelo en m, origen (ox, oy)."""
from ezdxf.enums import TextEntityAlignment as TA

TOL = 0.02


def extents(modelo):
    xs = [p[0] for p in modelo['puntos'].values()]; ys = [p[1] for p in modelo['puntos'].values()]
    return min(xs), min(ys), max(xs), max(ys)


def ejes(D, modelo, ox, oy, sal=1.6, r=0.30):
    x0, y0, x1, y1 = extents(modelo)
    for c, lab in modelo['grid_x']:
        D.L((ox + c, oy + y0 - sal + r), (ox + c, oy + y1 + sal - r), 'S-EJES', ltscale=0.02)
        D.burbuja(ox + c, oy + y1 + sal, lab, r); D.burbuja(ox + c, oy + y0 - sal, lab, r)
    for c, lab in modelo['grid_y']:
        D.L((ox + x0 - sal + r, oy + c), (ox + x1 + sal - r, oy + c), 'S-EJES', ltscale=0.02)
        D.burbuja(ox + x0 - sal, oy + c, lab, r); D.burbuja(ox + x1 + sal, oy + c, lab, r)
    gx = [c for c, _ in modelo['grid_x']]; gy = [c for c, _ in modelo['grid_y']]
    yc = oy + y0 - sal - 0.75
    for a, b in zip(gx, gx[1:]):
        D.cota_h(ox + a, ox + b, oy + y0 - 0.3, yc, h=0.12)
    if len(gx) > 2:
        D.cota_h(ox + gx[0], ox + gx[-1], oy + y0 - 0.3, yc - 0.40, h=0.12)
    xc = ox + x1 + sal + 0.75
    for a, b in zip(gy, gy[1:]):
        D.cota_v(oy + a, oy + b, ox + x1 + 0.3, xc, h=0.12)
    D.cota_v(oy + gy[0], oy + gy[-1], ox + x1 + 0.3, xc + 0.45, h=0.12)
    # voladizos / bordes fuera de ejes
    if y0 < gy[0] - 0.05:
        D.cota_v(oy + y0, oy + gy[0], ox + x1 + 0.3, xc, h=0.12)


def columnas(D, cols, ox, oy, etiqueta=True, h_txt=0.14):
    for c in cols:
        b, h = c['b'] or 0.4, c['h'] or 0.4
        pts = [(ox + c['x'] - b / 2, oy + c['y'] - h / 2), (ox + c['x'] + b / 2, oy + c['y'] - h / 2),
               (ox + c['x'] + b / 2, oy + c['y'] + h / 2), (ox + c['x'] - b / 2, oy + c['y'] + h / 2)]
        D.solido(pts, 'S-HATCH-COL', color=8)
        D.PL(pts, 'S-COLUMNA', close=True)
        if etiqueta:
            D.T(c['id'], ox + c['x'] + b / 2 + 0.06, oy + c['y'] + h / 2 + 0.06, h_txt, al=TA.BOTTOM_LEFT, layer='S-ETIQ', color=1)


def vigas(D, vs, ox, oy, nombres=None, capa='S-VIGA', h_txt=0.13):
    """vs: tramos del modelo (un piso). nombres: {id_tramo: 'V-n'} para rotular por eje."""
    rot_hecho = set()
    for v in vs:
        b = v['b'] or 0.3
        if abs(v['yi'] - v['yj']) < TOL:
            a, c = sorted((v['xi'], v['xj'])); y = v['yi']
            D.L((ox + a, oy + y - b / 2), (ox + c, oy + y - b / 2), capa); D.L((ox + a, oy + y + b / 2), (ox + c, oy + y + b / 2), capa)
            mx, my, rot = (a + c) / 2, y + b / 2 + 0.06, 0
            al = TA.BOTTOM_CENTER
        else:
            a, c = sorted((v['yi'], v['yj'])); x = v['xi']
            D.L((ox + x - b / 2, oy + a), (ox + x - b / 2, oy + c), capa); D.L((ox + x + b / 2, oy + a), (ox + x + b / 2, oy + c), capa)
            mx, my, rot = x - b / 2 - 0.06, (a + c) / 2, 90
            al = TA.BOTTOM_CENTER
        nm = (nombres or {}).get(v['id'])
        if nm and nm not in rot_hecho or (nm and c - a > 2.5):
            rot_hecho.add(nm)
            D.T(f"{nm} ({b:.2f}x{v['h']:.2f})", ox + mx, oy + my, h_txt, al=al, rot=rot, layer='S-ETIQ', color=4)


def losa(D, losas, huecos, ox, oy, txt):
    for l in losas:
        pts = [(ox + x, oy + y) for x, y in l['poly']]
        D.PL(pts, 'S-LOSA', close=True)
    for hcz in huecos:
        pts = [(ox + x, oy + y) for x, y in hcz['poly']]
        D.PL(pts, 'S-VACIO', close=True)
        D.L(pts[0], pts[2], 'S-VACIO'); D.L(pts[1], pts[3], 'S-VACIO')
        cx = sum(p[0] for p in pts) / 4; cy = sum(p[1] for p in pts) / 4
        D.T('VACÍO', cx, cy + 0.15, 0.14, layer='S-VACIO', bold=True)
    # rótulo de la placa en el paño más grande sin vacío
    if losas:
        big = max(losas, key=lambda l: abs((l['poly'][2][0] - l['poly'][0][0]) * (l['poly'][2][1] - l['poly'][0][1])))
        cx = sum(p[0] for p in big['poly']) / len(big['poly']); cy = sum(p[1] for p in big['poly']) / len(big['poly'])
        D.T(txt, ox + cx, oy + cy, 0.13, layer='S-ETIQ', color=7)


def cimentacion(D, modelo, ox, oy, zap_de, amarre):
    """zap_de: {col_id: {'tipo','L','B'}}; amarre: dict(b, h, nombre)"""
    cols = [c for c in modelo['columnas'] if c['piso'] == modelo['pisos'][1]['nombre']]
    for c in cols:
        z = zap_de[c['id']]
        D.rect(ox + c['x'] - z['L'] / 2, oy + c['y'] - z['B'] / 2, ox + c['x'] + z['L'] / 2, oy + c['y'] + z['B'] / 2, 'S-ZAPATA',
               lt='DASHED', ltscale=0.03)
        D.T(z['tipo'], ox + c['x'] + z['L'] / 2 - 0.05, oy + c['y'] - z['B'] / 2 + 0.06, 0.13, al=TA.BOTTOM_RIGHT, color=5, layer='S-ETIQ')
    # vigas de amarre entre columnas alineadas consecutivas
    links = []
    for eje in ('x', 'y'):
        otro = 'y' if eje == 'x' else 'x'
        grupos = {}
        for c in cols:
            grupos.setdefault(round(c[otro], 2), []).append(c)
        for k, g in grupos.items():
            g.sort(key=lambda c: c[eje])
            for a, b in zip(g, g[1:]):
                links.append((a, b, eje))
    b = amarre['b']
    for a, c, eje in links:
        if eje == 'x':
            y = a['y']; x0, x1 = a['x'] + 0.2, c['x'] - 0.2
            D.L((ox + x0, oy + y - b / 2), (ox + x1, oy + y - b / 2), 'S-AMARRE', lt='DASHED', ltscale=0.02)
            D.L((ox + x0, oy + y + b / 2), (ox + x1, oy + y + b / 2), 'S-AMARRE', lt='DASHED', ltscale=0.02)
            D.T(amarre['nombre'], ox + (x0 + x1) / 2, oy + y + b / 2 + 0.06, 0.11, al=TA.BOTTOM_CENTER, color=6)
        else:
            x = a['x']; y0, y1 = a['y'] + 0.2, c['y'] - 0.2
            D.L((ox + x - b / 2, oy + y0), (ox + x - b / 2, oy + y1), 'S-AMARRE', lt='DASHED', ltscale=0.02)
            D.L((ox + x + b / 2, oy + y0), (ox + x + b / 2, oy + y1), 'S-AMARRE', lt='DASHED', ltscale=0.02)
            D.T(amarre['nombre'], ox + x - b / 2 - 0.06, oy + (y0 + y1) / 2, 0.11, al=TA.BOTTOM_CENTER, rot=90, color=6)
    columnas(D, cols, ox, oy)
    return links
