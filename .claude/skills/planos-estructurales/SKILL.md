---
name: planos-estructurales
description: Estándar Andes Engineering para producir los planos estructurales (DXF para AutoCAD, NSR-10) de un proyecto nuevo a partir del modelo ETABS (.e2k), el libro de diseño en Excel y la plantilla con el rótulo ROTULO_ANDES. Usar cuando el usuario envíe un proyecto nuevo (memoria, .e2k/.EDB, Excel de diseño, arquitectónico) y pida planos, despieces de vigas, columnas, zapatas o detalles.
---

# Planos estructurales — estándar Andes

Todo lo acordado en los proyectos anteriores (Juan Rey 2, Granada Sur, El Encanto, Don Lisandro,
Minuto de Dios y OIKANY-BOSA) está en esta carpeta. **Lee este archivo completo antes de dibujar.**

## 1. Qué pedir / revisar al recibir un proyecto

| Insumo | Para qué | Si falta |
|---|---|---|
| **Modelo ETABS `.e2k`** (Archivo › Exportar › ETABS .e2k) | ejes, niveles, columnas, vigas, secciones, losas y vacíos | El `.EDB` es binario comprimido: pedir el `.e2k` |
| **Excel de diseño** (DISEÑO_x.xlsx o DISEÑO_*_ANDES.xlsx) | refuerzo de vigas (FLEXION), estribos (Cortante), columnas (COL T1), zapatas (Tipo de zapatas), escalera, columnetas, mampostería | Se dibuja con mínimos y se marca como supuesto |
| Memoria de cálculo (PDF/DOCX) | verificar materiales, q adm, sistema (DMO/DES, mampostería confinada) | — |
| Arquitectónico (DWG/DXF/RVT) | cotas reales, vanos, escaleras | Usar el modelo ETABS |
| Datos del rótulo (cliente, n.º de proyecto, firmas) | rótulo | Van en `rotulo.json` LOCAL (no se versiona) |

**Validaciones obligatorias antes de dibujar** (reportarlas al usuario, no corregir en silencio):
1. ¿Las etiquetas/unique names del Excel coinciden con el `.e2k`? (el Excel a veces trae hojas de otro proyecto).
2. ¿Las reacciones de la hoja de zapatas corresponden a este modelo? Compara con `P_muerta_base` (hoja Masas).
3. ¿Secciones del Excel = secciones del ETABS (columnas 0.30 vs 0.40, etc.)?
4. ¿Alturas de piso del Excel (escalera, mampostería) = las del ETABS?
5. Columnas con más acero arriba que abajo, refuerzos raros (p. ej. `12N5+2N4`): preguntar.

## 2. Cómo correrlo

```bash
cd .claude/skills/planos-estructurales
pip install ezdxf openpyxl matplotlib pillow   # si hace falta
python -m andes.construir proyectos/<proyecto>/proyecto.json MODELO.e2k DISEÑO.xlsx SALIDA.dxf --rotulo rotulo.json
python -m andes.render SALIDA.dxf SALIDA_preview.pdf
```
Para un proyecto nuevo: copiar `proyectos/oikany-bosa/proyecto.json`, cambiar datos, zapata, amarre,
losa, notas y `avisos`. Salidas: DXF (AC1032), `*_cartilla.csv` (cartilla de hierros) y PDF de revisión.
Si la plantilla se pierde: `python -m andes.plantilla UN_DXF_ANDES_GUARDADO_POR_AUTOCAD.dxf plantilla/ANDES_A1.dxf`.

## 3. Organización del juego de planos (A1, rótulo Andes)

| Plano | Contenido | Escala |
|---|---|---|
| EST-101 | Planta de cimentación (zapatas Z-n, amarres VA, columnas), elevación columna típica, secciones de columna por piso, planta y corte de zapata, sección VA, cuadro de zapatas, cuadro de columnas, notas generales | 1:50 / 1:20 / 1:25 |
| EST-102 | Plantas estructurales de cada nivel (vigas rotuladas `V-n (b x h)`, columnas Cn, placa, vacíos con X) + convenciones | 1:50 |
| EST-103 | Detalles típicos: placa (maciza / aligerada), escalera, columnetas, notas de detalles | 1:20 |
| EST-104… | Despiece de vigas formato DV (7 por columna, 2 columnas por lámina) + resumen de acero en la última | 1:50 |
| (reforzamientos) | Plantas de muros/confinamiento, detalles de recalce, muros-columna, cortes — ver Minuto de Dios | 1:50 / 1:25 |

Lámina: 841x594 mm, marco 20..831 x 10..584, rótulo 180x84 en (651, 10). Modelo en **metros**,
papel en **mm**; viewport `view_height = alto_papel · escala / 1000`, bloqueado.
Atributos del rótulo: ARCHIVO, FORMATO, NUM_PROYECTO, CLIENTE, PROYECTO, UBICACION, TITULO1, TITULO2,
DISENO/MAT_*, DIBUJO, REVISO, APROBO, ESPECIALIDAD, ESCALA, FECHA, PLANO, REV, HOJA, R1_*…R3_*.
Tablas: banda verde (true color 287285) con título en ARIAL_B blanco; texto ANDES.

## 4. Formato DV de despiece de vigas (el que pide el usuario)

* Cajón doble redondeado; a la izquierda: **NUMERO VIGA / SECCIÓN / NIVEL / CANTIDAD (Son n) / UBICACIÓN (EJE x (a-b))**.
* Apoyos punteados (columnas y vigas que llegan) con burbuja de eje; dos filas de cotas arriba
  (caras de apoyo y ejes) y longitud total abajo; cotas manuales (líneas + ticks + texto, **sin DIMENSION**).
* **Una** línea de barra superior y **una** inferior (sin bastones salvo que el diseño exija más barras
  en un tramo: entonces bastón en magenta). Ganchos 90° en los extremos (12db, mín. 0.20) y rótulo `n#b L=…`.
* Barras ≤ 6.0 m (incluido el gancho). Traslapos clase B: #3 0.55 · #4 0.75 · #5 0.95 · #6 1.10.
  Pórticos: empalme superior en el tercio central; inferior fuera de 2h desde la cara.
  Vigas de cimentación: al revés. Vigas de confinamiento (mampostería): inferiores cerca del apoyo fuera de 0.50 m.
* Estribos: ticks por zona con `ne` y `C./.10`; total `n #b L=…`; figura del estribo; sección; `FLEJE: L=… | n UND`.
  - Pórticos DMO: s = d/4 (→ .10) en 2h desde cada cara, d/2 (→ .20) al centro, primer estribo a 0.05.
  - Vigas de confinamiento: #2 c/.10 en 0.50 desde cada cara, c/.20 centro; todo c/.10 si luz libre ≤ 1.20.
  - Longitud = 2(a+b) + 2·max(6db, 0.075) con a, b = sección − 2·0.04. 0.30x0.45 #3 → 1.33; 0.20x0.20 #2 → 0.63; 0.15x0.20 → 0.53.
* Vigas iguales en varios niveles se agrupan (`Son 2`, `N+3.60 / N+6.30`).

## 5. Compatibilidad con AutoCAD (lecciones duras)

* Partir SIEMPRE de `plantilla/ANDES_A1.dxf` (base guardada por AutoCAD del usuario). Los DXF convertidos
  desde DWG con libredwg y re-guardados **no abren**; tampoco algunos DXF nuevos R2010 de ezdxf.
* Si el usuario necesita agregar a un DWG suyo: entregar un **DXF parche** sólo con entidades nuevas
  y pedir pegar con punto base 0,0.
* Nada de DIMENSION (se redondean según el dimstyle destino) — cotas dibujadas.
* Auditar con `ezdxf.recover` (0 errores) antes de entregar. Entregar siempre PDF de revisión.

## 6. Criterios técnicos recurrentes (NSR-10)

* f'c 21 MPa, fy 420 MPa; recubrimientos: zapatas 7.5 cm, vigas/columnas 4 cm, placas 2.5 cm.
* Vigas de amarre/cimentación **de columna a columna**, apoyadas a nivel de zapata o llegando a las
  columnas — nunca "volando" (Don Lisandro). Zapatas medianeras donde haya lindero (preguntar linderos).
* Columnas: Lo = max(luz libre/6, mayor dimensión, 0.50); So según hoja COL T1; estribos dentro del nudo.
* Mampostería confinada: columnas de confinamiento en extremos, intersecciones y ≤ 3.0 m; vigas DV sin bastones (Granada).
* Datos personales (clientes, matrículas) nunca en el repositorio público: `rotulo.json` local.

## 7. Estructura del código

```
andes/e2k.py          lector .e2k (m)              andes/excel_andes.py  lector libros ANDES
andes/nsr.py          traslapos, ganchos, estribos, cortes a 6 m
andes/cad.py          capas S-*, textos, cotas manuales, burbujas, niveles
andes/vigas.py        ejes continuos + despiece DV    andes/plantas.py  plantas y cimentación
andes/detalles.py     columna, zapata, VA, placa, escalera, columneta
andes/laminas.py      láminas A1, viewports, tablas, notas, cartilla
andes/construir.py    orquestador                     andes/render.py   PDF de revisión
plantilla/ANDES_A1.dxf   plantilla limpia con ROTULO_ANDES
proyectos/<nombre>/proyecto.json   configuración por proyecto (+ avisos)
```

## 8. Historial de proyectos

| Proyecto | Tipo | Notas |
|---|---|---|
| Juan Rey 2, Granada Sur, El Encanto | Mampostería confinada | rótulo E-A-R; formato DV nació aquí; El Encanto con bastones |
| Don Lisandro | Zapatas medianeras + amarres | DXF parche; amarres columna a columna en N-1.10..-0.80 |
| Minuto de Dios | Reforzamiento | plantilla Andes V0; culatas 4#4; EST-101..107 |
| OIKANY-BOSA | Pórticos DMO 3 niveles, placa maciza 0.15 | primer proyecto con este generador; ver `proyectos/oikany-bosa/proyecto.json` → avisos |
