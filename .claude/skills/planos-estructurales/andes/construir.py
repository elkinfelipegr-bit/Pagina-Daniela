"""Construye el juego de planos estructurales completo de una edificación aporticada (DMO/DES) a partir de:
   * modelo ETABS (.e2k)  — geometría, secciones, losas, vacíos
   * libro de diseño ANDES (.xlsx) — refuerzo de vigas, cortante, columnas, zapatas, escalera, columnetas
   * proyecto.json — datos del proyecto y decisiones de dibujo
   * rotulo.json (local, NO se versiona) — nombres/matrículas/cliente para el rótulo

Uso:
  python -m andes.construir proyecto.json modelo.e2k diseño.xlsx salida.dxf [--rotulo rotulo.json]
"""
import sys, json, argparse, os
from . import cad, nsr, vigas as V, plantas as P, detalles as DT
from .e2k import leer_e2k
from .excel_andes import leer_libro, norm_piso
from .laminas import Laminas, cartilla

AQUI = os.path.dirname(os.path.abspath(__file__))
PLANTILLA = os.path.join(AQUI, '..', 'plantilla', 'ANDES_A1.dxf')


def nivel_txt(z):
    return f'N+{z:.2f}'


def construir(cfg, e2k, xlsx, out, rotulo=None):
    m = leer_e2k(e2k)
    x = leer_libro(xlsx)
    avisos = list(cfg.get('avisos', []))
    doc = cad.abrir_plantilla(cfg.get('plantilla', PLANTILLA))
    D = cad.Dib(doc)
    pisos = [p['nombre'] for p in m['pisos'][1:]]
    elev = {p['nombre']: p['elev'] for p in m['pisos']}
    # ------------------------------------------------ vigas: ejes continuos y nombres
    cad_ = V.ejes_de_vigas(m, x['vigas'], x['cortante'], pisos)
    faltan = sorted({(c['piso'], t['id']) for c in cad_ for t in c['tramos'] if (norm_piso(c['piso']), t['id']) not in x['vigas']})
    if faltan:
        avisos.append(f'Vigas sin refuerzo en el Excel (se usó 2#4): {faltan}')
    grupos = V.agrupar(cad_)
    grupos.sort(key=lambda g: (min(pisos.index(c['piso']) for c in g), g[0]['dir'], g[0]['c']))
    nombres = {}
    Bs = []
    for i, g in enumerate(grupos, 1):
        nm = f'V-{i}'
        nv = ' / '.join(nivel_txt(elev[c['piso']]) for c in g)
        B = V.preparar(g, nm, m['grid_x'], m['grid_y'], nv, x['cortante'])
        Bs.append(B)
        for c in g:
            for t in c['tramos']:
                nombres[(c['piso'], t['id'])] = nm
    # ------------------------------------------------ plantas en el modelo
    SEP = 22.0
    x0, y0, x1, y1 = P.extents(m)
    cx_pl, cy_pl = (x0 + x1) / 2, (y0 + y1) / 2
    zap = cfg['zapata']; ama = cfg['amarre']
    zap_de = {c['id']: {'tipo': zap['nombre'], 'L': zap['L'], 'B': zap['B']} for c in m['columnas']}
    P.ejes(D, m, 0, 0)
    links = P.cimentacion(D, m, 0, 0, zap_de, ama)
    for k, piso in enumerate(pisos, 1):
        ox = k * SEP
        P.ejes(D, m, ox, 0)
        P.losa(D, [l for l in m['losas'] if l['piso'] == piso], [h for h in m['huecos'] if h['piso'] == piso], ox, 0,
               cfg['losa']['rotulo'])
        P.vigas(D, [v for v in m['vigas'] if v['piso'] == piso], ox, 0, {k_[1]: n for k_, n in nombres.items() if k_[0] == piso})
        P.columnas(D, [c for c in m['columnas'] if c['piso'] == piso], ox, 0)
    # ------------------------------------------------ despieces de vigas (columnas de ~20 m)
    DX0, DY0 = 200.0, 0.0
    HB_ = V.HB
    colw, rowh, HSEP = 20.0, 3.45, 60.0
    filas = cfg.get('despieces_por_columna', 7)
    pos = []
    for i, B in enumerate(Bs):
        hoja, r = divmod(i, 2 * filas)
        col, fila = divmod(r, filas)
        ox = DX0 + hoja * HSEP + col * colw
        oy = DY0 - fila * rowh
        V.despiece(D, ox, oy, B)
        pos.append((hoja, B['name']))
    n_hojas_v = (len(Bs) - 1) // (2 * filas) + 1
    # ------------------------------------------------ columnas
    cols_x = sorted(x['columnas'], key=lambda c: ['PISO 2', 'PISO 3', 'CUBIERTA'].index(c['piso']) if c['piso'] in ('PISO 2', 'PISO 3', 'CUBIERTA') else 9)
    tramos = []
    for p in pisos:
        cx_ = next((c for c in cols_x if c['piso'] == norm_piso(p)), cols_x[-1])
        ext = None
        if cx_.get('extra'):
            r = nsr.parse_ref(cx_['extra'].replace('+', ''))
            ext = (r[0], r[1]) if r else None
        if norm_piso(p) in cfg.get('columna_extra', {}):
            r = nsr.parse_ref(cfg['columna_extra'][norm_piso(p)]); ext = (r[0], r[1])
        tramos.append({'n': cx_['n'], 'bar': cx_['barra'], 'extra': ext, 'Lo': max(cx_.get('Lo') or 0.5, 0.50),
                       'So': round(min(cx_.get('So') or 0.10, 0.10), 2), 'Sc': cfg['columna'].get('s_centro', 0.20)})
    bcol = m['columnas'][0]['b']
    niveles = [(nivel_txt(elev[p]), elev[p]) for p in pisos]
    hv = max(v['h'] for v in m['vigas'])
    EX, EY = 0.0, -40.0
    D.barras += DT.elevacion_columna(D, EX, EY, niveles, cfg['z_fundacion'], zap['h'], tramos, hv, bcol, 3, 'C-1', len({c['id'] for c in m['columnas']}),
                                     hl_amarre=(ama['z_sup'], ama['h']))
    for k, (p, t) in enumerate(zip(pisos, tramos)):
        DT.seccion_columna(D, EX + 4.0 + k * 1.6, EY + 7.5, bcol, bcol, t['n'], t['bar'], 3, t['extra'], f'SECCIÓN {nivel_txt(elev[p])}',
                           esc=2.0, sub=f'Lo={t["Lo"]:.2f}  So={t["So"]:.2f}')
    # zapata + amarre
    nz, bz, sz = nsr.parse_ref(zap['ref'])
    DT.zapata(D, EX + 4.6, EY + 1.6, zap['L'], zap['B'], zap['h'], nz, bz, sz, bcol, zap['nombre'], cfg['z_fundacion'], tramos[0]['n'], tramos[0]['bar'])
    D.barras.append((f"{zap['nombre']}", 2 * nz * len(zap_de), bz, nsr.r05(zap['L'] - 2 * nsr.REC_ZAP + 2 * 0.15), 'U'))
    na, ba, _ = nsr.parse_ref(ama['ref'])
    for k_, (ca, cb, eje) in enumerate(links, 1):
        luz = abs(cb[eje] - ca[eje])
        D.barras.append((f"{ama['nombre']}-{k_}-L", na, ba, nsr.r05(luz + 2 * 0.30), 'L'))
        D.barras.append((f"{ama['nombre']}-{k_}-E", int((luz - bcol) / ama['s']) + 1, 3, nsr.long_estribo(ama['b'], ama['h'], 3)[0], 'E'))
    DT.viga_seccion(D, EX + 9.6, EY + 1.8, ama['b'], ama['h'], na // 2, ba, na - na // 2, ba, 3, ama['s'], f"{ama['nombre']} ({ama['b']:.2f}x{ama['h']:.2f})")
    # losa, escalera, columnetas
    DT.losa_maciza(D, EX + 14.0, EY + 8.6, cfg['losa']['e'], cfg['losa']['inf'], cfg['losa']['sup'], hv=hv)
    es = x.get('escalera') or {}
    if es:
        DT.escalera(D, EX + 14.0, EY + 3.2, es['nch'] // 2 + (es['nch'] % 2), es['ch'], es['hu'], es['e'], es['ancho'], es['ppal'], es['temp'])
    ct = x.get('columnetas') or {}
    if ct:
        DT.columneta(D, EX + 21.0, EY + 8.5, ct['b'], ct['h'], ct['fachada'], 2, ct.get('So', 0.10), ct.get('Lo', 0.5), ct['conector'], 'COLUMNETA FACHADA')
        DT.columneta(D, EX + 22.6, EY + 8.5, ct['b'], ct['h'], ct['particion'], 2, ct.get('So', 0.10), ct.get('Lo', 0.5), ct['conector'], 'COLUMNETA PARTICIÓN')
    # ------------------------------------------------ láminas
    total = 3 + n_hojas_v
    att = dict(cfg.get('rotulo', {}))
    if rotulo:
        att.update(json.load(open(rotulo, encoding='utf-8')))
    LM = Laminas(doc, att, total)
    # EST-101 cimentación
    l1 = LM.nueva('EST-101', 'PLANTA DE CIMENTACIÓN', 'DETALLES DE ZAPATAS, AMARRES Y COLUMNAS', 'INDICADAS')
    LM.vp(l1, 165, 300, 270, 520, cx_pl, cy_pl, 50)
    LM.titulo_vista(l1, 165, 36, 'PLANTA DE CIMENTACIÓN', 'ESCALA 1:50')
    LM.vp(l1, 350, 430, 110, 270, EX + 0.6, EY + 3.85, 50)
    LM.titulo_vista(l1, 350, 285, 'ELEVACIÓN COLUMNA TÍPICA', 'ESCALA 1:50')
    LM.vp(l1, 580, 505, 260, 125, EX + 5.6, EY + 7.0, 20)
    LM.titulo_vista(l1, 580, 438, 'SECCIONES DE COLUMNA', 'ESCALA 1:20')
    LM.vp(l1, 595, 370, 260, 100, EX + 7.25, EY + 1.25, 25)
    LM.titulo_vista(l1, 595, 315, 'ZAPATA Y VIGA DE AMARRE', 'ESCALA 1:25')
    rows = [(zap['nombre'], f"{zap['L']:.2f} x {zap['B']:.2f}", f"{zap['h']:.2f}", zap['ref'], zap['ref'], str(len(zap_de)))]
    yb = LM.tabla(l1, 445, 300, 'CUADRO DE ZAPATAS', ['TIPO', 'L x B (m)', 'h (m)', 'REF. // L', 'REF. // B', 'CANT.'], rows, [22, 30, 18, 38, 38, 18])
    rows = [(norm_piso(p), f'{bcol:.2f}x{bcol:.2f}', f"{t['n']}#{t['bar']}" + (f" + {t['extra'][0]}#{t['extra'][1]}" if t['extra'] else ''),
             f"E#3 c/{t['So']:.2f} en Lo={t['Lo']:.2f}", f"c/{t['Sc']:.2f}") for p, t in zip(pisos, tramos)]
    yb = LM.tabla(l1, 445, yb - 8, 'CUADRO DE COLUMNAS (C1 a C13)', ['PISO', 'SECCIÓN', 'LONGITUDINAL', 'CONFINAMIENTO', 'CENTRO'], rows, [26, 24, 40, 50, 24])
    LM.notas(l1, 445, yb - 8, 380, 'NOTAS GENERALES', cfg['notas_generales'], h=2.0)
    # EST-102 plantas
    l2 = LM.nueva('EST-102', 'PLANTAS ESTRUCTURALES', ' / '.join(nivel_txt(elev[p]) for p in pisos), '1:50')
    for k, p in enumerate(pisos):
        cxp = 135 + k * 245
        LM.vp(l2, cxp, 320, 235, 470, SEP * (k + 1) + cx_pl, cy_pl, 50)
        LM.titulo_vista(l2, cxp, 70, f'PLANTA ESTRUCTURAL {nivel_txt(elev[p])}', f'({norm_piso(p)}) ESCALA 1:50')
    LM.notas(l2, 30, 52, 600, 'CONVENCIONES Y NOTAS DE PLANTA', cfg['notas_planta'], h=2.0)
    # EST-103 detalles
    l3 = LM.nueva('EST-103', 'DETALLES TÍPICOS', 'PLACA MACIZA, ESCALERA Y COLUMNETAS', 'INDICADAS')
    LM.vp(l3, 230, 440, 380, 220, EX + 15.6, EY + 8.2, 20)
    LM.titulo_vista(l3, 230, 320, 'CORTE TÍPICO PLACA MACIZA', 'ESCALA 1:20')
    LM.vp(l3, 230, 175, 380, 230, EX + 15.2, EY + 3.5, 20)
    LM.titulo_vista(l3, 230, 50, 'ESCALERA', 'ESCALA 1:20')
    LM.vp(l3, 570, 470, 230, 150, EX + 21.8, EY + 8.4, 20)
    LM.titulo_vista(l3, 570, 385, 'COLUMNETAS DE MAMPOSTERÍA', 'ESCALA 1:20')
    LM.notas(l3, 445, 370, 380, 'NOTAS DE DETALLES', cfg['notas_detalles'], h=2.0)
    # despieces
    rows, res = cartilla(D.barras)
    for h in range(n_hojas_v):
        nm = f'EST-{104 + h}'
        lv = LM.nueva(nm, 'DESPIECE DE VIGAS', f'HOJA {h + 1} DE {n_hojas_v}', '1:50')
        top_, bot_ = DY0 + HB_ + 1.10, DY0 - (filas - 1) * rowh - 0.60
        LM.vp(lv, 425, 584 - (top_ - bot_) * 10 - 2, 802, (top_ - bot_) * 20, DX0 + h * HSEP + (colw + 19.1 - 1.6) / 2, (top_ + bot_) / 2, 50)
        LM.titulo_vista(lv, 330, 70, 'DESPIECE DE VIGAS', 'ESCALA 1:50')
        rr = [(f'#{b}', f'{kg:,.0f}') for b, kg in res.items()] + [('TOTAL', f'{sum(res.values()):,.0f}')]
        if h == n_hojas_v - 1:
            yb = LM.tabla(lv, 30, 92, 'RESUMEN DE ACERO (kg) — TODO EL PROYECTO', ['BARRA', 'PESO (kg)'], rr, [45, 55])
        LM.notas(lv, 420, 92, 225, 'NOTAS DE DESPIECE', cfg['notas_despiece'], h=1.8)
    doc.layouts.delete('PLANTILLA')
    doc.saveas(out)
    with open(os.path.splitext(out)[0] + '_cartilla.csv', 'w', encoding='utf-8') as f:
        f.write('marca;cantidad;barra;longitud_m;forma;peso_kg\n')
        for r in rows:
            f.write(';'.join(map(str, r)) + '\n')
    return {'avisos': avisos, 'vigas': [(B['name'], B['nivel'], B['ubic']) for B in Bs], 'acero': res, 'hojas': total}


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('proyecto'); ap.add_argument('e2k'); ap.add_argument('xlsx'); ap.add_argument('salida')
    ap.add_argument('--rotulo')
    a = ap.parse_args()
    cfg = json.load(open(a.proyecto, encoding='utf-8'))
    r = construir(cfg, a.e2k, a.xlsx, a.salida, a.rotulo)
    print(json.dumps(r, indent=1, ensure_ascii=False, default=str))
