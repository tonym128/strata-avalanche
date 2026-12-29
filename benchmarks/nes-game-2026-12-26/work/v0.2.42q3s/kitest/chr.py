#!/usr/bin/env python3
"""Writes chr.bin, 8 KB = 2 pattern tables of 256 tiles. A tile is 8x8 pixels of colour 0-3: 8 bytes with the low bits, then 8 bytes with the high bits."""
import numpy as np


def tile(px) -> bytes:
    px = np.asarray(px, np.uint8).reshape(8, 8)
    return np.packbits(px & 1, axis=1).tobytes() + np.packbits(px >> 1, axis=1).tobytes()


y, x = np.mgrid[0:8, 0:8]
bg = [np.zeros((8, 8)), np.full((8, 8), 3), (x + y) % 2 * 2, x // 2]          # tiles 0-3 of the background
sp = [np.zeros((8, 8)), ((x - 3.5) ** 2 + (y - 3.5) ** 2 < 14) * 2]           # tiles 0-1 of the sprites
out = b"".join(tile(t) for t in bg).ljust(4096, b"\0") + b"".join(tile(t) for t in sp).ljust(4096, b"\0")
open("chr.bin", "wb").write(out)
