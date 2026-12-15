"""Cut the vertical train labels (e.g. W2042 / KK) into character masks."""
import numpy as np
from .palette import ix

REGIONS = {'above': (245, 364), 'below': (518, 660)}
NONINK = np.zeros(16, bool)
NONINK[[ix['bg'], ix['lightGray'], ix['cyan']]] = True
GLYPH_W, GLYPH_H = 8, 10


def runs(mask):
    d = np.flatnonzero(np.diff(np.r_[0, mask.astype(int), 0]))
    return list(zip(d[::2], d[1::2]))


def columns(q, static):
    out = []
    for side, (y0, y1) in REGIONS.items():
        sub = q[y0:y1]
        ink = ~NONINK[sub] & (static[y0:y1] == ix['bg'])
        colInk = ink.sum(0) >= 2
        colInk[1:-1] |= colInk[:-2] & colInk[2:]
        for a, b in runs(colInk):
            if b - a < 3:
                continue
            block = ink[:, a:b]
            chars = []
            for r0, r1 in runs(block.any(1)):
                if r1 - r0 < 4:
                    continue
                m = block[r0:r1]
                cols = np.flatnonzero(m.any(0))
                m = m[:, cols[0]:cols[-1] + 1]
                colors = np.bincount(sub[r0:r1, a:b][block[r0:r1]], minlength=16)
                chars.append({'y': y0 + r0, 'h': r1 - r0, 'w': m.shape[1], 'mask': m, 'color': int(np.argmax(colors))})
            if chars:
                out.append({'side': side, 'x0': a, 'x1': b, 'chars': chars})
    return out


def norm(m):
    h, w = m.shape
    ys = (np.arange(GLYPH_H) * h / GLYPH_H).astype(int)
    xs = (np.arange(GLYPH_W) * w / GLYPH_W).astype(int)
    return m[ys][:, xs].astype(np.float32).ravel()
