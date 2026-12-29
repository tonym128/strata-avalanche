import numpy as np

def tile(px):
    px = np.asarray(px, np.uint8).reshape(8, 8)
    return np.packbits(px & 1, axis=1).tobytes() + np.packbits(px >> 1, axis=1).tobytes()

tiles = []
for c in range(16):
    t = np.full((8, 8), c, np.uint8)
    tiles.append(t)
out = b"".join(tile(t) for t in tiles).ljust(4096, b"\0") + b"\0" * 4096
open("pal_test.chr", "wb").write(out)