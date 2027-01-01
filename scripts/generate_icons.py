#!/usr/bin/env python3
"""Draw the theme's RGBA PNG icons, and those of R2 Decompiler, OM Music and LocalSend, using only the Python stdlib.

The icons of the other plugins are logos, not drawn here: see "Credits" in README.md.

Every glyph is a signed distance function (negative inside, in pixels), so
edges get exact one-pixel anti-aliasing without supersampling.

Usage:
    python3 scripts/generate_icons.py                     # write all icons
    python3 scripts/generate_icons.py --preview out.png   # only a contact sheet
"""

import argparse
import math
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SIZE = 96
# The store shows this one bigger than the 24 dp of the others.
STORE_SCALE = 3

MINT = (0xA7, 0xF3, 0xD0)
EMERALD = (0x10, 0xB9, 0x81)
BRIGHT = (0x34, 0xD3, 0x99)
PALE = (0xEC, 0xFF, 0xF8)
OBSIDIAN = (0x11, 0x1A, 0x18)
SURFACE = (0x1E, 0x30, 0x2B)


# --- Signed distance primitives ---------------------------------------------

def circle(cx, cy, r):
    return lambda x, y: math.hypot(x - cx, y - cy) - r


def box(x0, y0, x1, y1, r=0.0):
    """Rounded rectangle given by its corners."""
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hx, hy = (x1 - x0) / 2 - r, (y1 - y0) / 2 - r

    def d(x, y):
        qx, qy = abs(x - cx) - hx, abs(y - cy) - hy
        return math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - r
    return d


def line(points, width):
    """Round-capped, round-joined polyline."""
    segments = list(zip(points, points[1:]))

    def d(x, y):
        best = math.inf
        for (ax, ay), (bx, by) in segments:
            dx, dy = bx - ax, by - ay
            t = ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)
            t = min(1.0, max(0.0, t))
            best = min(best, math.hypot(x - ax - t * dx, y - ay - t * dy))
        return best - width / 2
    return d


def polygon(points, r=0.0):
    """Filled polygon, grown by r with rounded corners."""
    edges = list(zip(points, points[1:] + points[:1]))
    outline = line(points + points[:1], 0)

    def d(x, y):
        inside = False
        for (ax, ay), (bx, by) in edges:
            if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
                inside = not inside
        dist = outline(x, y)
        return (-dist if inside else dist) - r
    return d


def union(*shapes):
    return lambda x, y: min(s(x, y) for s in shapes)


def cut(shape, *holes):
    return lambda x, y: max(shape(x, y), *(-h(x, y) for h in holes))


def grow(shape, amount):
    return lambda x, y: shape(x, y) - amount


def stroke(shape, width):
    """Outline drawn inside the shape's edge."""
    return lambda x, y: abs(shape(x, y) + width / 2) - width / 2


def bezier(p0, p1, p2, p3, steps=16):
    out = []
    for i in range(steps + 1):
        t = i / steps
        a, b, c, e = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + e * p3[0],
                    a * p0[1] + b * p1[1] + c * p2[1] + e * p3[1]))
    return out


# --- Rasterizer and PNG encoder ---------------------------------------------

def render(layers, scale=1):
    """Composite (sdf, color) layers; color is RGB or a (top, bottom) gradient."""
    out = bytearray()
    for py in range(round(SIZE * scale)):
        for px in range(round(SIZE * scale)):
            x, y = (px + 0.5) / scale, (py + 0.5) / scale
            r = g = b = alpha = 0.0  # premultiplied
            for sdf, color in layers:
                cov = min(1.0, max(0.0, 0.5 - sdf(x, y) * scale))
                if cov == 0.0:
                    continue
                if isinstance(color[0], tuple):
                    t = y / SIZE
                    color = [p + (q - p) * t for p, q in zip(*color)]
                keep = 1.0 - cov
                r = color[0] * cov + r * keep
                g = color[1] * cov + g * keep
                b = color[2] * cov + b * keep
                alpha = cov + alpha * keep
            a8 = round(alpha * 255)
            if a8 == 0:
                out += b"\0\0\0\0"
            else:
                out += bytes(min(255, round(c / alpha)) for c in (r, g, b))
                out.append(a8)
    return bytes(out)


def encode_png(width, height, rgba):
    def chunk(tag, data):
        crc = zlib.crc32(tag + data)
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    stride = width * 4
    raw = b"".join(b"\0" + rgba[i * stride:(i + 1) * stride] for i in range(height))
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))


# --- Glyphs -----------------------------------------------------------------

GLOW = (MINT, EMERALD)


def dots(points, r=7.5):
    return union(*(circle(x, y, r) for x, y in points))


def shield():
    right = bezier((80, 44), (80, 64), (68, 78), (48, 87))
    left = [(96 - x, y) for x, y in reversed(right[:-1])]
    return polygon([(48, 11), (80, 23)] + right + left + [(16, 23)], 1)


def gear():
    teeth = []
    for i in range(4):
        a = math.pi * i / 4
        dx, dy = math.cos(a), math.sin(a)
        nx, ny = -dy, dx
        # One tapered bar through the center makes two opposite teeth.
        teeth.append(polygon([
            (48 + 37 * dx + 5 * nx, 48 + 37 * dy + 5 * ny),
            (48 + 8 * nx, 48 + 8 * ny),
            (48 - 37 * dx + 5 * nx, 48 - 37 * dy + 5 * ny),
            (48 - 37 * dx - 5 * nx, 48 - 37 * dy - 5 * ny),
            (48 - 8 * nx, 48 - 8 * ny),
            (48 + 37 * dx - 5 * nx, 48 + 37 * dy - 5 * ny),
        ], 2))
    return cut(union(circle(48, 48, 29), *teeth), circle(48, 48, 13))


def theme_icons():
    back_page = box(14, 10, 62, 66, 8)
    front_page = box(34, 30, 82, 86, 8)
    document = polygon([(22, 14), (56, 14), (74, 32), (74, 82), (22, 82)], 4)
    return {
        "terminal_send": [
            (polygon([(12, 81), (87, 48), (12, 15), (12, 40), (62, 48), (12, 56)], 3), GLOW),
        ],
        "terminal_stop": [
            (stroke(circle(48, 48, 40), 7), MINT),
            (box(33, 33, 63, 63, 5), BRIGHT),
        ],
        "terminal_audit": [
            (stroke(shield(), 7), MINT),
            (line([(33, 48), (44, 59), (64, 37)], 8), BRIGHT),
        ],
        "terminal_copy": [
            (cut(stroke(back_page, 7), grow(front_page, 5)), BRIGHT),
            (stroke(front_page, 7), MINT),
        ],
        "terminal_more": [(dots([(20, 48), (48, 48), (76, 48)]), MINT)],
        "nav_about": [
            (stroke(circle(48, 48, 40), 7), MINT),
            (union(circle(48, 30, 5), line([(48, 45), (48, 67)], 8)), BRIGHT),
        ],
        "nav_exit": [
            (line([(50, 16), (18, 16), (18, 80), (50, 80)], 8), MINT),
            (union(line([(38, 48), (82, 48)], 8),
                   line([(66, 31), (83, 48), (66, 65)], 8)), BRIGHT),
        ],
        "nav_terminal": [
            (stroke(box(8, 14, 88, 82, 11), 7), MINT),
            (union(line([(27, 35), (41, 48), (27, 61)], 7.5),
                   line([(50, 62), (69, 62)], 7.5)), BRIGHT),
        ],
        "nav_editor": [
            (stroke(document, 7), MINT),
            (union(line([(35, 42), (52, 42)], 6.5),
                   line([(35, 55), (61, 55)], 6.5),
                   line([(35, 68), (61, 68)], 6.5)), BRIGHT),
        ],
        "nav_apps": [
            (union(*(box(cx - 9, cy - 9, cx + 9, cy + 9, 4)
                     for cx in (21, 48, 75) for cy in (21, 48, 75))), GLOW),
        ],
        "nav_settings": [(gear(), GLOW)],
        "toolbar_back": [(line([(60, 18), (30, 48), (60, 78)], 9), MINT)],
        "toolbar_menu": [
            (union(*(line([(16, y), (80, y)], 8) for y in (25, 48, 71))), MINT),
        ],
        "toolbar_more": [(dots([(48, 20), (48, 48), (48, 76)]), MINT)],
        "bottom_home": [
            (cut(union(polygon([(48, 15), (86, 47), (10, 47)], 3),
                       box(20, 40, 76, 84, 5)),
                 box(39, 57, 57, 96, 4)), GLOW),
        ],
        "bottom_add": [
            (union(line([(48, 17), (48, 79)], 10), line([(17, 48), (79, 48)], 10)), GLOW),
        ],
        "bottom_swap": [
            (union(line([(16, 32), (78, 32)], 8), line([(63, 16), (79, 32), (63, 48)], 8)), MINT),
            (union(line([(80, 66), (18, 66)], 8), line([(33, 50), (17, 66), (33, 82)], 8)), BRIGHT),
        ],
    }


def tile(border):
    shape = box(3, 3, 93, 93, 21)
    return [(shape, OBSIDIAN), (stroke(shape, 3.5), border)]


def cyber_emerald_icon():
    gem = polygon([(48, 16), (76, 40), (48, 80), (20, 40)], 3.5)
    inner = polygon([(48, 28), (64, 41), (48, 66), (32, 41)], 1.5)
    return tile(EMERALD) + [
        (gem, (BRIGHT, EMERALD)),
        (inner, OBSIDIAN),
        (polygon([(48, 34), (56, 42), (48, 56), (40, 42)], 1.0), PALE),
    ]


def r2_decompiler_icon():
    """A chip between the braces of C: the code that comes out of a program."""
    left = (bezier((30, 20), (21, 20), (21, 26), (21, 32)) + bezier((21, 36), (21, 44), (18, 48), (12, 48))
            + bezier((12, 48), (18, 48), (21, 52), (21, 60)) + bezier((21, 64), (21, 70), (21, 76), (30, 76)))
    # Without the points where two curves meet twice.
    left = [point for point, after in zip(left, left[1:] + [None]) if point != after]
    right = [(96 - x, y) for x, y in left]
    pins = [line([(x, 29), (x, 67)], 3.6) for x in (40, 48, 56)] + [line([(29, y), (67, y)], 3.6) for y in (40, 48, 56)]
    chip = box(34, 34, 62, 62, 5)
    return [
        (box(2, 2, 94, 94, 21), ((0x24, 0x33, 0x52), (0x0E, 0x16, 0x28))),
        (union(line(left, 6.5), line(right, 6.5)), ((0x7D, 0xE3, 0xFF), (0x2E, 0x9B, 0xF0))),
        (union(*pins), (0xF5, 0xB9, 0x4A)),
        (chip, (0xFF, 0xD1, 0x6B)),
        (line([(43, 42), (49, 48), (43, 54)], 4), (0x14, 0x1E, 0x33)),
        (line([(51, 54.5), (55, 54.5)], 4), (0x14, 0x1E, 0x33)),
    ]


def music_icon():
    """A note over the waves of its sound."""
    note = union(circle(35, 66, 10.5), circle(65, 59, 10.5), line([(42.5, 65), (42.5, 31)], 6), line([(72.5, 58), (72.5, 24)], 6),
                 polygon([(41.5, 27), (73.5, 19.5), (73.5, 31), (41.5, 38.5)], 2))
    waves = union(line([(17, 43), (17, 53)], 4.5), line([(26, 37), (26, 47)], 4.5), line([(83, 40), (83, 56)], 4.5))
    return [
        (box(2, 2, 94, 94, 21), ((0x6D, 0x3B, 0xF5), (0x1E, 0x10, 0x4A))),
        (waves, (0xA7, 0x8B, 0xFA)),
        (note, ((0xFF, 0xFF, 0xFF), (0xE4, 0xD9, 0xFF))),
    ]


def localsend_icon():
    """What goes to another device and what comes from it, between two screens."""
    def device(x0, y0, x1, y1):
        return box(x0, y0, x1, y1, 5), box(x0 + 4, y0 + 5, x1 - 4, y1 - 9, 2)
    left, right = device(13, 27, 37, 69), device(59, 27, 83, 69)
    return [
        (box(2, 2, 94, 94, 21), ((0x14, 0xB8, 0xA6), (0x06, 0x3F, 0x46))),
        (union(left[0], right[0]), ((0xFF, 0xFF, 0xFF), (0xD5, 0xF5, 0xF0))),
        (union(left[1], right[1]), (0x0B, 0x5B, 0x60)),
        (union(line([(30, 41), (62, 41)], 5.5), line([(54, 33), (62, 41), (54, 49)], 5.5)), (0xFF, 0xD1, 0x6B)),
        (union(line([(66, 56), (34, 56)], 5.5), line([(42, 48), (34, 56), (42, 64)], 5.5)), (0x7D, 0xF0, 0xDC)),
    ]


def all_icons():
    icons = {f"themes/cyber-emerald/icons/{slot}.png": layers
             for slot, layers in theme_icons().items()}
    return icons


def contact_sheet(images, columns=5, gap=16, bg=(0x0B, 0x11, 0x10)):
    rows = -(-len(images) // columns)
    width = columns * (SIZE + gap) + gap
    height = rows * (SIZE + gap) + gap
    sheet = bytearray(bytes(bg + (255,)) * (width * height))
    for i, rgba in enumerate(images):
        ox = gap + (i % columns) * (SIZE + gap)
        oy = gap + (i // columns) * (SIZE + gap)
        for y in range(SIZE):
            for x in range(SIZE):
                s = (y * SIZE + x) * 4
                d = ((oy + y) * width + ox + x) * 4
                a = rgba[s + 3] / 255
                for c in range(3):
                    sheet[d + c] = round(rgba[s + c] * a + bg[c] * (1 - a))
    return encode_png(width, height, bytes(sheet))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--preview", type=Path, metavar="PNG",
                        help="write only a contact sheet of every icon to this path")
    args = parser.parse_args()

    images = {path: render(layers) for path, layers in all_icons().items()}
    if args.preview:
        args.preview.write_bytes(contact_sheet(list(images.values())))
        print(f"preview: {args.preview}")
        return
    for path, rgba in images.items():
        target = ROOT / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(encode_png(SIZE, SIZE, rgba))
        print(f"{path} ({target.stat().st_size} bytes)")
    size = SIZE * STORE_SCALE
    icon = render(cyber_emerald_icon(), STORE_SCALE)
    (ROOT / "themes/cyber-emerald/icon.png").write_bytes(encode_png(size, size, icon))
    for name, layers in (("r2-decompiler", r2_decompiler_icon()), ("music", music_icon()), ("localsend", localsend_icon())):
        folder = ROOT / "plugins" / name
        folder.mkdir(exist_ok=True)
        (folder / "icon.png").write_bytes(encode_png(256, 256, render(layers, 256 / SIZE)))


if __name__ == "__main__":
    main()
