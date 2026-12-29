#!/usr/bin/env python3
"""chart chr: 4 solid tiles (all pixels = 0,1,2,3)."""
import numpy as np
def tile(px):
    px = np.asarray(px, np.uint8).reshape(8,8)
    return np.packbits(px & 1, axis=1).tobytes() + np.packbits(px >> 1, axis=1).tobytes()
out = b""
for v in range(4):
    out += tile(np.full((8,8), v, np.uint8))
out = out.ljust(4096, b"\0") + b"\0"*4096
open("chr.bin","wb").write(out)