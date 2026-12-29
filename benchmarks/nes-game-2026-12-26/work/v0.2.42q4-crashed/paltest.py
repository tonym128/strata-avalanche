#!/usr/bin/env python3
# temporary: render all 64 palette colours as text screen to calibrate art
tiles = []
# tile 0 blank, tile 1 = solid color index 1,2,3 pattern: use 3 tiles: rows of colors
def tile(px):
    import numpy as np
    px = np.asarray(px, np.uint8).reshape(8, 8)
    return np.packbits(px & 1, axis=1).tobytes() + np.packbits(px >> 1, axis=1).tobytes()
import numpy as np
y, x = np.mgrid[0:8, 0:8]
t_blank = np.zeros((8, 8))
t_1 = np.full((8, 8), 1)
t_2 = np.full((8, 8), 2)
t_3 = np.full((8, 8), 3)
bg = b"".join(tile(t) for t in [t_blank, t_1, t_2, t_3]).ljust(4096, b"\0")
sp = b"".join(tile(t_blank) for _ in range(256))
open("chr.bin", "wb").write(bg + sp)