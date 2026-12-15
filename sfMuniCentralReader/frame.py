"""Turn one board image into a list of trains."""
import io
import os
import numpy as np
from PIL import Image
from . import board, labels, ocr
from .palette import quantize

STATIC = np.load(os.path.join(os.path.dirname(__file__), 'data', 'staticMap.npz'))['static']
SIDES = {'top': ('above',), 'bottom': ('below',), 'mid': ('above', 'below')}


def loadImage(src):
    """src: path, bytes, or PIL image -> palette-index array."""
    if isinstance(src, (bytes, bytearray)):
        src = Image.open(io.BytesIO(src))
    elif not isinstance(src, Image.Image):
        src = Image.open(src)
    rgb = np.asarray(src.convert('RGB'))
    if rgb.shape[:2] != (board.HEIGHT, board.WIDTH):
        raise ValueError(f'unexpected board size {rgb.shape[1]}x{rgb.shape[0]}')
    return quantize(rgb)


def parseFrame(src):
    """Return trains: track, x, platform, fill (teal/white/...), doors (black box shown), car, line."""
    q = src if isinstance(src, np.ndarray) else loadImage(src)
    icons = board.findIcons(q)
    labs = [l for l in (ocr.readColumn(c) for c in labels.columns(q, STATIC)) if l]
    used = set()
    trains = []
    for ic in icons:
        best, bestDist = None, 14
        for j, l in enumerate(labs):
            if l['side'] in SIDES[ic['track']] and j not in used and abs(l['x'] - ic['x']) < bestDist:
                best, bestDist = j, abs(l['x'] - ic['x'])
        tr = {'track': ic['track'], 'x': float(ic['x']), 'platform': ic['platform'], 'fill': ic['fill'],
              'doors': bool(ic['black'] > 0.2)}
        if best is not None:
            used.add(best)
            tr['car'] = labs[best]['car']
            tr['line'] = labs[best]['line']
        trains.append(tr)
    return trains
