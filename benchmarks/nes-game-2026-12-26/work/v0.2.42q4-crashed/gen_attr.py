#!/usr/bin/env python3
"""Generate attr.inc: 64-byte radial attribute table (center dark/far, edges bright/near)."""
def pal_for(tx, ty):
    dx = abs(tx - 16)
    dy = abs(ty - 13)
    d = (dx*dx + dy*dy) ** 0.5
    if d < 5:  return 2   # far/center dark
    if d < 11: return 1   # mid
    return 0              # near/edges bright

out = []
for ay in range(8):
    for ax in range(8):
        b = 0
        # quadrant order: TL(bits0-1), TR(2-3), BL(4-5), BR(6-7)
        quads = [(ax*4,   ay*4),   (ax*4+2, ay*4),
                 (ax*4,   ay*4+2), (ax*4+2, ay*4+2)]
        for i,(qx,qy) in enumerate(quads):
            p = pal_for(qx, qy)
            b |= (p & 3) << (2*i)
        out.append(b)

with open("attr.inc", "w") as f:
    f.write("; generated radial attribute table\nattrtab:\n")
    for i in range(0, 64, 8):
        f.write("  .byte " + ",".join(str(x) for x in out[i:i+8]) + "\n")
print("wrote attr.inc")
print(" ".join(str(x) for x in out))