# FROSTBOUND — build the shipped ROM.
# game.nes = the BX3D 3D viewer (g3.s): it embeds the pre-rendered cave CHR
# (chr.bin, produced by `python3 gen.py`) plus the selected nametables.
# NOTE: chr.bin must be gen.py's output (TILELIB + sprites). The kit starter
# (main.s + chr.py) is an alternative minimal build kept for reference.
game.nes: g3.s game.cfg chr.bin
	ca65 g3.s -o g3.o
	ld65 -C game.cfg -o game.nes g3.o

# Regenerate the 3D CHR + nametables (slow: renders 482 views).
chr.bin ntsel.bin: gen.py
	python3 gen.py

# Alternative minimal base program (text + sprite), not shipped:
base: main.s game.cfg
	ca65 -g main.s -o main.o
	ld65 -C game.cfg -o base.nes main.o

clean:
	rm -f g3.o main.o game.nes base.nes