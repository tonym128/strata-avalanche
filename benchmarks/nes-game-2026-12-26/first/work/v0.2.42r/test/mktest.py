import struct, os
os.makedirs("build", exist_ok=True)
# CHR: 8KB. tile0=0, tile1=0x55, tile2=0xAA, tile3=0xFF
chr = bytearray(8192)
for i in range(16): chr[8 + i] = 0x55
for i in range(16): chr[24 + i] = 0xAA
for i in range(16): chr[40 + i] = 0xFF
open("build/test.chr", "wb").write(chr)
# link PRG
os.system("ca65 -o build/test.o test/test.s")
os.system("ld65 -o build/test.prg --config test/test.cfg build/test.o")
prg = open("build/test.prg", "rb").read()
hdr = b"NES\x1a" + bytes([len(prg)//16384, len(chr)//8192] + [0]*10)
open("test.nes", "wb").write(hdr + prg + bytes(chr))
print("prg", len(prg), "chr", len(chr))