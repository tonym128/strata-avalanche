game.nes: main.s views.s game.cfg chr.bin tileids.inc
	ca65 -g main.s -o main.o
	ca65 views.s -o views.o
	ld65 -C game.cfg -o game.nes main.o views.o
chr.bin tileids.inc: render.py
	python3 render.py