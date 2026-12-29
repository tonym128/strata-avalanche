game.nes: main.s game.cfg chr.bin
	ca65 -g main.s -o main.o
	ld65 -C game.cfg -o game.nes main.o
chr.bin: chr.py
	python3 chr.py
