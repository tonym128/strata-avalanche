game.nes: main.s game.cfg chr.bin title_sc.bin play_sc.bin
	ca65 -g main.s -o main.o
	ld65 -C game.cfg -o game.nes main.o
chr.bin title_sc.bin play_sc.bin: chr.py
	python3 chr.py