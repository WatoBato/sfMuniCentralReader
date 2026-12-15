"""Find train icons on the three track rows and read their state."""
import numpy as np
from .palette import ix

WIDTH, HEIGHT = 1860, 800
TRACKS = {'top': 407.5, 'mid': 438.5, 'bottom': 468.5}
# Board platform code, left x, right x (pixels). Top track = 'L' side, bottom track = 'R' side.
PLATFORMS = [
    ('WE', 26, 42), ('FH', 166, 182), ('CA', 347, 364), ('CH', 469, 485),
    ('VN', 782, 799), ('CC', 854, 881), ('PO', 945, 972), ('MO', 1026, 1053), ('EM', 1154, 1171),
    ('MN', 1248, 1263), ('FP', 1407, 1424),
    ('TT', 1514, 1529), ('CT', 1537, 1554), ('US', 1695, 1712), ('YB', 1777, 1795), ('BP', 1826, 1842),
]
DARK = np.zeros(16, bool)
DARK[[ix['black'], ix['darkGray']]] = True
FILLS = ('white', 'teal', 'darkRed', 'magenta', 'yellow', 'lightGray', 'cyan', 'red', 'green', 'blue', 'orange')


def findIcons(q):
    icons = []
    for track, yc in TRACKS.items():
        top, bot = int(yc - 5.5), int(yc + 6.5)
        best = None
        for dt in (-1, 0, 1):
            for db in (-1, 0, 1):
                m = DARK[q[top + dt]] & DARK[q[bot + db]]
                if best is None or m.sum() > best.sum():
                    best = m
        m = best.copy()
        m[1:-1] |= best[:-2] & best[2:]
        edges = np.flatnonzero(np.diff(np.r_[0, m.astype(int), 0]))
        for a, b in zip(edges[::2], edges[1::2]):
            w = b - a
            if w < 12:
                continue
            k = max(1, round(w / 18))
            step = w / k
            for j in range(k):
                icons.append(classify(q, track, int(a + j * step), int(a + (j + 1) * step), top, bot))
    return icons


def classify(q, track, x0, x1, top, bot):
    inner = q[top + 2:bot - 1, x0 + 2:x1 - 1]
    counts = np.bincount(inner.ravel(), minlength=16)
    n = max(inner.size, 1)
    fills = {c: counts[ix[c]] / n for c in FILLS}
    fill = max(fills, key=fills.get)
    plat = None
    for name, a, b in PLATFORMS:
        if x1 > a and x0 < b:
            plat = name
    return {'track': track, 'x': (x0 + x1) / 2, 'x0': x0, 'x1': x1, 'fill': fill,
            'fillShare': round(float(fills[fill]), 2), 'black': round(float(counts[ix['black']] / n), 2), 'platform': plat}
