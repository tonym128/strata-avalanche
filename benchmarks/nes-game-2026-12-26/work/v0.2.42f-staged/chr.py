#!/usr/bin/env python3
"""Generates chr.bin, title.nt/.at, play.nt/.at for FROSTBOUND stage 1.

Draws two 256x240 screens as colour-index arrays (0-3), dedupes 8x8 tiles into
pattern table 0 (256 tiles), writes name tables and attribute tables.
"""
import numpy as np

W, H = 256, 240

FONT = {
    'F': ["1111111","1111111","1100000","1100000","1111100","1111100","1100000","1100000"],
    'R': ["1111110","1100011","1100011","1111110","1111000","1101100","1100110","1100011"],
    'O': ["0111110","1100011","1100011","1100011","1100011","1100011","1100011","0111110"],
    'S': ["0111111","1100000","1100000","0111110","0000011","0000011","1100011","0111110"],
    'T': ["1111111","1111111","0011100","0011100","0011100","0011100","0011100","0011100"],
    'B': ["1111110","1100011","1100011","1111110","1100011","1100011","1100011","1111110"],
    'U': ["1100011","1100011","1100011","1100011","1100011","1100011","1100011","0111110"],
    'N': ["1100011","1110011","1111011","1101111","1100111","1100011","1100011","1100011"],
    'D': ["1111100","1100110","1100011","1100011","1100011","1100011","1100110","1111100"],
    'A': ["0111110","1100011","1100011","1111111","1111111","1100011","1100011","1100011"],
    'G': ["0111110","1100011","1100000","1100000","1101111","1100011","1100011","0111110"],
    'E': ["1111111","1111111","1100000","1100000","1111100","1111100","1100000","1111111"],
    'P': ["1111110","1100011","1100011","1111110","1100000","1100000","1100000","1100000"],
    '1': ["0011100","0111100","0011100","0011100","0011100","0011100","0011100","1111111"],
    'Y': ["1100011","1100011","0110110","0011100","0011100","0011100","0011100","0011100"],
    'V': ["1100011","1100011","1100011","1100011","1100011","0110110","0011100","0001000"],
    'K': ["1100011","1100110","1101000","1110000","1110000","1101000","1100110","1100011"],
    'I': ["1111111","0011100","0011100","0011100","0011100","0011100","0011100","1111111"],
    ' ': ["0000000","0000000","0000000","0000000","0000000","0000000","0000000","0000000"],
}


def blit_text(img, text, x, y, colour, scale=1):
    cx = x
    for ch in text:
        rows = FONT[ch]
        for r in range(8):
            for c in range(7):
                if rows[r][c] == '1':
                    for sy in range(scale):
                        for sx in range(scale):
                            img[y + r * scale + sy, cx + c * scale + sx] = colour
        cx += 8 * scale + (2 if scale == 1 else 2)
    return cx - 2


def title_screen():
    img = np.zeros((H, W), np.uint8)
    rng = np.random.default_rng(42)
    # stars: single pixels on the 8-pixel grid, so each star tile stays unique
    # instead of polluting the blank tile with a stray pixel
    star = [(0, 0), (4, 3), (2, 5), (6, 1), (3, 6), (5, 2)]
    for i in range(26):
        x = int(rng.integers(0, 31)) * 8
        y = int(rng.integers(0, 29)) * 8
        dx, dy = star[i % 6]
        img[y + dy, x + dx] = 1 if i % 2 else 2
    # big title, 2x scale
    blit_text(img, "FROST", 88, 48, 2, scale=2)
    blit_text(img, "BOUND", 88, 84, 3, scale=2)
    # decorative line
    img[116, 88:168] = 2
    # subtitle
    blit_text(img, "PRESS START", 72, 140, 2, scale=1)
    blit_text(img, "A YUKI ADVENTURE", 72, 170, 1, scale=1)
    return img


def mountain(img, cx, peak_y, base_y, slope, body=1, snow=3):
    # half-width snaps to multiples of 8 so edge tiles repeat
    for y in range(peak_y, base_y):
        w = int(round((y - peak_y) * slope / 8.0)) * 8
        x0, x1 = max(0, cx - w), min(W - 1, cx + w)
        img[y, x0:x1 + 1] = body
        if y < peak_y + 16:  # snow cap
            img[y, x0:x1 + 1] = snow


def play_screen():
    img = np.full((H, W), 2, np.uint8)  # pale blue sky
    # clouds
    for (cx, cy, r) in [(40, 30, 10), (200, 50, 12), (120, 20, 8)]:
        yy, xx = np.mgrid[0:H, 0:W]
        blob = ((xx - cx) ** 2 / (r * 2.2) ** 2 + (yy - cy) ** 2 / r ** 2 < 1)
        img[blob] = 3
    # mountains
    mountain(img, 60, 55, 160, 1.1)
    mountain(img, 190, 75, 160, 1.0)
    # cave entrance: black arch in the left mountain base
    yy, xx = np.mgrid[0:H, 0:W]
    arch = (((xx - 60) ** 2 / 24 ** 2) + ((yy - 160) ** 2 / 34 ** 2) < 1) & (yy > 128)
    img[arch] = 0
    # snowy ground
    img[160:, :] = 3
    rng = np.random.default_rng(7)
    for _ in range(30):  # grey specks in the snow, on an 8-pixel grid
        x = int(rng.integers(0, 32)) * 8
        y = int(rng.integers(21, 30)) * 8
        img[y, x] = 1
        img[y + 3, x + 4] = 1
    # stage label
    blit_text(img, "STAGE 1", 8, 8, 3, scale=1)
    return img


def tile_bytes(px):
    px = np.asarray(px, np.uint8).reshape(8, 8)
    return np.packbits(px & 1, axis=1).tobytes() + np.packbits(px >> 1, axis=1).tobytes()


def build_screen(img, patterns, index):
    nt = bytearray()
    for ty in range(30):
        for tx in range(32):
            blk = img[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8]
            key = blk.tobytes()
            if key not in index:
                if len(patterns) >= 256:
                    raise SystemExit("too many tiles")
                index[key] = len(patterns)
                patterns.append(tile_bytes(blk))
            nt.append(index[key])
    return bytes(nt)


def main():
    title = title_screen()
    play = play_screen()
    patterns = [tile_bytes(np.zeros((8, 8), np.uint8))]  # tile 0 = blank
    index = {np.zeros((8, 8), np.uint8).tobytes(): 0}
    tnt = build_screen(title, patterns, index)
    pnt = build_screen(play, patterns, index)
    assert len(patterns) <= 256, len(patterns)
    patterns = (patterns + [tile_bytes(np.zeros((8, 8), np.uint8))] * 256)[:256]
    chr0 = b"".join(patterns)
    chr1 = b"".join([tile_bytes(np.zeros((8, 8), np.uint8))] * 256)  # sprite table: blank for now
    open("chr.bin", "wb").write(chr0 + chr1)
    open("title_sc.bin", "wb").write(tnt + bytes(64))        # name table + attributes (palette 0)
    open("play_sc.bin", "wb").write(pnt + bytes([1]) * 64)   # name table + attributes (palette 1)
    print("tiles used:", len(index))


if __name__ == "__main__":
    main()