chr.bin: chr.py
	python3 chr.py

levels.inc: levels.py
	python3 levels.py

mirage.nes: main.s levels.inc chr.bin cnrom.cfg
	ca65 -g main.s -o main.o
	ld65 -C cnrom.cfg -o mirage.nes main.o

clean:
	rm -f main.o mirage.nes chr.bin levels.inc
