CL65 = cl65 -t nes

all: game.nes

game.nes: game.o views.o mychr.o
	$(CL65) -C game.cfg -o game.nes game.o views.o mychr.o

game.o: game.c game.h
	$(CL65) -c -O2 game.c

views.o: views.c game.h
	$(CL65) -c -O2 views.c

mychr.o: mychr.s chr.bin
	$(CL65) -c mychr.s

chr.bin views.c: render.py rb_data.py rb_sprites.py
	python3 render.py

clean:
	rm -f game.nes *.o views.c chr.bin prev_*.png