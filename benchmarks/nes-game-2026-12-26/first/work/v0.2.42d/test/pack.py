#!/usr/bin/env python3
"""Pack a raw 32KB PRG binary + 8KB CHR bin into an iNES NROM file."""
import sys
prg = open(sys.argv[1],'rb').read()
chr = open(sys.argv[2],'rb').read()
assert len(prg) == 32768, len(prg)
chr = chr + b'\x00'*(8192-len(chr))
assert len(chr) == 8192
out = b'NES\x1a' + bytes([2, 1, 0, 0]) + b'\x00'*8 + prg + chr
open(sys.argv[3],'wb').write(out)
print("packed", sys.argv[3], len(out))