#!/usr/bin/env python3
"""Generate crisp 640x380 preview PNG screenshots for the OpenManager Store.

Uses only the Python standard library so CI and contributors need no Pillow.
"""

import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
W, H = 640, 380

# Minimal crisp 5x7 uppercase/lowercase/symbol bitmap font.
FONT = {
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    "$": ["00100", "01111", "10100", "01110", "00101", "11110", "00100"],
    "(": ["00010", "00100", "01000", "01000", "01000", "00100", "00010"],
    ")": ["01000", "00100", "00010", "00010", "00010", "00100", "01000"],
    "+": ["00000", "00100", "00100", "11111", "00100", "00100", "00000"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    "/": ["00001", "00010", "00010", "00100", "01000", "01000", "10000"],
    ":": ["00000", "01100", "01100", "00000", "01100", "01100", "00000"],
    ">": ["10000", "01000", "00100", "00010", "00100", "01000", "10000"],
    "[": ["01110", "01000", "01000", "01000", "01000", "01000", "01110"],
    "]": ["01110", "00010", "00010", "00010", "00010", "00010", "01110"],
    "_": ["00000", "00000", "00000", "00000", "00000", "00000", "11111"],
    '"': ["01010", "01010", "00000", "00000", "00000", "00000", "00000"],
    "'": ["00100", "00100", "00000", "00000", "00000", "00000", "00000"],
    ",": ["00000", "00000", "00000", "00000", "00100", "00100", "01000"],
    "·": ["00000", "00000", "00000", "00100", "00000", "00000", "00000"],
    "|": ["00100", "00100", "00100", "00100", "00100", "00100", "00100"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "D": ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "J": ["00111", "00010", "00010", "00010", "10010", "10010", "01100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "a": ["00000", "00000", "01110", "00001", "01111", "10001", "01111"],
    "b": ["10000", "10000", "11110", "10001", "10001", "10001", "11110"],
    "c": ["00000", "00000", "01110", "10000", "10000", "10001", "01110"],
    "d": ["00001", "00001", "01111", "10001", "10001", "10001", "01111"],
    "e": ["00000", "00000", "01110", "10001", "11111", "10000", "01110"],
    "f": ["00110", "01001", "01000", "11110", "01000", "01000", "01000"],
    "g": ["00000", "01111", "10001", "10001", "01111", "00001", "01110"],
    "h": ["10000", "10000", "11110", "10001", "10001", "10001", "10001"],
    "i": ["00100", "00000", "01100", "00100", "00100", "00100", "01110"],
    "j": ["00010", "00000", "00110", "00010", "00010", "10010", "01100"],
    "k": ["10000", "10000", "10010", "10100", "11000", "10100", "10010"],
    "l": ["01100", "00100", "00100", "00100", "00100", "00100", "01110"],
    "m": ["00000", "00000", "11010", "10101", "10101", "10001", "10001"],
    "n": ["00000", "00000", "11110", "10001", "10001", "10001", "10001"],
    "o": ["00000", "00000", "01110", "10001", "10001", "10001", "01110"],
    "p": ["00000", "11110", "10001", "10001", "11110", "10000", "10000"],
    "q": ["00000", "01111", "10001", "10001", "01111", "00001", "00001"],
    "r": ["00000", "00000", "10110", "11001", "10000", "10000", "10000"],
    "s": ["00000", "00000", "01111", "10000", "01110", "00001", "11110"],
    "t": ["01000", "01000", "11110", "01000", "01000", "01001", "00110"],
    "u": ["00000", "00000", "10001", "10001", "10001", "10011", "01101"],
    "v": ["00000", "00000", "10001", "10001", "10001", "01010", "00100"],
    "w": ["00000", "00000", "10001", "10001", "10101", "11011", "10001"],
    "x": ["00000", "00000", "10001", "01010", "00100", "01010", "10001"],
    "y": ["00000", "10001", "10001", "01111", "00001", "00010", "01100"],
    "z": ["00000", "00000", "11111", "00010", "00100", "01000", "11111"],
}


class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.buf = bytearray(bytes((*bg, 255)) * (w * h))

    def fill_rect(self, x0, y0, x1, y1, color, r=0):
        x0i, y0i = max(0, int(x0)), max(0, int(y0))
        x1i, y1i = min(self.w, int(x1)), min(self.h, int(y1))
        for y in range(y0i, y1i):
            for x in range(x0i, x1i):
                if r > 0:
                    dx = max(x0 + r - x, 0, x - (x1 - r - 1))
                    dy = max(y0 + r - y, 0, y - (y1 - r - 1))
                    if dx * dx + dy * dy > r * r:
                        continue
                i = (y * self.w + x) * 4
                self.buf[i] = color[0]
                self.buf[i + 1] = color[1]
                self.buf[i + 2] = color[2]
                self.buf[i + 3] = 255

    def stroke_rect(self, x0, y0, x1, y1, color, t=1, r=0):
        self.fill_rect(x0, y0, x1, y1, color, r)
        self.fill_rect(x0 + t, y0 + t, x1 - t, y1 - t, (0x0B, 0x11, 0x10), max(0, r - t))

    def draw_text(self, x, y, text, color, scale=2):
        cx = x
        for ch in text:
            glyph = FONT.get(ch) or FONT.get(ch.upper()) or FONT[" "]
            for row_i, row in enumerate(glyph):
                for col_i, bit in enumerate(row):
                    if bit == "1":
                        self.fill_rect(
                            cx + col_i * scale,
                            y + row_i * scale,
                            cx + (col_i + 1) * scale,
                            y + (row_i + 1) * scale,
                            color,
                        )
            cx += 6 * scale

    def encode_png(self):
        def chunk(tag, data):
            return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

        raw = bytearray()
        row = self.w * 4
        for y in range(self.h):
            raw.append(0)
            raw.extend(self.buf[y * row : (y + 1) * row])
        return (
            b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", self.w, self.h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b"")
        )


BG = (0x09, 0x0F, 0x0E)
CARD = (0x12, 0x1C, 0x19)
CARD_ALT = (0x16, 0x24, 0x20)
BORDER = (0x1E, 0x36, 0x2E)
EMERALD = (0x10, 0xB9, 0x81)
MINT = (0xA7, 0xF3, 0xD0)
TEXT = (0xEC, 0xFF, 0xF8)
MUTED = (0x7F, 0xA3, 0x96)
PY_BLUE = (0x5A, 0x9F, 0xD4)
PY_YELLOW = (0xFF, 0xD4, 0x3B)


def build_run_python():
    c = Canvas(W, H, BG)
    c.fill_rect(22, 22, W - 22, H - 22, BORDER, 16)
    c.fill_rect(24, 24, W - 24, H - 24, CARD, 14)
    # Top bar
    c.fill_rect(24, 24, W - 24, 72, CARD_ALT, 12)
    c.fill_rect(24, 58, W - 24, 72, CARD_ALT, 0)
    c.fill_rect(44, 42, 56, 54, (0xEF, 0x44, 0x44), 6)
    c.fill_rect(64, 42, 76, 54, PY_YELLOW, 6)
    c.fill_rect(84, 42, 96, 54, EMERALD, 6)
    c.draw_text(118, 41, "OpenManager Terminal · Python Runner", TEXT, 2)
    # Terminal output
    c.draw_text(44, 98, "$ python3 /sdcard/hello.py", PY_BLUE, 2)
    c.draw_text(44, 130, "Hello, OpenManager!", EMERALD, 3)
    c.draw_text(44, 174, "[Process completed (exit 0)]", MUTED, 2)
    # Settings card hint
    c.fill_rect(42, 224, W - 42, 336, BORDER, 12)
    c.fill_rect(44, 226, W - 44, 334, (0x0D, 0x15, 0x13), 10)
    c.draw_text(62, 244, "Settings (tap gear icon)", PY_YELLOW, 2)
    c.draw_text(62, 274, "· python_bin: Termux or custom path", TEXT, 2)
    c.draw_text(62, 300, "· unbuffered (-u) · use_root (Termux)", MUTED, 2)
    return c.encode_png()


def build_text_translator():
    c = Canvas(W, H, BG)
    c.fill_rect(22, 22, W - 22, H - 22, BORDER, 16)
    c.fill_rect(24, 24, W - 24, H - 24, CARD, 14)
    c.fill_rect(24, 24, W - 24, 72, CARD_ALT, 12)
    c.fill_rect(24, 58, W - 24, 72, CARD_ALT, 0)
    c.draw_text(44, 41, "Translate (Plugin) · 11 Languages", TEXT, 2)
    # Language chip
    c.fill_rect(44, 96, 200, 128, EMERALD, 14)
    c.draw_text(60, 105, "Target: ES", (0x09, 0x0F, 0x0E), 2)
    # Source & Result boxes
    c.fill_rect(44, 148, W - 44, 222, BORDER, 10)
    c.fill_rect(46, 150, W - 46, 220, (0x0D, 0x15, 0x13), 8)
    c.draw_text(64, 164, "SOURCE", MUTED, 2)
    c.draw_text(64, 188, "Fast, secure extensions for OM", TEXT, 2)

    c.fill_rect(44, 240, W - 44, 326, EMERALD, 10)
    c.fill_rect(46, 242, W - 46, 324, (0x0D, 0x1A, 0x16), 8)
    c.draw_text(64, 256, "TRANSLATION (cached in dialog)", MINT, 2)
    c.draw_text(64, 282, "Extensiones rapidas y seguras", TEXT, 2)
    return c.encode_png()


def build_cyber_emerald():
    c = Canvas(W, H, BG)
    # Drawer mockup on left
    c.fill_rect(22, 22, 232, H - 22, BORDER, 14)
    c.fill_rect(24, 24, 230, H - 24, (0x0E, 0x16, 0x14), 12)
    c.fill_rect(24, 24, 230, 88, (0x09, 0x0F, 0x0E), 10)
    c.draw_text(42, 46, "OpenManager", TEXT, 2)
    c.draw_text(42, 68, "Cyber Emerald", EMERALD, 2)
    for i, label in enumerate(["Internal", "Terminal", "Editor", "Plugins"]):
        y = 112 + i * 44
        c.fill_rect(40, y, 64, y + 24, (0x16, 0x24, 0x20), 12)
        c.fill_rect(47, y + 7, 57, y + 17, EMERALD, 4)
        c.draw_text(78, y + 5, label, TEXT, 2)
    c.fill_rect(24, H - 64, 230, H - 62, BORDER, 0)
    c.draw_text(38, H - 48, "About | Exit", MUTED, 2)
    # Main pane + toolbar + bottom bar on right
    c.fill_rect(248, 22, W - 22, H - 22, BORDER, 14)
    c.fill_rect(250, 24, W - 24, H - 24, (0x11, 0x1A, 0x18), 12)
    c.fill_rect(250, 24, W - 24, 72, (0x0B, 0x11, 0x10), 10)
    c.draw_text(270, 42, "17 Custom Emerald Icons", MINT, 2)
    for i, name in enumerate(["toolbar_menu", "toolbar_more", "terminal_send", "bottom_home"]):
        y = 100 + i * 42
        c.fill_rect(270, y, 594, y + 32, CARD_ALT, 8)
        c.fill_rect(282, y + 9, 296, y + 23, EMERALD, 4)
        c.draw_text(312, y + 9, name, TEXT, 2)
    # Swatches
    for i, col in enumerate([(0x10, 0xB9, 0x81), (0x0B, 0x11, 0x10), (0x16, 0x22, 0x1F), (0xA7, 0xF3, 0xD0), (0xEC, 0xFF, 0xF8)]):
        sx = 270 + i * 64
        c.fill_rect(sx, 292, sx + 52, 336, BORDER, 8)
        c.fill_rect(sx + 2, 294, sx + 50, 334, col, 6)
    return c.encode_png()


def main():
    outputs = {
        ROOT / "plugins/run-python/preview.png": build_run_python(),
        ROOT / "plugins/text-translator/preview.png": build_text_translator(),
        ROOT / "themes/cyber-emerald/preview.png": build_cyber_emerald(),
    }
    for path, data in outputs.items():
        path.write_bytes(data)
        print(f"{path.relative_to(ROOT)} ({len(data)} bytes)")


if __name__ == "__main__":
    main()
