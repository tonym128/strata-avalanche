all: game.nes

game.nes: game.s game.cfg views.bin cells.bin lookup.bin chr.bin
	cl65 -t nes -C game.cfg -o game.nes game.s

# renderer first (writes views/cells/lookup + a bg-only chr.bin)
views.bin cells.bin lookup.bin: tools/render.py
	python3 tools/render.py

# then add sprites+font to chr.bin (must run AFTER render.py)
chr.bin: tools/genchr.py views.bin
	python3 tools/genchr.py

clean:
	rm -f game.nes game.o

.PHONY: all clean