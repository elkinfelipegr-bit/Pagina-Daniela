"""Detalles típicos: columnas (elevación + secciones), zapata, viga de amarre, losa maciza, escalera, columneta."""
import math
from ezdxf.enums import TextEntityAlignment as TA
from . import nsr

LEFT, RIGHT = TA.MIDDLE_LEFT, TA.MIDDLE_RIGHT


def _barras_seccion(n):
    """posiciones normalizadas (-1..1) de n barras perimetrales en sección rectangular"""
    k = {4: 2, 8: 3, 12: 4, 16: 5}.get(n)
    if k is None:
        k = max(2, round(n / 4) + 1)
    pts = []
    for i in range(k):
        t = -1 + 2 * i / (k - 1)
        pts += [(t, -1), (t, 1)]
    for i in range(1, k - 1):
        t = -1 + 2 * i / (k - 1)
        pts += [(-1, t), (1, t)]
    return pts


def seccion_columna(D, cx, cy, b, h, n, bar, eb, extra=None, titulo='', esc=1.0, sub=''):
    B, H = b * esc / 2, h * esc / 2
    D.rect(cx - B, cy - H, cx + B, cy + H, 'S-CONCRETO')
    c = 0.04 * esc
    D.rect(cx - B + c, cy - H + c, cx + B - c, cy + H - c, 'S-DESP-ESTRIBO', color=3, w=0.008 * esc)
    D.L((cx - B + c, cy + H - c - 0.06 * esc), (cx - B + c + 0.06 * esc, cy + H - c - 0.12 * esc), 'S-DESP-ESTRIBO', color=3)
    ib = B - c - 0.02 * esc; ih = H - c - 0.02 * esc
    for (u, v) in _barras_seccion(n):
        D.punto(cx + u * ib, cy + v * ih, 0.012 * esc)
    if extra:
        ne, be = extra
        for k in range(ne):
            u = 0 if ne <= 2 else -0.5 + k / (ne - 1)
            D.punto(cx + (ib if k % 2 else -ib) * 0, cy + (ih if k % 2 else -ih), 0.010 * esc)
    D.cota_h(cx - B, cx + B, cy + H, cy + H + 0.08 * esc, txt=f'{b:.2f}', h=0.035 * esc)
    D.cota_v(cy - H, cy + H, cx - B, cx - B - 0.08 * esc, txt=f'{h:.2f}', h=0.035 * esc)
    D.T(f'{n}#{bar}' + (f' + {extra[0]}#{extra[1]}' if extra else ''), cx, cy - H - 0.10 * esc, 0.045 * esc)
    D.T(f'E#{eb}', cx, cy - H - 0.17 * esc, 0.040 * esc)
    if titulo:
        D.T(titulo, cx, cy - H - 0.30 * esc, 0.055 * esc, bold=True)
    if sub:
        D.T(sub, cx, cy - H - 0.38 * esc, 0.040 * esc)


def elevacion_columna(D, ox, oy, niveles, z_fund, h_zap, tramos, hv, b, eb, nombre, cant, hl_amarre=None):
    """niveles: [(nombre, z)] de abajo hacia arriba sin la base (p.ej. N+3.60, N+6.30, N+9.00)
    tramos: por piso [{'n','bar','extra':(n,bar)|None,'Lo','So','Sc'}] — mismo orden que niveles
    Devuelve lista de barras (cartilla)."""
    T, L = D.T, D.L
    X = lambda u: ox + u; Y = lambda z: oy + z
    w = b
    ztop = niveles[-1][1]
    # zapata
    D.rect(X(-0.70), Y(z_fund), X(0.70), Y(z_fund + h_zap), 'S-CONCRETO')
    D.patron([(X(-0.70), Y(z_fund)), (X(0.70), Y(z_fund)), (X(0.70), Y(z_fund + h_zap)), (X(-0.70), Y(z_fund + h_zap))], 'S-HATCH-LOSA', 'AR-CONC', 0.004)
    D.L((X(-1.0), Y(z_fund - 0.05)), (X(1.0), Y(z_fund - 0.05)), 'S-TERRENO')
    T('SOLADO e=0.05', X(1.05), Y(z_fund - 0.05), 0.07, al=LEFT)
    # columna
    D.PL([(X(-w / 2), Y(z_fund + h_zap)), (X(-w / 2), Y(ztop)), (X(w / 2), Y(ztop)), (X(w / 2), Y(z_fund + h_zap))], 'S-CONCRETO')
    # vigas / placas en cada nivel
    for nm, z in niveles:
        for sgn in (-1, 1):
            D.rect(X(sgn * w / 2), Y(z - hv), X(sgn * (w / 2 + 0.9)), Y(z), 'S-CONCRETO')
        D.nivel(X(w / 2 + 1.0), Y(z), f'{nm}', 0.11)
    if hl_amarre:
        za, ha = hl_amarre
        for sgn in (-1, 1):
            D.rect(X(sgn * w / 2), Y(za - ha), X(sgn * (w / 2 + 0.7)), Y(za), 'S-CONCRETO')
        T('VIGA DE AMARRE', X(-w / 2 - 0.75), Y(za - ha / 2), 0.065, al=RIGHT)
    D.nivel(X(w / 2 + 1.0), Y(0.0), 'N±0.00', 0.09)
    D.nivel(X(0.75), Y(z_fund), f'N{z_fund:+.2f}', 0.09)
    # barras longitudinales: empalmes en la mitad central de la luz libre de cada piso
    zb = [z_fund + h_zap] + [z for _, z in niveles]
    pieces, bars = [], []
    zcur = z_fund + nsr.REC_ZAP
    n0, bar0 = tramos[0]['n'], tramos[0]['bar']
    lap = nsr.LAP[bar0]
    for k in range(len(niveles)):
        z0 = zb[k] if k else 0.0
        zc = (z0 + (zb[k + 1] - hv)) / 2
        if k == len(niveles) - 1:
            z1 = ztop - 0.04
            pieces.append((zcur, z1, None))
        else:
            zc = (zb[k] + zb[k + 1] - hv) / 2 if k else (0.0 + zb[1] - hv) / 2
            if zc + lap / 2 - zcur > nsr.L_MAX - 0.30:
                zc = zcur + nsr.L_MAX - 0.30 - lap / 2
            pieces.append((zcur, zc + lap / 2, zc))
            zcur = zc - lap / 2
    pata = 0.30
    for i, (za, zb_, zc) in enumerate(pieces):
        xo = -w / 2 + 0.06 + (0.03 if i % 2 else 0)
        pts = [(X(xo), Y(za)), (X(xo), Y(zb_))]
        Lp = zb_ - za
        if i == 0:
            pts.insert(0, (X(xo - pata), Y(za))); Lp += pata
        if i == len(pieces) - 1:
            hk = nsr.gancho90(bar0); pts.append((X(xo - hk), Y(zb_))); Lp += hk
        D.PL(pts, 'S-DESP-BARRA', w=0.012)
        D.PL([(X(-x) , y) for (x, y) in [((p[0] - ox), p[1]) for p in pts]], 'S-DESP-BARRA', w=0.012)
        Lp = nsr.r05(Lp)
        T(f'{n0}#{bar0} L={Lp:.2f}', X(-w / 2 - 0.12), Y((za + zb_) / 2), 0.10, al=RIGHT, rot=0)
        if zc is not None:
            T(f'T={lap:.2f}', X(-w / 2 - 0.12), Y(zc - 0.30), 0.09, al=RIGHT)
            L((X(-w / 2 - 0.05), Y(zc - lap / 2)), (X(-w / 2 - 0.05), Y(zc + lap / 2)), 'S-COTA')
        bars.append((f'{nombre}-L{i + 1}', n0 * cant, bar0, Lp, 'L'))
    # barras adicionales de los pisos superiores
    for k, t in enumerate(tramos):
        if t['n'] > n0 or t.get('extra'):
            z0 = zb[k] if k else 0.0
            add = []
            if t['n'] > n0:
                add.append((t['n'] - n0, t['bar']))
            if t.get('extra'):
                add.append(t['extra'])
            for j, (na, ba) in enumerate(add):
                za = z0 - nsr.LAP[ba]; z1 = ztop - 0.04
                hk = nsr.gancho90(ba)
                xo = w / 2 - 0.10 - 0.03 * j
                D.PL([(X(xo), Y(za)), (X(xo), Y(z1)), (X(xo + hk), Y(z1))], 'S-DESP-BASTON', w=0.010)
                Lp = nsr.r05(z1 - za + hk)
                T(f'+{na}#{ba} L={Lp:.2f} (adicional)', X(w / 2 + 1.0), Y(z1 - 0.45 - 0.22 * j), 0.09, al=LEFT, color=6)
                bars.append((f'{nombre}-A{k}{j}', na * cant, ba, Lp, 'L'))
    # estribos por piso
    tot = 0
    zs = [z_fund + h_zap] + [z for _, z in niveles]
    for k, t in enumerate(tramos):
        lo, hi = zs[k], zs[k + 1] - hv
        for zz, s in nsr.zonas_estribos(lo, hi, t['So'], t['Sc'], t['Lo']):
            for z in zz:
                L((X(-w / 2 + 0.02), Y(z)), (X(w / 2 - 0.02), Y(z)), 'S-DESP-ESTRIBO', color=2)
            T(f'{len(zz)}E#{eb} {nsr.s_txt(s)}', X(w / 2 + 0.12), Y((zz[0] + zz[-1]) / 2), 0.085, al=LEFT, color=2)
            tot += len(zz)
        # nudo
        nn = max(2, int(hv / t['So']))
        for i in range(nn):
            z = hi + 0.05 + i * t['So']
            if z < zs[k + 1] - 0.03:
                L((X(-w / 2 + 0.02), Y(z)), (X(w / 2 - 0.02), Y(z)), 'S-DESP-ESTRIBO', color=2)
                tot += 1
    # dentro de la zapata: 2 estribos
    tot += 2
    Le, _, _ = nsr.long_estribo(b, b, eb)
    bars.append((f'{nombre}-E', tot * cant, eb, Le, 'E'))
    T(f'{nombre}', X(0), Y(ztop + 0.55), 0.16, bold=True)
    T(f'({b:.2f}x{b:.2f}) — Son {cant}', X(0), Y(ztop + 0.33), 0.09)
    T(f'ESTRIBOS: {tot} E#{eb} L={Le:.2f} por columna', X(0), Y(z_fund - 0.35), 0.10)
    D.T('ESTRIBOS DENTRO DEL NUDO A So', X(w / 2 + 0.12), Y(niveles[0][1] - hv / 2), 0.055, al=LEFT, color=8)
    return bars


def zapata(D, ox, oy, L_, B_, h, n, bar, s, col_b, nombre, z_fund, n_col, bar_col):
    """planta (izq) y corte (der) de zapata aislada concéntrica"""
    T = D.T
    # planta
    D.rect(ox - L_ / 2, oy - B_ / 2, ox + L_ / 2, oy + B_ / 2, 'S-CONCRETO')
    D.rect(ox - col_b / 2, oy - col_b / 2, ox + col_b / 2, oy + col_b / 2, 'S-COLUMNA')
    r = nsr.REC_ZAP
    for i in range(n):
        u = -L_ / 2 + r + i * (L_ - 2 * r) / (n - 1)
        D.L((ox + u, oy - B_ / 2 + r), (ox + u, oy + B_ / 2 - r), 'S-DESP-BARRA', color=1)
        D.L((ox - L_ / 2 + r, oy + u * B_ / L_), (ox + L_ / 2 - r, oy + u * B_ / L_), 'S-DESP-BARRA', color=1)
    D.cota_h(ox - L_ / 2, ox + L_ / 2, oy - B_ / 2, oy - B_ / 2 - 0.15, txt=f'{L_:.2f}', h=0.05)
    D.cota_v(oy - B_ / 2, oy + B_ / 2, ox + L_ / 2, ox + L_ / 2 + 0.15, txt=f'{B_:.2f}', h=0.05)
    T(f'{n}#{bar} {nsr.s_txt(s)} (ambos sentidos)', ox, oy + B_ / 2 + 0.12, 0.055)
    T(f'PLANTA {nombre}', ox, oy - B_ / 2 - 0.45, 0.08, bold=True)
    # corte
    cx = ox + L_ + 0.9
    zb = oy - B_ / 2
    D.rect(cx - L_ / 2, zb, cx + L_ / 2, zb + h, 'S-CONCRETO')
    D.L((cx - L_ / 2 - 0.2, zb - 0.05), (cx + L_ / 2 + 0.2, zb - 0.05), 'S-TERRENO')
    D.PL([(cx - col_b / 2, zb + h), (cx - col_b / 2, zb + h + 1.1)], 'S-CONCRETO'); D.PL([(cx + col_b / 2, zb + h), (cx + col_b / 2, zb + h + 1.1)], 'S-CONCRETO')
    D.PL([(cx - L_ / 2 + r, zb + r + 0.06), (cx - L_ / 2 + r, zb + r), (cx + L_ / 2 - r, zb + r), (cx + L_ / 2 - r, zb + r + 0.06)], 'S-DESP-BARRA', w=0.01)
    for i in range(n):
        u = -L_ / 2 + r + i * (L_ - 2 * r) / (n - 1)
        D.punto(cx + u, zb + r + 0.02, 0.008)
    for sg in (-1, 1):
        x = cx + sg * (col_b / 2 - 0.06)
        D.PL([(x + sg * -0.30, zb + r + 0.03), (x, zb + r + 0.03), (x, zb + h + 1.1)], 'S-DESP-BARRA', w=0.01)
    T(f'{n_col}#{bar_col} con pata 0.30', cx + 0.30, zb + h + 0.85, 0.05, al=LEFT)
    D.cota_v(zb, zb + h, cx + L_ / 2, cx + L_ / 2 + 0.15, txt=f'{h:.2f}', h=0.05)
    D.cota_h(cx - L_ / 2, cx + L_ / 2, zb, zb - 0.20, txt=f'{L_:.2f}', h=0.05)
    T('SOLADO e=0.05 f\'c 14 MPa', cx, zb - 0.38, 0.045)
    T(f'r = {r:.3f}', cx - L_ / 2 + 0.25, zb + h / 2, 0.045)
    T(f'CORTE {nombre}', cx, zb - 0.55, 0.08, bold=True)
    D.nivel(cx + L_ / 2 + 0.35, zb, f'N{z_fund:+.2f}', 0.06)


def viga_seccion(D, cx, cy, b, h, ns, bs, ni, bi, eb, s, nombre, esc=1.0):
    B, H = b / 2, h / 2
    D.rect(cx - B, cy - H, cx + B, cy + H, 'S-CONCRETO')
    c = 0.04
    D.rect(cx - B + c, cy - H + c, cx + B - c, cy + H - c, 'S-DESP-ESTRIBO', color=3, w=0.006)
    for nn, yy in ((ns, cy + H - c - 0.015), (ni, cy - H + c + 0.015)):
        for j in range(nn):
            D.punto(cx - B + c + 0.015 + j * (2 * B - 2 * c - 0.03) / max(1, nn - 1), yy, 0.008)
    D.cota_h(cx - B, cx + B, cy + H, cy + H + 0.06, txt=f'{b:.2f}', h=0.035)
    D.cota_v(cy - H, cy + H, cx - B, cx - B - 0.06, txt=f'{h:.2f}', h=0.035)
    D.T(f'{ns}#{bs}', cx + B + 0.05, cy + H - c, 0.035, al=LEFT); D.T(f'{ni}#{bi}', cx + B + 0.05, cy - H + c, 0.035, al=LEFT)
    D.T(f'E#{eb} {nsr.s_txt(s)}', cx + B + 0.05, cy, 0.035, al=LEFT)
    D.T(nombre, cx, cy - H - 0.12, 0.05, bold=True)


def losa_maciza(D, ox, oy, e, ref_inf, ref_sup, luz=3.0, hv=0.45, bw=0.30):
    """corte típico de placa maciza apoyada en vigas"""
    T = D.T
    L = luz
    D.PL([(ox, oy), (ox + L, oy), (ox + L, oy - e)], 'S-CONCRETO')
    D.PL([(ox, oy - e), (ox + L, oy - e)], 'S-CONCRETO')
    for x in (ox, ox + L):
        D.rect(x - bw / 2, oy - hv, x + bw / 2, oy, 'S-CONCRETO')
    D.patron([(ox + bw / 2, oy), (ox + L - bw / 2, oy), (ox + L - bw / 2, oy - e), (ox + bw / 2, oy - e)], 'S-HATCH-LOSA', 'AR-CONC', 0.003)
    r = 0.025
    D.PL([(ox - bw / 2 + 0.05, oy - e + r + 0.08), (ox - bw / 2 + 0.05, oy - e + r), (ox + L + bw / 2 - 0.05, oy - e + r),
          (ox + L + bw / 2 - 0.05, oy - e + r + 0.08)], 'S-DESP-BARRA', w=0.008)
    for x0, x1 in ((ox - bw / 2 + 0.05, ox + L / 4 + bw / 2), (ox + 3 * L / 4 - bw / 2, ox + L + bw / 2 - 0.05)):
        pts = [(x0, oy - r), (x1, oy - r)]
        if x0 < ox:
            pts.insert(0, (x0, oy - r - 0.08))
        else:
            pts.append((x1, oy - r - 0.08))
        D.PL(pts, 'S-DESP-BARRA', w=0.008)
    for k in range(9):
        D.punto(ox + 0.25 + k * (L - 0.5) / 8, oy - e + r + 0.012, 0.006)
    T(f'INFERIOR: {ref_inf} AMBOS SENTIDOS', ox + L / 2, oy - e - 0.10, 0.05)
    T(f'SUPERIOR: {ref_sup} EN APOYOS (L/4) AMBOS SENTIDOS', ox + L / 2, oy + 0.10, 0.05)
    D.cota_v(oy - e, oy, ox + L + bw / 2, ox + L + bw / 2 + 0.15, txt=f'{e:.2f}', h=0.04)
    D.cota_h(ox + bw / 2, ox + L / 4 + bw / 2, oy, oy + 0.25, txt='L/4', h=0.04)
    T(f'e = {e:.2f} m — recubrimiento 0.025 m', ox + L / 2, oy - hv - 0.40, 0.05)


def escalera(D, ox, oy, nch, ch, hu, e, ancho, ppal, temp):
    """corte típico de un tramo de escalera (losa inclinada con peldaños)"""
    T = D.T
    n = int(nch)
    pts = [(ox, oy)]
    x, y = ox, oy
    for i in range(n):
        y += ch; pts.append((x, y)); x += hu; pts.append((x, y))
    D.PL(pts, 'S-CONCRETO')
    ang = math.atan2(ch, hu)
    dx, dy = e * math.sin(ang), -e * math.cos(ang)
    D.L((ox + dx, oy + dy), (x + dx, y + dy - ch), 'S-CONCRETO')
    D.L((ox, oy), (ox + dx, oy + dy), 'S-CONCRETO')
    r = 0.025
    D.PL([(ox + dx * 0.8 - 0.2, oy + dy * 0.8), (ox + dx * 0.8, oy + dy * 0.8), (x + dx * 0.8, y + dy * 0.8 - ch)], 'S-DESP-BARRA', w=0.01)
    np_, bp, sp = ppal; nt, bt, st = temp
    T(f'PRINCIPAL: #{bp} c/{sp / 100:.3f} ({np_}#{bp} en {ancho:.2f} m)', (ox + x) / 2 + 0.4, (oy + y) / 2 - 0.35, 0.07, al=LEFT, rot=math.degrees(ang))
    T(f'REPARTICIÓN: #{bt} c/{st / 100:.3f}', (ox + x) / 2 - 0.2, (oy + y) / 2 + 0.35, 0.07, al=RIGHT, rot=math.degrees(ang))
    T(f'{n} contrahuellas de {ch:.2f} / huella {hu:.2f} / losa e={e:.2f}', (ox + x) / 2, oy - 0.45, 0.08)


def columneta(D, ox, oy, b, h, ref, eb, so, lo, conector, titulo):
    T = D.T
    B, H = b / 2, h / 2
    sc = 2.0
    D.rect(ox - B * sc, oy - H * sc, ox + B * sc, oy + H * sc, 'S-CONCRETO')
    c = 0.025 * sc
    D.rect(ox - B * sc + c, oy - H * sc + c, ox + B * sc - c, oy + H * sc - c, 'S-DESP-ESTRIBO', color=3, w=0.006)
    n = int(ref.split('#')[0])
    for j in range(n):
        D.punto(ox, oy - H * sc + c + 0.02 + j * (2 * H * sc - 2 * c - 0.04) / max(1, n - 1), 0.012)
    T(f'{b:.2f}x{h:.2f} — {ref}', ox, oy - H * sc - 0.12, 0.06)
    T(f'E#{eb} {nsr.s_txt(so)} en {lo:.2f} extremos, {nsr.s_txt(2 * so)} centro', ox, oy - H * sc - 0.22, 0.05)
    T(f'Conector a placa/viga: {conector}', ox, oy - H * sc - 0.31, 0.05)
    T(titulo, ox, oy + H * sc + 0.12, 0.07, bold=True)
