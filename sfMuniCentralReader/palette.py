"""The board's 16 colors. Every pixel snaps to the nearest one."""
import numpy as np

PALETTE = {
    'bg': (153, 153, 153), 'cyan': (0, 255, 255), 'black': (0, 0, 0), 'white': (255, 255, 255),
    'navy': (0, 0, 128), 'orange': (255, 128, 0), 'red': (255, 0, 0), 'yellow': (255, 255, 0),
    'magenta': (255, 0, 255), 'green': (0, 255, 0), 'brown': (128, 64, 0), 'lightGray': (200, 200, 200),
    'blue': (0, 0, 255), 'darkRed': (128, 0, 0), 'teal': (0, 128, 128), 'darkGray': (80, 80, 80),
}
NAMES = list(PALETTE)
COLORS = np.array([PALETTE[n] for n in NAMES], dtype=np.int32)
ix = {n: i for i, n in enumerate(NAMES)}


def quantize(rgb):
    """HxWx3 uint8 RGB -> HxW palette index (uint8). Row by row to keep memory low."""
    out = np.empty(rgb.shape[:2], np.uint8)
    for y in range(0, rgb.shape[0], 100):
        a = rgb[y:y + 100].astype(np.int32)
        d = ((a[:, :, None, :] - COLORS[None, None]) ** 2).sum(-1)
        out[y:y + 100] = d.argmin(-1)
    return out
