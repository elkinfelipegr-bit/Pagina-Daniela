"""Crea plantilla/ANDES_A1.dxf a partir de un DXF Andes existente (p. ej. Planos_Estructurales_Minuto_de_Dios_V0.dxf):
borra el modelo y las láminas, conserva estilos, capas, dimstyles y el bloque ROTULO_ANDES, y deja una lámina
'PLANTILLA' con marco + rótulo con atributos genéricos (sin datos de clientes).
Uso: python -m andes.plantilla ORIGEN.dxf plantilla/ANDES_A1.dxf
"""
import sys
from ezdxf import recover

GENERICOS = {'ARCHIVO': 'PROYECTO-EST.dwg', 'FORMATO': 'A1', 'NUM_PROYECTO': 'AE-0000-000', 'CLIENTE': '', 'PROYECTO': '',
             'UBICACION': '', 'TITULO1': '', 'TITULO2': '', 'DISENO': '', 'MAT_DISENO': '', 'DIBUJO': '', 'MAT_DIBUJO': '',
             'REVISO': '', 'MAT_REVISO': '', 'APROBO': '', 'MAT_APROBO': '', 'ESPECIALIDAD': 'ESTRUCTURAL', 'ESCALA': '',
             'FECHA': '', 'PLANO': 'EST-101', 'REV': '0', 'HOJA': '01 DE 01', 'R1_REV': '0', 'R1_FECHA': '', 'R1_DESC': '',
             'R1_ELAB': '', 'R1_APROB': ''}


def crear(src, out):
    doc, _ = recover.readfile(src)
    msp = doc.modelspace()
    for e in list(msp):
        msp.delete_entity(e)
    names = [l.name for l in doc.layouts if l.name != 'Model']
    lay = doc.layouts.new('PLANTILLA')
    lay.page_setup(size=(841, 594), margins=(0, 0, 0, 0), units='mm', offset=(0, 0), rotation=0, scale=1)
    for n in names:
        doc.layouts.delete(n)
    lay.add_lwpolyline([(20, 10), (831, 10), (831, 584), (20, 584)], close=True, dxfattribs={'layer': 'ROT-MARCO', 'const_width': 0.5})
    lay.add_auto_blockref('ROTULO_ANDES', (651, 10), GENERICOS, dxfattribs={'layer': 'ROT-MARCO'})
    # el bloque guarda valores por defecto en ATTDEF: limpiarlos también
    for e in doc.blocks.get('ROTULO_ANDES'):
        if e.dxftype() == 'ATTDEF' and e.dxf.tag in GENERICOS:
            e.dxf.text = GENERICOS[e.dxf.tag]
    doc.saveas(out)


if __name__ == '__main__':
    crear(sys.argv[1], sys.argv[2])
