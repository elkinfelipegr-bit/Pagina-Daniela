"""Lector de los libros de diseño ANDES (Excel). Tolerante: si una hoja no existe devuelve vacío.

Hojas que reconoce (nombres del libro DISEÑO_1.xlsx / DISEÑO_*_ANDES.xlsx):
  FLEXION          -> refuerzo longitudinal de vigas por piso y etiqueta (cant y # para M+ y M-)
  Cortante         -> separación de estribos zona confinada (d/4) y central (d/2) por sección
  COL T1           -> refuerzo de columnas por piso (resumen) y Lo / So
  Tipo de zapatas  -> tipos de zapata (L, B, h, refuerzo) y reacciones usadas
  Escalera *, Columneta, Muros Mampos, losa -> parámetros de detalles típicos
"""
import re, openpyxl

def _ws(wb, name):
    for ws in wb.worksheets:
        if ws.title.strip().lower() == name.strip().lower():
            return ws
    return None

def _cells(ws):
    return {c.coordinate: c.value for row in ws.iter_rows() for c in row if c.value not in (None, '')}

def norm_piso(s):
    return re.sub(r'[\s\.]+$', '', str(s).strip().upper())

def leer_libro(path):
    wb = openpyxl.load_workbook(path, data_only=True)
    out = {'vigas': {}, 'cortante': {}, 'columnas': [], 'zapatas': {}, 'zapatas_apoyos': [], 'avisos': []}
    ws = _ws(wb, 'FLEXION')
    if ws:
        for r in ws.iter_rows(min_row=24, values_only=True):
            r = list(r) + [None] * 30
            piso, lab, uniq, sec = r[1], r[2], r[3], r[4]
            if not piso or not isinstance(sec, str) or not sec.upper().startswith(('VGA', 'VTA', 'VIG')):
                continue
            try:
                inf = (int(r[8]), int(r[9])); sup = (int(r[20]), int(r[21]))
            except (TypeError, ValueError):
                continue
            out['vigas'][(norm_piso(piso), str(lab))] = {'sec': sec, 'inf': inf, 'sup': sup, 'mu_pos': r[5], 'mu_neg': r[17], 'uniq': uniq}
    ws = _ws(wb, 'Cortante')
    if ws:
        c = _cells(ws)
        for col in 'BJMR':
            nxt = chr(ord(col) + 1)
            sec = c.get(f'{col}1')
            if not sec:
                continue
            try:
                out['cortante'][sec] = {'s_conf': float(c[f'{nxt}23']) / 1000, 's_cen': float(c[f'{nxt}36']) / 1000,
                                        'barra': int(c[f'{nxt}20']), 'h': float(c[f'{nxt}5']) / 1000}
            except (KeyError, TypeError, ValueError):
                pass
    ws = _ws(wb, 'COL T1')
    if ws:
        c = _cells(ws)
        for i in range(17, 30):
            if c.get(f'B{i}') and isinstance(c.get(f'C{i}'), (int, float)):
                extra = str(c.get(f'K{i}', '') or '').strip()
                out['columnas'].append({'piso': norm_piso(c[f'B{i}']), 'b': c[f'C{i}'] / 100, 'h': c[f'D{i}'] / 100,
                                        'n': int(c[f'H{i}']), 'barra': int(c[f'I{i}']), 'extra': extra,
                                        'rho': c.get(f'F{i}')})
        lo = [c.get(f'{k}42') for k in 'DFH']; so = [c.get(f'{k}32') for k in 'DFH']
        for k, col in enumerate(out['columnas']):
            if k < 3:
                col['Lo'] = lo[k]; col['So'] = (so[k] or 10) / 100
        resumen = [str(c.get(f'I{i}', '')) for i in range(7, 12) if c.get(f'I{i}')]
        out['columnas_resumen'] = resumen
    ws = _ws(wb, 'Tipo de zapatas')
    if ws:
        c = _cells(ws)
        out['q_adm'] = c.get('F4')
        for i in range(8, 27):
            if c.get(f'D{i}') and c.get(f'G{i}'):
                out['zapatas_apoyos'].append({'eje': c[f'D{i}'], 'col': (c[f'E{i}'], c[f'F{i}']), 'L': c[f'G{i}'], 'B': c[f'H{i}'],
                                              'h': c[f'I{i}'], 'Ps': c.get(f'J{i}'), 'Pu': c.get(f'K{i}'),
                                              'refL': c.get(f'L{i}'), 'refB': c.get(f'M{i}'), 'tipo': c.get(f'N{i}')})
        for i in range(29, 33):
            if c.get(f'D{i}'):
                out['zapatas'][c[f'E{i}']] = {'nombre': c[f'D{i}'], 'Ps': c.get(f'G{i}'), 'Pu': c.get(f'H{i}'), 'refL': c.get(f'J{i}'),
                                              'refB': c.get(f'K{i}'), 'L': c.get(f'L{i}'), 'B': c.get(f'M{i}'), 'h': c.get(f'N{i}')}
    ws = _ws(wb, 'Escalera con descanso')
    if ws:
        c = _cells(ws)
        out['escalera'] = {'H': c.get('H3'), 'nch': c.get('H4'), 'ch': c.get('H6'), 'hu': c.get('H7'), 'ancho': c.get('H9'),
                           'e': c.get('H11'), 'ppal': (c.get('H49'), c.get('H50'), c.get('H51')), 'temp': (c.get('H57'), c.get('H58'), c.get('H59'))}
    ws = _ws(wb, 'Muros Mampos')
    if ws:
        c = _cells(ws)
        out['columnetas'] = {'b': c.get('V23'), 'h': c.get('W23'), 'particion': c.get('Y23'), 'fachada': c.get('Y29'), 'conector': c.get('Z23'),
                             'junta': c.get('M57')}
    ws = _ws(wb, 'Columneta')
    if ws:
        c = _cells(ws)
        out.setdefault('columnetas', {}).update({'So': (c.get('E10') or 10) / 100, 'Lo': c.get('J10')})
    ws = _ws(wb, 'Masas Edificacion')
    if ws:
        c = _cells(ws)
        cargas = {}
        for i in range(7, 40):
            if c.get(f'D{i}') and isinstance(c.get(f'I{i}'), (int, float)):
                cargas[str(c[f'D{i}'])] = abs(c[f'I{i}'])
        out['P_muerta_base'] = cargas
    return out
