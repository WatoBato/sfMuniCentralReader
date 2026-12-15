"""Read label characters by nearest k-means center (trained on Dec 7 board frames)."""
import os
import numpy as np
from . import labels

CLASSES = ['7', '1', 'M', '2', '0', 'L', 'K', 'W', '4', '9', '5', '8', 'M', 'N', 'M', 'J', '5', 'D', '6', '3',
           '1', 'T', '0', '0', 'W', 'F', 'M', '3', 'N', '2', '2', '1', 'L', 'C', '8', '1', '*', '7', 'W', '0']
CENTERS = np.load(os.path.join(os.path.dirname(__file__), 'data', 'kmCenters.npy'))
DIGITS = set('0123456789')
LETTERS = set('ABCDEFGHIJKLMNOPQRSTUVWXYZ*')


def readChar(ch, allowed):
    v = np.r_[labels.norm(ch['mask']), ch['w'] / 12]
    d = ((CENTERS - v) ** 2).sum(1)
    for k in np.argsort(d):
        if CLASSES[k] in allowed:
            return CLASSES[k]
    return '?'


def readColumn(col):
    """A label is 5 stacked chars (prefix letter + 4-digit car), a gap, then the line letters."""
    chars = [c for c in col['chars'] if c['h'] >= 8]
    if len(chars) < 5:
        return None
    ys = [c['y'] for c in chars]
    gaps = np.diff(ys)
    split = next((i + 1 for i, g in enumerate(gaps) if g > 13), len(chars))
    head, tail = chars[:split], chars[split:]
    if len(head) != 5:
        return None
    car = readChar(head[0], LETTERS) + ''.join(readChar(c, DIGITS) for c in head[1:])
    line = ''.join(readChar(c, LETTERS) for c in tail)
    return {'car': car, 'line': line, 'x': (col['x0'] + col['x1']) / 2, 'side': col['side']}
