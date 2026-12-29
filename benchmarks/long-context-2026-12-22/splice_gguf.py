#!/usr/bin/env python3
"""Build a mixed-bit GGUF: a base shard with some layers' expert tensors replaced by another quant's.

Usage: splice_gguf.py BASE.gguf OUT.gguf DONOR.gguf=LAYERS [DONOR.gguf=LAYERS ...] [--dry-run]
LAYERS is like 0-7,32-39. Only blk.N.ffn_{gate,up,down}_exps.weight are replaced; metadata, order and every other
tensor are copied byte for byte from BASE. Sizes come from the offsets, and shapes must match.
"""
import mmap
import re
import struct
import sys
from pathlib import Path

SCALAR = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}
# ggml type: (values per block, bytes per block)
BLOCK = {0: (1, 4), 1: (1, 2), 2: (32, 18), 8: (32, 34), 10: (256, 84), 11: (256, 110), 12: (256, 144), 13: (256, 176),
         14: (256, 210), 16: (256, 66), 17: (256, 74), 18: (256, 98), 19: (256, 50), 20: (32, 18), 21: (256, 110),
         22: (256, 82), 23: (256, 136), 29: (256, 56), 30: (1, 2)}
RE_EXP = re.compile(r"blk\.(\d+)\.ffn_(?:gate|up|down)_exps\.weight$")


class Gguf:
    def __init__(self, path: str):
        self.path = path
        self.f = open(path, "rb")
        self.m = mmap.mmap(self.f.fileno(), 0, access=mmap.ACCESS_READ)
        assert self.m[:4] == b"GGUF", path
        self.nt, nkv = struct.unpack_from("<QQ", self.m, 8)
        p, self.align = 24, 32
        for _ in range(nkv):
            key, p = self._str(p)
            t, = struct.unpack_from("<I", self.m, p)
            p += 4
            if key == b"general.alignment":
                self.align, = struct.unpack_from("<I", self.m, p)
            p = self._skip(p, t)
        self.kv_end = p
        self.tensors = []  # (name, dims, type, offset, bytes)
        for _ in range(self.nt):
            name, p = self._str(p)
            nd, = struct.unpack_from("<I", self.m, p)
            dims = struct.unpack_from(f"<{nd}Q", self.m, p + 4)
            typ, off = struct.unpack_from("<IQ", self.m, p + 4 + 8 * nd)
            p += 16 + 8 * nd
            n = 1
            for d in dims:
                n *= d
            per, size = BLOCK[typ]
            self.tensors.append((name.decode(), dims, typ, off, n // per * size))
        self.data = -(-p // self.align) * self.align
        self.by = {t[0]: t for t in self.tensors}
        last = max(self.tensors, key=lambda t: t[3])
        assert self.data + last[3] + last[4] <= len(self.m), f"{path}: truncated"

    def _str(self, p):
        n, = struct.unpack_from("<Q", self.m, p)
        return self.m[p + 8:p + 8 + n], p + 8 + n

    def _skip(self, p, t):
        if t == 8:
            return self._str(p)[1]
        if t == 9:
            et, n = struct.unpack_from("<IQ", self.m, p)
            p += 12
            if et != 8:
                return p + n * SCALAR[et]
            for _ in range(n):
                p = self._str(p)[1]
            return p
        return p + SCALAR[t]


def layers(spec: str) -> set[int]:
    out: set[int] = set()
    for part in spec.split(","):
        a, _, b = part.partition("-")
        out |= set(range(int(a), int(b or a) + 1))
    return out


def main() -> None:
    dry = "--dry-run" in sys.argv
    args = [a for a in sys.argv[1:] if a != "--dry-run"]
    if len(args) < 3:
        sys.exit(__doc__)
    base, out = Gguf(args[0]), Path(args[1])
    donor: dict[int, Gguf] = {}
    for spec in args[2:]:
        path, _, ls = spec.rpartition("=")
        g = Gguf(path)
        donor.update({n: g for n in layers(ls)})
    plan, off, exp = [], 0, 0
    for t in base.tensors:
        src, m = base, RE_EXP.match(t[0])
        if m and int(m[1]) in donor:
            src = donor[int(m[1])]
            assert src.by[t[0]][1] == t[1], f"shape differs: {t[0]}"
            t = src.by[t[0]]
        plan.append((src, t, off))
        off = -(-(off + t[4]) // base.align) * base.align
        if m and int(m[1]) < 40:
            exp += t[4]
    print(f"experts of layers 0-39: {exp / 2**30:.2f} GiB; file {off / 2**30:.2f} GiB")
    if dry:
        return
    tmp = out.with_suffix(".tmp")
    with open(tmp, "wb") as f:
        f.write(base.m[:base.kv_end])
        for _, (name, dims, typ, _, _), o in plan:
            b = name.encode()
            f.write(struct.pack("<Q", len(b)) + b + struct.pack(f"<I{len(dims)}QIQ", len(dims), *dims, typ, o))
        f.write(b"\0" * (-f.tell() % base.align))
        start = f.tell()
        for src, t, o in plan:
            f.write(b"\0" * (start + o - f.tell()))
            a, end = src.data + t[3], src.data + t[3] + t[4]
            while a < end:
                f.write(src.m[a:min(a + 2**26, end)])
                a += 2**26
        f.write(b"\0" * (-f.tell() % base.align))
    chk = Gguf(str(tmp))  # read back: every tensor byte-equal to its source
    for src, t, _ in plan:
        c = chk.by[t[0]]
        assert c[1:3] == t[1:3] and chk.m[chk.data + c[3]:chk.data + c[3] + c[4]] == src.m[src.data + t[3]:src.data + t[3] + t[4]], t[0]
    tmp.rename(out)
    print(f"wrote {out}, verified {len(plan)} tensors against their sources")


if __name__ == "__main__":
    main()
