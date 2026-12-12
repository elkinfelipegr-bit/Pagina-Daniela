"""Reglas NSR-10 usadas en todos los despieces (valores acordados en proyectos anteriores)."""
import math

DIAM = {2: 0.00635, 3: 0.009525, 4: 0.0127, 5: 0.015875, 6: 0.01905, 7: 0.022225, 8: 0.0254}
AREA = {2: 32, 3: 71, 4: 129, 5: 199, 6: 284, 7: 387, 8: 510}          # mm²
PESO = {2: 0.249, 3: 0.560, 4: 0.994, 5: 1.552, 6: 2.235, 7: 3.042, 8: 3.973}  # kg/m
# Traslapo clase B (f'c 21 MPa, fy 420) — redondeado a 0.05 m
LAP = {2: 0.40, 3: 0.55, 4: 0.75, 5: 0.95, 6: 1.10, 7: 1.60, 8: 1.85}
L_MAX = 6.0           # longitud comercial máxima de barra usada en obra (m)
REC_VIGA = 0.04       # recubrimiento al estribo
REC_ZAP = 0.075


def r05(x):
    return math.ceil(x / 0.05 - 1e-9) * 0.05


def gancho90(barra):
    """extensión del gancho estándar de 90° (12 db), mínimo 0.20 m, a 0.05"""
    return max(0.20, r05(12 * DIAM[barra]))


def gancho_estribo(barra):
    """extensión del gancho sísmico de 135°: 6 db ≥ 75 mm"""
    return max(0.075, 6 * DIAM[barra])


def long_estribo(b, h, barra=2, rec=REC_VIGA):
    """2(a+b) + 2 ganchos de 135°; a, b = dimensión − 2·rec"""
    a, c = b - 2 * rec, h - 2 * rec
    return round(2 * (a + c) + 2 * gancho_estribo(barra), 2), round(a, 2), round(c, 2)


def piezas(a, b, lap, zona_ok, lmax=L_MAX):
    """Divide la barra corrida a..b en piezas ≤ lmax. Los empalmes (centrados en c) se ubican sólo en
    las posiciones permitidas `zona_ok` (lista ordenada de abscisas candidatas).
    Devuelve [(x0, x1, c_empalme_o_None, L)]"""
    out, x0 = [], a
    while b - x0 > lmax + 1e-6:
        lim = x0 + lmax - lap / 2
        cand = [c for c in zona_ok if x0 + lap < c <= lim + 1e-6]
        c = max(cand) if cand else lim
        out.append((x0, c + lap / 2, c))
        x0 = c - lap / 2
    out.append((x0, b, None))
    return out


def zonas_estribos(lo, hi, s_conf, s_cen, l_conf, primero=0.05):
    """Estribos entre las caras lo..hi: s_conf en l_conf desde cada cara (primer estribo a 0.05),
    s_cen en el centro. Si la luz libre no alcanza, todo a s_conf. Devuelve [(lista_x, s)]"""
    ln = hi - lo
    if ln <= 2 * l_conf + s_cen:
        n = int(math.floor((ln - 2 * primero) / s_conf + 1e-9)) + 1
        n = max(n, 1)
        x0 = lo + (ln - (n - 1) * s_conf) / 2
        return [([x0 + i * s_conf for i in range(n)], s_conf)]
    nc = int(math.floor((l_conf - primero) / s_conf + 1e-9)) + 1
    z1 = [lo + primero + i * s_conf for i in range(nc)]
    z3 = [hi - primero - i * s_conf for i in range(nc)][::-1]
    gap = z3[0] - z1[-1]
    nm = max(0, math.ceil(gap / s_cen - 1e-6) - 1)
    zm = [z1[-1] + (gap - (nm - 1) * s_cen) / 2 + i * s_cen for i in range(nm)] if nm else []
    return [(z1, s_conf)] + ([(zm, s_cen)] if zm else []) + [(z3, s_conf)]


def s_txt(s):
    return f'C./{s:.2f}'.replace('0.', '.')


def parse_ref(txt):
    """'9N4c/.16cm' -> (9, 4, 0.16) ; '8N5' -> (8, 5, None) ; '2#4' -> (2, 4, None)"""
    import re
    m = re.match(r'\s*(\d+)\s*[N#]\s*(\d+)\s*(?:c/?\s*\.?(\d+))?', str(txt), re.I)
    if not m:
        return None
    s = float('0.' + m.group(3)) if m.group(3) else None
    return int(m.group(1)), int(m.group(2)), s
