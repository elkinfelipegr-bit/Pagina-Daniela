"""Lector del archivo de texto de ETABS (.e2k). Unidades de salida: metros.

Devuelve un dict con grids, pisos (elevación de la parte superior), puntos, columnas, vigas
(por piso, con sección asignada), losas y aberturas por piso.
"""
import re, shlex

def _num(s):
    return float(s.replace(',', '.'))

def leer_e2k(path):
    txt = open(path, encoding='latin-1').read().splitlines()
    sec = None
    unit = 1.0
    stories, grids, pts, lines, lassign, aassign, areas, fsec, shell = [], [], {}, {}, [], [], {}, {}, {}
    for raw in txt:
        s = raw.strip()
        if s.startswith('$'):
            sec = s[1:].strip()
            continue
        if not s:
            continue
        try:
            tk = shlex.split(s, posix=True)
        except ValueError:
            tk = s.split()
        if sec == 'CONTROLS' and tk[0] == 'UNITS':
            unit = {'MM': 0.001, 'CM': 0.01, 'M': 1.0}.get(tk[2].upper(), 1.0)
        elif sec.startswith('STORIES') and tk[0] == 'STORY':
            d = {'nombre': tk[1]}
            if 'HEIGHT' in tk:
                d['h'] = _num(tk[tk.index('HEIGHT') + 1]) * unit
            if 'ELEV' in tk:
                d['elev'] = _num(tk[tk.index('ELEV') + 1]) * unit
            stories.append(d)
        elif sec == 'GRIDS' and tk[0] == 'GRID':
            grids.append({'lab': tk[tk.index('LABEL') + 1], 'dir': tk[tk.index('DIR') + 1],
                          'c': _num(tk[tk.index('COORD') + 1]) * unit})
        elif sec == 'POINT COORDINATES' and tk[0] == 'POINT':
            pts[tk[1]] = (_num(tk[2]) * unit, _num(tk[3]) * unit)
        elif sec == 'LINE CONNECTIVITIES' and tk[0] == 'LINE':
            lines[tk[1]] = {'tipo': tk[2], 'i': tk[3], 'j': tk[4]}
        elif sec == 'LINE ASSIGNS' and tk[0] == 'LINEASSIGN':
            lassign.append((tk[1], tk[2], tk[tk.index('SECTION') + 1] if 'SECTION' in tk else None))
        elif sec == 'AREA CONNECTIVITIES' and tk[0] == 'AREA':
            n = int(tk[3]); areas[tk[1]] = {'tipo': tk[2], 'pts': tk[4:4 + n]}
        elif sec == 'AREA ASSIGNS' and tk[0] == 'AREAASSIGN':
            aassign.append((tk[1], tk[2], tk[tk.index('SECTION') + 1] if 'SECTION' in tk else None, 'OPENING' in tk))
        elif sec == 'FRAME SECTIONS' and tk[0] == 'FRAMESECTION' and 'D' in tk and 'B' in tk:
            fsec[tk[1]] = (_num(tk[tk.index('B') + 1]) * unit, _num(tk[tk.index('D') + 1]) * unit)
        elif sec in ('SLAB PROPERTIES', 'WALL PROPERTIES') and tk[0] == 'SHELLPROP':
            for k in ('SLABTHICKNESS', 'WALLTHICKNESS'):
                if k in tk:
                    shell[tk[1]] = _num(tk[tk.index(k) + 1]) * unit
    # elevaciones (el archivo va de arriba hacia abajo)
    z = 0.0
    for st in reversed(stories):
        if 'elev' in st:
            z = st['elev']
        else:
            z += st['h']
        st['elev'] = round(z, 4)
    stories = list(reversed(stories))
    gx = sorted([(g['c'], g['lab']) for g in grids if g['dir'].upper() == 'X'])
    gy = sorted([(g['c'], g['lab']) for g in grids if g['dir'].upper() == 'Y'])
    cols, vigas = [], []
    for name, story, secn in lassign:
        ln = lines.get(name)
        if not ln:
            continue
        b, h = fsec.get(secn, (None, None))
        if ln['tipo'] == 'COLUMN':
            x, y = pts[ln['i']]
            cols.append({'id': name, 'piso': story, 'x': x, 'y': y, 'sec': secn, 'b': b, 'h': h})
        elif ln['tipo'] == 'BEAM':
            (xi, yi), (xj, yj) = pts[ln['i']], pts[ln['j']]
            vigas.append({'id': name, 'piso': story, 'xi': xi, 'yi': yi, 'xj': xj, 'yj': yj, 'sec': secn, 'b': b, 'h': h})
    losas, huecos = [], []
    for name, story, secn, opening in aassign:
        poly = [pts[p] for p in areas[name]['pts']]
        if opening:
            huecos.append({'id': name, 'piso': story, 'poly': poly})
        else:
            losas.append({'id': name, 'piso': story, 'poly': poly, 'sec': secn, 'e': shell.get(secn)})
    return {'pisos': stories, 'grid_x': gx, 'grid_y': gy, 'puntos': pts, 'columnas': cols, 'vigas': vigas,
            'losas': losas, 'huecos': huecos, 'secciones': fsec}
