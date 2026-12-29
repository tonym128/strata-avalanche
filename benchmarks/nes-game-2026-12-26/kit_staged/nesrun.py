#!/usr/bin/env python3
"""nesrun.py ROM.nes "SCRIPT" [--out PREFIX] [--every N] [--peek ADDR[,ADDR...]] : run a NES ROM without a display (Mesen core).

SCRIPT: steps separated by spaces, each FRAMES[:BUTTONS], buttons joined by + from up down left right a b start select.
  Example: "60 10:start 120 90:right 1:a 30:right+a"   (60 frames = 1 second)
A screenshot PREFIX_NNNNN.png (NNNNN = frame number) is saved after every step, or every N frames with --every.
--peek prints those CPU RAM bytes ($0000-$07FF, hex addresses) after every step. The last line says how many different colours the last
picture has, and whether the picture changed during the run.
"""
import ctypes as C
import sys
import tempfile

import numpy as np
from PIL import Image

CORE = "/usr/lib/libretro/mesen_libretro.so"
BTN = {"b": 0, "select": 2, "start": 3, "up": 4, "down": 5, "left": 6, "right": 7, "a": 8}


class Info(C.Structure):
    _fields_ = [("path", C.c_char_p), ("data", C.c_void_p), ("size", C.c_size_t), ("meta", C.c_char_p)]


class Var(C.Structure):
    _fields_ = [("key", C.c_char_p), ("value", C.c_char_p)]


class Nes:
    def __init__(self, rom: str):
        self.pad, self.frame, self.fmt, self.pic = set(), 0, 0, np.zeros((240, 256, 3), np.uint8)
        self.tmp = tempfile.mkdtemp().encode()
        self.sysdir = C.c_char_p(self.tmp)
        ENV = C.CFUNCTYPE(C.c_bool, C.c_uint, C.c_void_p)
        VID = C.CFUNCTYPE(None, C.c_void_p, C.c_uint, C.c_uint, C.c_size_t)
        self.cb = [ENV(self._env), VID(self._video), C.CFUNCTYPE(None, C.c_int16, C.c_int16)(lambda a, b: None),
                   C.CFUNCTYPE(C.c_size_t, C.c_void_p, C.c_size_t)(lambda p, n: n), C.CFUNCTYPE(None)(lambda: None),
                   C.CFUNCTYPE(C.c_int16, C.c_uint, C.c_uint, C.c_uint, C.c_uint)(self._input)]
        k = self.core = C.CDLL(CORE)
        k.retro_set_environment(self.cb[0])
        k.retro_init()
        for f, c in zip(("video_refresh", "audio_sample", "audio_sample_batch", "input_poll", "input_state"), self.cb[1:]):
            getattr(k, "retro_set_" + f)(c)
        self.rom = open(rom, "rb").read()
        if self.rom[:4] != b"NES\x1a":
            sys.exit("error: not an iNES file (the first 4 bytes must be 'NES' 1A)")
        buf = C.create_string_buffer(self.rom, len(self.rom))
        self.info = Info(rom.encode(), C.cast(buf, C.c_void_p), len(self.rom), None)
        self.keep = buf
        k.retro_load_game.restype = C.c_bool
        if not k.retro_load_game(C.byref(self.info)):
            sys.exit("error: the emulator refused this ROM (check mapper number and PRG/CHR sizes in the header)")
        k.retro_get_memory_data.restype = C.c_void_p
        k.retro_get_memory_size.restype = C.c_size_t

    def _env(self, cmd, data):
        cmd &= 0xFFFF
        if cmd == 10:
            self.fmt = C.cast(data, C.POINTER(C.c_int))[0]
            return True
        if cmd in (9, 31, 30):
            C.cast(data, C.POINTER(C.c_char_p))[0] = self.sysdir
            return True
        if cmd == 3:
            C.cast(data, C.POINTER(C.c_bool))[0] = True
            return True
        return False

    def _video(self, data, w, h, pitch):
        if not data:
            return
        raw = np.frombuffer((C.c_uint8 * (pitch * h)).from_address(data), np.uint8).reshape(h, pitch)
        if self.fmt == 1:
            self.pic = raw[:, : w * 4].reshape(h, w, 4)[:, :, 2::-1].copy()
        else:
            v = raw[:, : w * 2].copy().view("<u2").astype(np.uint16)
            self.pic = np.stack([(v >> 11 & 31) << 3, (v >> 5 & 63) << 2, (v & 31) << 3], -1).astype(np.uint8)

    def _input(self, port, device, index, i):
        return int(port == 0 and i in self.pad)

    def run(self, frames: int, buttons=()):
        self.pad = {BTN[b] for b in buttons}
        for _ in range(frames):
            self.core.retro_run()
            self.frame += 1
            yield self.pic

    def ram(self, a: int) -> int:
        p, n = self.core.retro_get_memory_data(2), self.core.retro_get_memory_size(2)
        return (C.c_uint8 * n).from_address(p)[a] if p and a < n else -1

    def png(self, path: str):
        Image.fromarray(self.pic).save(path)


def main():
    a = sys.argv[1:]
    opt = {"--out": "shot", "--every": "0", "--peek": ""}
    for k in list(opt):
        if k in a:
            i = a.index(k)
            opt[k] = a[i + 1]
            del a[i:i + 2]
    if len(a) != 2:
        sys.exit(__doc__)
    n, every, seen, files = Nes(a[0]), int(opt["--every"]), set(), []
    peek = [int(x, 16) for x in opt["--peek"].replace("$", "").split(",") if x]
    for step in a[1].split():
        f, _, b = step.partition(":")
        bs = [x for x in b.lower().split("+") if x]
        if not f.isdigit() or any(x not in BTN for x in bs):
            sys.exit(f"error: bad step {step!r}\n{__doc__}")
        for pic in n.run(min(int(f), 20000), bs):
            seen.add(hash(pic.tobytes()))
            if every and n.frame % every == 0:
                files.append(f"{opt['--out']}_{n.frame:05d}.png")
                n.png(files[-1])
        if not every:
            files.append(f"{opt['--out']}_{n.frame:05d}.png")
            n.png(files[-1])
        if peek:
            print(f"frame {n.frame} {step}: " + " ".join(f"${p:04X}={n.ram(p):02X}" for p in peek))
    print("saved", *files)
    c = len(np.unique(n.pic.reshape(-1, 3), axis=0))
    print(f"{n.frame} frames, last picture {n.pic.shape[1]}x{n.pic.shape[0]} with {c} colours, {len(seen)} different pictures in the run")


if __name__ == "__main__":
    main()
