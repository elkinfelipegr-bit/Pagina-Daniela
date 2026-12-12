"""Vigas: (1) armado de ejes continuos a partir de los tramos del modelo; (2) despiece formato DV.

Formato DV (Juan Rey / Granada Sur / El Encanto / Minuto de Dios):
  cajón doble de esquinas redondeadas; a la izquierda NUMERO VIGA / SECCIÓN / NIVEL / CANTIDAD / UBICACIÓN;
  apoyos punteados con burbuja de eje; dos filas de cotas arriba (caras y ejes) y total abajo;
  una línea de barra superior y una inferior con ganchos y rótulo 'n#b L=…', traslapos T=…;
  bastones (si los hay) en capa S-DESP-BASTON; estribos por zona 'ne C./.10'; figura del estribo + total;
  sección; 'FLEJE: L=… | n UND'.
"""
import math
from collections import defaultdict
from ezdxf.enums import TextEntityAlignment as TA
from . import nsr

TOL = 0.02


# ============================================================ ejes continuos
def ejes_de_vigas(modelo, refuerzo, cortante, pisos_nombre):
    """modelo: salida de e2k.leer_e2k; refuerzo: excel['vigas'] {(PISO, etiqueta): {...}}
    devuelve lista de cadenas por piso"""
    from .excel_andes import norm_piso
    cadenas = []
    for piso in pisos_nombre:
        vs = [v for v in modelo['vigas'] if v['piso'] == piso]
        cols = [c for c in modelo['columnas'] if c['piso'] == piso]
        lines = defaultdict(list)
        for v in vs:
            if abs(v['yi'] - v['yj']) < TOL:
                key = ('X', round(v['yi'], 3)); a, b = sorted((v['xi'], v['xj']))
            elif abs(v['xi'] - v['xj']) < TOL:
                key = ('Y', round(v['xi'], 3)); a, b = sorted((v['yi'], v['yj']))
            else:
                continue
            lines[key].append((a, b, v))
        for (d, c), segs in lines.items():
            segs.sort(key=lambda t: t[0])
            chains, cur = [], [segs[0]]
            for s in segs[1:]:
                if abs(s[0] - cur[-1][1]) < TOL:
                    cur.append(s)
                else:
                    chains.append(cur); cur = [s]
            chains.append(cur)
            for ch in chains:
                a0, a1 = ch[0][0], ch[-1][1]
                sup = []
                for col in cols:
                    pc = col['x'] if d == 'X' else col['y']; oc = col['y'] if d == 'X' else col['x']
                    if abs(oc - c) < TOL and a0 - TOL <= pc <= a1 + TOL:
                        w = col['b'] if d == 'X' else col['h']
                        sup.append({'s': pc, 'w': w or 0.4, 'col': col['id']})
                for v in vs:
                    if d == 'X' and abs(v['xi'] - v['xj']) < TOL:
                        pc, lo, hi = v['xi'], *sorted((v['yi'], v['yj']))
                    elif d == 'Y' and abs(v['yi'] - v['yj']) < TOL:
                        pc, lo, hi = v['yi'], *sorted((v['xi'], v['xj']))
                    else:
                        continue
                    if a0 - TOL <= pc <= a1 + TOL and lo - TOL <= c <= hi + TOL:
                        if not any(abs(s['s'] - pc) < 0.05 for s in sup):
                            sup.append({'s': pc, 'w': v['b'] or 0.3, 'col': None, 'viga': v['id']})
                sup.sort(key=lambda s: s['s'])
                tramos = []
                for (a, b, v) in ch:
                    r = refuerzo.get((norm_piso(piso), v['id']), {})
                    tramos.append({'id': v['id'], 'a': a, 'b': b, 'sup': r.get('sup', (2, 4)), 'inf': r.get('inf', (2, 4)),
                                   'sec': v['sec'], 'bw': v['b'], 'h': v['h']})
                cadenas.append({'piso': piso, 'dir': d, 'c': c, 'a0': a0, 'a1': a1, 'apoyos': sup, 'tramos': tramos,
                                'b': ch[0][2]['b'], 'h': ch[0][2]['h'], 'sec': ch[0][2]['sec']})
    return cadenas


def firma(ch):
    return (ch['dir'], round(ch['c'], 2), round(ch['a0'], 2), round(ch['a1'], 2),
            tuple((round(s['s'], 2), round(s['w'], 2)) for s in ch['apoyos']),
            tuple((t['id'], t['sup'], t['inf']) for t in ch['tramos']), ch['sec'])


def agrupar(cadenas):
    g = {}
    for ch in cadenas:
        g.setdefault(firma(ch), []).append(ch)
    return list(g.values())


# ============================================================ despiece DV
HB, YTB = 1.64, 0.30


def preparar(grupo, nombre, grid_x, grid_y, niveles_txt, cortante):
    ch = grupo[0]
    ejes = grid_x if ch['dir'] == 'X' else grid_y   # ejes que cruzan la viga
    ejes_par = grid_y if ch['dir'] == 'X' else grid_x
    lab_linea = next((l for c, l in ejes_par if abs(c - ch['c']) < TOL), None)
    ap = ch['apoyos']
    w0 = ap[0]['w'] / 2 if ap and abs(ap[0]['s'] - ch['a0']) < 0.05 else 0.0
    w1 = ap[-1]['w'] / 2 if ap and abs(ap[-1]['s'] - ch['a1']) < 0.05 else 0.0
    origen = ch['a0'] - w0
    Lb = ch['a1'] + w1 - origen
    sup = []
    for s in ap:
        lab = next((l for c, l in ejes if abs(c - s['s']) < TOL), None)
        sup.append({'u': s['s'] - origen, 'w': s['w'], 'lab': lab, 'col': s.get('col'), 'viga': s.get('viga')})
    tr = [dict(t, ua=t['a'] - origen, ub=t['b'] - origen) for t in ch['tramos']]
    cs = cortante.get(ch['sec'], {})
    s_conf = math.floor((cs.get('s_conf', 0.10) + 1e-6) / 0.05) * 0.05 or 0.10
    s_cen = math.floor((cs.get('s_cen', 0.20) + 1e-6) / 0.05) * 0.05 or 0.20
    eb = cs.get('barra', 3)
    if ch['dir'] == 'X':
        ubic = f"EJE {lab_linea}" if lab_linea else f"Y = {ch['c']:.2f}"
    else:
        ubic = f"EJE {lab_linea}" if lab_linea else f"X = {ch['c']:.2f}"
    a_lab = next((l for c, l in ejes if abs(c - ch['a0']) < TOL), None) or f"{ch['a0']:.2f}"
    b_lab = next((l for c, l in ejes if abs(c - ch['a1']) < TOL), None) or f"{ch['a1']:.2f}"
    return {'name': nombre, 'b': ch['b'], 'h': ch['h'], 'Lb': Lb, 'sup': sup, 'tramos': tr, 'nivel': niveles_txt,
            'cant': len(grupo), 'ubic': f'{ubic} ({a_lab}-{b_lab})', 'est': (eb, s_conf, s_cen, 2 * ch['h']),
            'grupo': grupo, 'origen': origen}


def _corrido(tramos, cara):
    ns = [t[cara][0] for t in tramos]; bs = [t[cara][1] for t in tramos]
    return min(ns), max(bs)


def despiece(D, ox, oy, B):
    """dibuja el despiece DV con origen inferior-izquierdo de la zona de barras en (ox, oy)."""
    T, L = D.T, D.L
    Lb, b, h = B['Lb'], B['b'], B['h']
    X = lambda u: ox + u
    y0, top = oy, oy + HB
    xs, xe = X(0), X(Lb)
    D.rbox(xs - 1.53, y0 - 0.03, xe + 3.06, top + 0.03, 0.20, 'S-DESP-CAJON')
    D.rbox(xs - 1.50, y0, xe + 3.03, top, 0.17, 'S-DESP-CAJON')
    for x in (xs - 0.03, xs, xe, xe + 0.03, xe + 1.38, xe + 1.41):
        L((x, y0), (x, top), 'S-DESP-CAJON')
    lab = [(B['name'], 'NUMERO VIGA'), (f'({b:.2f} x {h:.2f})', 'SECCIÓN'), (B['nivel'], 'NIVEL'), (f"Son {B['cant']}", 'CANTIDAD'),
           (B['ubic'], 'UBICACIÓN')]
    for i, (v, k) in enumerate(lab):
        yy = top - 0.17 - i * 0.30
        T(v, xs - 0.78, yy, 0.13 if i == 0 else (0.10 if len(str(v)) < 16 else 0.075), bold=(i == 0))
        T(k, xs - 0.78, yy - 0.11, 0.055, color=8)
    sup = B['sup']
    faces = []
    for s in sup:
        a0, a1 = max(0.0, s['u'] - s['w'] / 2), min(Lb, s['u'] + s['w'] / 2)
        faces.append((a0, a1))
        D.PL([(X(a0), y0 - 0.25), (X(a0), top), (X(a1), top), (X(a1), y0 - 0.25)], 'S-DESP-APOYO', lt='DASHED', ltscale=0.08)
        if s['lab']:
            L((X(s['u']), top), (X(s['u']), top + 0.555), 'S-EJES')
            D.burbuja(X(s['u']), top + 0.749, s['lab'], 0.19)
        elif s.get('viga'):
            T(s['viga'], X(s['u']), top + 0.62, 0.06, color=8)
    marks = sorted(set([0.0, Lb] + [f for ab in faces for f in ab]))
    for a, c in zip(marks, marks[1:]):
        if c - a > 0.01:
            D.cota_h(X(a), X(c), top, top + 0.083, h=0.065)
    ax = sorted(set([0.0, Lb] + [s['u'] for s in sup]))
    for a, c in zip(ax, ax[1:]):
        if c - a > 0.01:
            D.cota_h(X(a), X(c), top, top + 0.30, h=0.07)
    D.cota_h(xs, xe, y0, y0 - 0.24, h=0.08)
    # luces libres entre caras
    if not faces or faces[0][0] > 0.01:
        faces.insert(0, (0.0, 0.0))
    if faces[-1][1] < Lb - 0.01:
        faces.append((Lb, Lb))
    spans = [(faces[i][1], faces[i + 1][0]) for i in range(len(faces) - 1) if faces[i + 1][0] - faces[i][1] > 0.05]
    eb, s_conf, s_cen, l_conf = B['est']
    # ---------------- barras corridas
    tr = B['tramos']
    a, bb = nsr.REC_VIGA + 0.01, Lb - nsr.REC_VIGA - 0.01
    for cara, yy, sg in (('sup', top - YTB, -1), ('inf', y0 + YTB, 1)):
        n, bar = _corrido(tr, cara)
        lap = nsr.LAP[bar]; hk = nsr.gancho90(bar)
        zona = []
        for lo, hi in spans:
            ln = hi - lo
            if cara == 'sup':
                k = lo + ln / 3 + lap / 2
                while k <= hi - ln / 3 - lap / 2 + 1e-6:
                    zona.append(k); k += 0.05
            else:
                for k in (lo + l_conf + lap / 2 + 0.05, hi - l_conf - lap / 2 - 0.05):
                    if lo + l_conf + lap / 2 <= k <= hi - l_conf - lap / 2:
                        zona.append(k)
        pcs = nsr.piezas(a, bb, lap, sorted(zona), lmax=nsr.L_MAX - hk)
        for i, (p0, p1, c) in enumerate(pcs):
            dy = (0.045 if i % 2 else 0.0) * sg
            pts = [(X(p0), yy + dy), (X(p1), yy + dy)]
            Lp = p1 - p0
            if abs(p0 - a) < 1e-6:
                pts.insert(0, (X(p0), yy + dy + sg * hk)); Lp += hk
            if abs(p1 - bb) < 1e-6:
                pts.append((X(p1), yy + dy + sg * hk)); Lp += hk
            Lp = nsr.r05(Lp - 1e-6)
            D.PL(pts, 'S-DESP-BARRA', w=0.012)
            off = (0.25 if i % 2 else -0.25) * (len(pcs) > 1)
            T(f'{n}#{bar} L={Lp:.2f}', (X(p0) + X(p1)) / 2 + off, yy + dy - sg * (0.05 + (0.06 if i % 2 else 0)),
              0.085, al=TA.BOTTOM_CENTER if sg < 0 else TA.TOP_CENTER)
            if c is not None:
                T(f'T={lap:.2f}', X(c), yy + sg * 0.20, 0.07)
            D.barras.append((f"{B['name']}-{cara[0].upper()}{i + 1}", n * B['cant'], bar, Lp, 'L' if Lp > p1 - p0 + 0.01 else 'I'))
        for x in (X(a), X(bb)):
            D.cota_v(yy, yy + sg * hk, x, x + (0.12 if x == X(bb) else -0.12), txt=f'{hk:.2f}', h=0.06)
        # bastones (tramos con más barras que la corrida)
        for t in tr:
            extra = t[cara][0] - n
            if extra <= 0:
                continue
            bar_t = t[cara][1]
            ua, ub = t['ua'], t['ub']
            lnt = ub - ua
            if cara == 'sup':
                piezas_b = []
                for us in (ua, ub):
                    x0 = max(a, us - lnt / 3 - 0.2); x1 = min(bb, us + lnt / 3 + 0.2)
                    piezas_b.append((x0, x1))
            else:
                piezas_b = [(max(a, ua - 0.15), min(bb, ub + 0.15))]
            for (x0, x1) in piezas_b:
                yb = yy + sg * 0.13
                pts = [(X(x0), yb), (X(x1), yb)]
                Lp = x1 - x0
                for xe_, fin in ((x0, 0), (x1, 1)):
                    if abs(xe_ - a) < 1e-6 or abs(xe_ - bb) < 1e-6:
                        hk2 = nsr.gancho90(bar_t)
                        if fin:
                            pts.append((X(xe_), yb + sg * hk2))
                        else:
                            pts.insert(0, (X(xe_), yb + sg * hk2))
                        Lp += hk2
                Lp = nsr.r05(Lp - 1e-6)
                D.PL(pts, 'S-DESP-BASTON', w=0.010)
                T(f'{extra}#{bar_t} L={Lp:.2f}', (X(x0) + X(x1)) / 2, yb + sg * 0.06, 0.065, color=6)
                D.barras.append((f"{B['name']}-B", extra * B['cant'], bar_t, Lp, 'I'))
    # ---------------- estribos
    tot = 0
    for lo, hi in spans:
        for zz, s in nsr.zonas_estribos(lo, hi, s_conf, s_cen, l_conf):
            for u in zz:
                L((X(u), y0 + 0.66), (X(u), y0 + 0.82), 'S-DESP-ESTRIBO', color=2)
            L((X(zz[0]), y0 + 0.82), (X(zz[-1]), y0 + 0.82), 'S-DESP-ESTRIBO', color=2)
            mid = (X(zz[0]) + X(zz[-1])) / 2
            if X(zz[-1]) - X(zz[0]) > 0.25 or len(zz) == 1:
                T(f'{len(zz)}e', mid, y0 + 0.92, 0.075)
                T(nsr.s_txt(s), mid, y0 + 0.57, 0.06)
            tot += len(zz)
    Le, wi, hi_ = nsr.long_estribo(b, h, eb)
    T(f'{tot} #{eb} L={Le:.2f}', xe + 0.705, y0 + 0.183, 0.085)
    D.barras.append((f"{B['name']}-E", tot * B['cant'], eb, Le, 'E'))
    k = min(0.9 / hi_, 3.0)
    fx, fy = xe + 0.705, y0 + 0.95
    pw, ph = wi * k / 2, hi_ * k / 2
    D.PL([(fx - pw, fy + ph - 0.10), (fx - pw, fy - ph), (fx + pw, fy - ph), (fx + pw, fy + ph), (fx - pw + 0.10, fy + ph)],
         'S-DESP-ESTRIBO', color=3, w=0.012)
    L((fx - pw + 0.10, fy + ph), (fx - pw + 0.18, fy + ph - 0.08), 'S-DESP-ESTRIBO', color=3)
    L((fx - pw, fy + ph - 0.10), (fx - pw + 0.08, fy + ph - 0.18), 'S-DESP-ESTRIBO', color=3)
    T(f'{wi:.2f}', fx, fy - ph - 0.07, 0.06); T(f'{hi_:.2f}', fx + pw + 0.07, fy, 0.06, rot=90)
    T(f'#{eb} - E', fx, fy + ph + 0.10, 0.07)
    # sección
    sc = min(2.4, 1.05 / h)
    cx, cy = xe + 2.22, y0 + 0.85
    A_, Bh = b * sc / 2, h * sc / 2
    D.rect(cx - A_, cy - Bh, cx + A_, cy + Bh, 'S-DESP-SECCION')
    c = 0.04 * sc
    D.rect(cx - A_ + c, cy - Bh + c, cx + A_ - c, cy + Bh - c, 'S-DESP-ESTRIBO', color=3, w=0.01)
    ns, bs = _corrido(tr, 'sup'); ni, bi = _corrido(tr, 'inf')
    for nn, yyb in ((ns, cy + Bh - c - 0.035), (ni, cy - Bh + c + 0.035)):
        for j in range(nn):
            xb = cx - A_ + c + 0.035 + j * (2 * A_ - 2 * c - 0.07) / max(1, nn - 1)
            D.punto(xb, yyb, 0.020)
    D.cota_h(cx - A_, cx + A_, cy + Bh, cy + Bh + 0.10, txt=f'{b:.2f}', h=0.06)
    D.cota_v(cy - Bh, cy + Bh, cx - A_, cx - A_ - 0.10, txt=f'{h:.2f}', h=0.06)
    T(f'{ns}#{bs}', cx, cy + Bh + 0.22, 0.065); T(f'{ni}#{bi}', cx, cy - Bh - 0.10, 0.065)
    T('SECCIÓN', cx, y0 + 0.12, 0.065)
    D.T(f'FLEJE: L={Le:.2f} m | {tot * B["cant"]} UND', xe + 3.0, top + 0.95, 0.11, al=TA.MIDDLE_RIGHT)
    if B.get('nota'):
        T(B['nota'], xs - 1.50, y0 - 0.48, 0.085, al=TA.MIDDLE_LEFT, color=6)
    return (xs - 1.6, y0 - 0.55, xe + 3.1, top + 1.05)
