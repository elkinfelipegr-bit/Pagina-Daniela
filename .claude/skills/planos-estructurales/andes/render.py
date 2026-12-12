"""Vistas previas: python -m andes.render planos.dxf salida.pdf  (todas las láminas, A1 a 80 dpi)"""
import sys, io, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from ezdxf import recover
from ezdxf.addons.drawing import RenderContext, Frontend
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
from ezdxf.addons.drawing.config import Configuration, BackgroundPolicy
from PIL import Image


def lamina_png(doc, nombre, dpi=80):
    lay = doc.layouts.get(nombre)
    fig = plt.figure(figsize=(841 / 25.4, 594 / 25.4))
    ax = fig.add_axes([0, 0, 1, 1])
    Frontend(RenderContext(doc), MatplotlibBackend(ax), config=Configuration(background_policy=BackgroundPolicy.WHITE)).draw_layout(lay, finalize=True)
    ax.set_xlim(0, 841); ax.set_ylim(0, 594); ax.set_aspect('equal')
    buf = io.BytesIO(); fig.savefig(buf, dpi=dpi, format='png'); plt.close(fig)
    buf.seek(0)
    return Image.open(buf).convert('RGB')


if __name__ == '__main__':
    doc, _ = recover.readfile(sys.argv[1])
    ims = [lamina_png(doc, l.name, int(sys.argv[3]) if len(sys.argv) > 3 else 80) for l in doc.layouts if l.name != 'Model']
    ims[0].save(sys.argv[2], save_all=True, append_images=ims[1:])
