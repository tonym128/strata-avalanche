#!/usr/bin/env python3
import numpy as np
# 4x4 swatch grid. swatch(p,s) = tile rows 4p..4p+3, cols 4s..4s+3, tile index s, palette p.
nt = np.zeros((30,32), np.uint8)
for p in range(4):
    for s in range(4):
        nt[4*p:4*p+4, 4*s:4*s+4] = s
open("nt.bin","wb").write(nt.reshape(-1).tobytes())
# attribute: byte(p*8+s) all four 2-bit fields = p
at = np.zeros(64, np.uint8)
for p in range(4):
    for s in range(4):
        v = p | (p<<2) | (p<<4) | (p<<6)
        at[p*8+s] = v
open("at.bin","wb").write(at.tobytes())
print("ok")