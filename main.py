#!/usr/bin/env python3
"""A Cat Secretly Running a Christmas Bakery — one 1024x1024 PNG.

The joke in two seconds: it is past midnight, snow is falling outside,
the shop sign says CLOSED — yet inside, an orange cat in a chef's hat
and apron is rolling gingerbread dough behind the counter, oven glowing,
display case full, and two scarf-wearing mice are quietly paying with
coins. The cat's side-eye says: you saw nothing.

Drawn entirely in code, no image assets. Uses PIL when it is available
(supersampled, then downscaled) and falls back to a small pure-stdlib
rasterizer with the same scene primitives, so it runs anywhere.
Writes /output/entry.png.
"""
import math
import os
import struct
import zlib

SIZE = 1024
SS = 2  # supersampling factor

# palette
INK = (58, 36, 28)
WALL = (247, 222, 184)
WALL_D = (238, 205, 158)
FLOOR = (146, 96, 60)
FLOOR_D = (122, 78, 47)
NIGHT = (28, 42, 84)
NIGHT_L = (52, 76, 128)
SNOW = (255, 255, 255)
WOOD = (138, 90, 51)
WOOD_D = (105, 66, 36)
WOOD_L = (178, 124, 78)
CAT = (244, 152, 62)
CAT_D = (214, 110, 38)
CAT_L = (252, 198, 132)
CREAM = (255, 244, 224)
PINK = (244, 140, 140)
RED = (205, 48, 52)
RED_D = (165, 32, 40)
GREEN = (46, 125, 72)
GREEN_D = (32, 96, 54)
GOLD = (245, 190, 60)
DOUGH = (240, 205, 150)
GING = (176, 108, 56)
OVEN = (84, 72, 80)
GLOW = (255, 166, 66)
GLOW_L = (255, 214, 130)
GLASS = (196, 230, 238)
MOUSE = (158, 160, 172)
MOUSE_D = (120, 122, 138)
TEAL = (38, 140, 150)


class Canvas:
    """Scene primitives in 1024-space; PIL backend or stdlib rasterizer."""

    def __init__(self):
        self.w = SIZE * SS
        try:
            from PIL import Image, ImageDraw

            self.img = Image.new("RGB", (self.w, self.w), WALL)
            self.dr = ImageDraw.Draw(self.img)
            self.pil = True
        except Exception:
            self.pil = False
            self.px = bytearray(self.w * self.w * 3)
            self.rect(0, 0, SIZE, SIZE, WALL)

    # -- stdlib helpers -------------------------------------------------
    def _span(self, y, x0, x1, color):
        if y < 0 or y >= self.w:
            return
        x0, x1 = max(0, x0), min(self.w - 1, x1)
        if x1 < x0:
            return
        base = (y * self.w + x0) * 3
        self.px[base:base + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    # -- primitives ------------------------------------------------------
    def rect(self, x, y, w, h, color):
        if self.pil:
            self.dr.rectangle([x * SS, y * SS, (x + w) * SS, (y + h) * SS], fill=color)
        else:
            for yy in range(int(y * SS), int((y + h) * SS)):
                self._span(yy, int(x * SS), int((x + w) * SS) - 1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        if self.pil:
            self.dr.ellipse([(cx - rx) * SS, (cy - ry) * SS,
                             (cx + rx) * SS, (cy + ry) * SS], fill=color)
        else:
            for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
                t = ((yy + 0.5) / SS - cy) / ry
                if abs(t) >= 1:
                    continue
                half = rx * math.sqrt(1 - t * t)
                self._span(yy, int((cx - half) * SS), int((cx + half) * SS), color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def polygon(self, pts, color):
        if self.pil:
            self.dr.polygon([(x * SS, y * SS) for x, y in pts], fill=color)
            return
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            y = (yy + 0.5) / SS
            xs = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(yy, int(xs[i] * SS), int(xs[i + 1] * SS), color)

    def line(self, x0, y0, x1, y1, width, color):
        if self.pil:
            self.dr.line([x0 * SS, y0 * SS, x1 * SS, y1 * SS],
                         fill=color, width=max(1, int(width * SS)))
            self.circle(x0, y0, width / 2, color)
            self.circle(x1, y1, width / 2, color)
        else:
            steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * SS))
            for i in range(steps + 1):
                t = i / steps
                self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, width / 2, color)

    def text(self, cx, cy, s, size, color):
        if not self.pil:
            return  # scene still reads without lettering
        from PIL import ImageFont

        font = None
        for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                     "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
            if os.path.exists(path):
                font = ImageFont.truetype(path, int(size * SS))
                break
        if font is None:
            font = ImageFont.load_default()
        self.dr.text((cx * SS, cy * SS), s, fill=color, font=font, anchor="mm")

    def save(self, path):
        if self.pil:
            from PIL import Image

            self.img.resize((SIZE, SIZE), Image.LANCZOS).save(path)
            return
        # box-downsample SSxSS, then encode PNG with zlib
        raw = bytearray()
        w = self.w
        for y in range(SIZE):
            raw.append(0)
            for x in range(SIZE):
                r = g = b = 0
                for dy in range(SS):
                    base = ((y * SS + dy) * w + x * SS) * 3
                    for dx in range(SS):
                        i = base + dx * 3
                        r += self.px[i]; g += self.px[i + 1]; b += self.px[i + 2]
                n = SS * SS
                raw += bytes((r // n, g // n, b // n))

        def chunk(tag, data):
            c = struct.pack(">I", len(data)) + tag + data
            return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
               + chunk(b"IEND", b""))
        with open(path, "wb") as f:
            f.write(png)


def outlined_ellipse(c, cx, cy, rx, ry, fill, ink=INK, ow=5):
    c.ellipse(cx, cy, rx + ow, ry + ow, ink)
    c.ellipse(cx, cy, rx, ry, fill)


def draw():
    c = Canvas()

    # wall stripes + floor
    for i in range(0, SIZE, 128):
        c.rect(i, 0, 64, 820, WALL_D)
    c.rect(0, 820, SIZE, 204, FLOOR)
    for i in range(6):
        c.line(0, 852 + i * 34, SIZE, 852 + i * 34, 4, FLOOR_D)

    # window with snowy night, top-left
    c.rect(56, 84, 252, 300, WOOD_D)
    c.rect(72, 100, 220, 268, NIGHT)
    c.rect(72, 292, 220, 76, NIGHT_L)
    c.circle(238, 150, 30, (250, 240, 200))          # moon
    c.circle(226, 142, 26, NIGHT)
    for (x, y, r) in [(110, 140, 5), (150, 210, 6), (120, 300, 5), (200, 250, 6),
                      (262, 210, 5), (170, 130, 4), (96, 250, 4), (252, 320, 6),
                      (140, 340, 5), (215, 330, 4)]:
        c.circle(x, y, r, SNOW)
    c.ellipse(182, 372, 118, 26, SNOW)               # snowdrift
    c.rect(174, 100, 14, 268, WOOD_D)
    c.rect(72, 224, 220, 14, WOOD_D)
    # CLOSED sign hanging in the window (the secret!)
    c.line(120, 238, 150, 272, 3, INK)
    c.line(244, 238, 214, 272, 3, INK)
    c.rect(116, 272, 132, 52, CREAM)
    c.rect(116, 272, 132, 52, CREAM)
    c.line(116, 272, 248, 272, 5, RED_D)
    c.line(116, 324, 248, 324, 5, RED_D)
    c.text(182, 299, "CLOSED", 34, RED_D)

    # garland with lights across the top
    for i in range(17):
        x = 20 + i * 62
        y = 34 + int(26 * math.sin(i / 16 * math.pi * 2))
        c.circle(x, y, 17, GREEN_D)
        c.circle(x - 4, y - 4, 12, GREEN)
    for i, col in enumerate([RED, GOLD, TEAL, PINK] * 5):
        x = 48 + i * 52
        y = 44 + int(26 * math.sin((i + 0.5) / 16 * math.pi * 2))
        c.circle(x, y, 9, col)
        c.circle(x - 3, y - 3, 3, SNOW)

    # hanging sign board, top-right
    c.line(660, 70, 700, 118, 5, WOOD_D)
    c.line(960, 70, 920, 118, 5, WOOD_D)
    c.rect(640, 118, 344, 92, WOOD)
    c.rect(652, 130, 320, 68, WOOD_L)
    c.text(812, 152, "PURR & CRUMB", 40, INK)
    c.text(812, 188, "est. midnight", 24, WOOD_D)

    # shelf with jars and a tiny tree, right
    c.rect(688, 300, 300, 16, WOOD_D)
    for (x, col) in [(716, RED), (776, GOLD), (836, TEAL), (896, PINK)]:
        c.rect(x, 244, 44, 56, GLASS)
        c.rect(x + 4, 262, 36, 34, col)
        c.rect(x - 2, 236, 48, 12, WOOD_D)
    c.polygon([(962, 196), (922, 300), (1002, 300)], GREEN_D)
    c.polygon([(962, 232), (932, 300), (992, 300)], GREEN)
    c.circle(962, 190, 10, GOLD)
    for (x, y, col) in [(950, 252, RED), (976, 272, GOLD), (944, 286, TEAL)]:
        c.circle(x, y, 7, col)

    # oven with glowing window, far right
    c.rect(836, 470, 168, 350, OVEN)
    c.rect(856, 520, 128, 150, INK)
    c.rect(866, 530, 108, 130, GLOW)
    c.ellipse(920, 640, 44, 26, GLOW_L)
    for i in range(3):  # loaves inside
        outlined_ellipse(c, 892 + i * 30, 612, 15, 11, GING, INK, 3)
    for i in range(3):
        c.circle(876 + i * 44, 496, 12, GOLD)
        c.circle(876 + i * 44, 496, 5, INK)
    c.rect(856, 700, 128, 14, INK)

    # ---- the cat (centre stage) --------------------------------------
    # tail curling out from behind the counter
    for t in range(21):
        a = t / 20
        x = 660 + 150 * a
        y = 700 - 120 * math.sin(a * math.pi * 0.9)
        c.circle(x, y, 26 - 8 * a, CAT)
    c.circle(812, 612, 20, CREAM)                    # tail tip
    # body + apron
    outlined_ellipse(c, 500, 640, 168, 190, CAT)
    c.polygon([(420, 560), (580, 560), (612, 820), (388, 820)], CREAM)
    c.polygon([(420, 560), (580, 560), (590, 640), (410, 640)], (255, 252, 240))
    c.line(420, 560, 388, 820, 5, INK)
    c.line(580, 560, 612, 820, 5, INK)
    c.circle(482, 696, 19, RED)                      # apron heart
    c.circle(518, 696, 19, RED)
    c.polygon([(464, 704), (536, 704), (500, 752)], RED)
    # flour paw prints on apron
    for (x, y) in [(448, 640), (556, 756)]:
        c.ellipse(x, y, 13, 10, (226, 214, 196))
        for dx in (-14, -5, 5, 14):
            c.circle(x + dx, y - 14, 5, (226, 214, 196))
    # head
    c.polygon([(392, 330), (420, 218), (486, 300)], CAT)     # ears
    c.polygon([(608, 330), (580, 218), (514, 300)], CAT)
    c.polygon([(410, 318), (428, 252), (468, 300)], PINK)
    c.polygon([(590, 318), (572, 252), (532, 300)], PINK)
    outlined_ellipse(c, 500, 392, 138, 118, CAT)
    for dx in (-52, 0, 52):                          # forehead stripes
        c.line(500 + dx, 288, 500 + dx, 326, 11, CAT_D)
    outlined_ellipse(c, 500, 448, 74, 52, CREAM, INK, 4)     # muzzle
    c.polygon([(482, 424), (518, 424), (500, 444)], PINK)    # nose
    c.line(500, 444, 500, 458, 5, INK)
    c.line(500, 458, 478, 470, 5, INK)               # smug little mouth
    c.line(500, 458, 522, 470, 5, INK)
    # eyes: heavy-lidded side-eye at the viewer (caught!)
    for ex in (442, 558):
        outlined_ellipse(c, ex, 392, 30, 34, SNOW, INK, 4)
        c.circle(ex - 12, 398, 13, INK)              # pupils slid left
        c.circle(ex - 16, 392, 4, SNOW)
        c.polygon([(ex - 34, 356), (ex + 34, 356), (ex + 34, 378), (ex - 34, 386)], CAT)
        c.line(ex - 34, 384, ex + 34, 376, 6, INK)   # eyelid line
    for sgn in (-1, 1):                              # whiskers
        for dy in (-14, 0, 14):
            c.line(500 + sgn * 66, 440 + dy, 500 + sgn * 168, 432 + dy * 2, 4, INK)
    c.circle(398, 446, 20, PINK)                     # blush
    c.circle(602, 446, 20, PINK)
    # chef hat, slightly crooked
    c.polygon([(408, 300), (592, 286), (584, 226), (416, 240)], SNOW)
    c.line(408, 300, 592, 286, 6, INK)
    for (x, y, r) in [(448, 226, 52), (512, 200, 62), (568, 222, 48)]:
        outlined_ellipse(c, x, y, r, r * 0.82, SNOW, INK, 5)
    c.rect(416, 240, 168, 52, SNOW)
    c.line(416, 292, 584, 292, 6, INK)
    c.circle(500, 266, 13, RED)                      # holly on the hat band
    c.ellipse(478, 258, 16, 8, GREEN)
    c.ellipse(522, 258, 16, 8, GREEN)

    # arms reaching to the rolling pin
    c.line(392, 620, 300, 742, 62, CAT)
    c.line(608, 620, 700, 742, 62, CAT)
    c.circle(300, 742, 34, CREAM)
    c.circle(700, 742, 34, CREAM)

    # ---- counter ------------------------------------------------------
    c.rect(40, 792, 944, 34, WOOD_L)
    c.line(40, 792, 984, 792, 6, INK)
    c.rect(56, 826, 912, 150, WOOD)
    for i in range(5):
        c.rect(84 + i * 182, 844, 150, 112, WOOD_D)
        c.rect(94 + i * 182, 854, 130, 92, WOOD)
    # dough + rolling pin on the counter
    outlined_ellipse(c, 500, 778, 168, 34, DOUGH, INK, 4)
    c.rect(300, 724, 400, 40, WOOD_L)
    c.line(300, 724, 700, 724, 5, INK)
    c.line(300, 764, 700, 764, 5, INK)
    c.rect(252, 736, 52, 18, RED_D)
    c.rect(696, 736, 52, 18, RED_D)
    c.circle(300, 742, 30, CREAM)                    # paws back on top
    c.circle(700, 742, 30, CREAM)
    for px in (282, 300, 318, 682, 700, 718):
        c.line(px, 722, px, 738, 4, INK)
    # gingerbread men waiting their turn (left)
    for gx in (196, 262):
        c.circle(gx, 700, 22, GING)
        c.ellipse(gx, 756, 26, 36, GING)
        c.line(gx - 24, 736, gx + 24, 736, 16, GING)
        c.circle(gx - 8, 696, 4, SNOW)
        c.circle(gx + 8, 696, 4, SNOW)
        c.circle(gx, 748, 6, RED)
        c.circle(gx, 768, 6, TEAL)
    # display dome with cakes (right of dough)
    c.ellipse(852, 792, 92, 78, GLASS)
    c.rect(756, 786, 192, 12, GOLD)
    c.circle(852, 706, 11, GOLD)
    for (x, col) in [(812, PINK), (852, RED), (892, TEAL)]:
        c.rect(x - 17, 748, 34, 38, col)
        c.ellipse(x, 748, 19, 9, SNOW)
        c.circle(x, 736, 7, RED)
    c.rect(748, 800, 208, 176, WOOD)                 # dome sits on the counter
    c.rect(748, 800, 208, 26, WOOD_L)
    # flour sack + spilled flour (far left)
    c.polygon([(66, 792), (78, 700), (150, 700), (162, 792)], (232, 220, 196))
    c.line(78, 700, 150, 700, 6, INK)
    c.text(114, 748, "FLOUR", 24, WOOD_D)
    c.ellipse(196, 806, 44, 10, SNOW)

    # ---- two mouse customers on the floor -----------------------------
    for (mx, scarf) in [(238, RED), (356, TEAL)]:
        c.line(mx - 40, 952, mx - 96, 920, 8, PINK)  # tail
        outlined_ellipse(c, mx, 938, 46, 40, MOUSE, INK, 4)
        c.circle(mx - 26, 892, 20, MOUSE)
        c.circle(mx - 26, 892, 11, PINK)
        c.circle(mx + 22, 892, 20, MOUSE)
        c.circle(mx + 22, 892, 11, PINK)
        outlined_ellipse(c, mx, 916, 38, 32, MOUSE, INK, 4)
        c.circle(mx + 36, 926, 7, PINK)              # nose
        c.circle(mx + 14, 908, 6, INK)               # eye
        c.rect(mx - 34, 940, 68, 18, scarf)          # scarf
        c.rect(mx - 34, 940, 20, 44, scarf)
        c.circle(mx + 52, 962, 15, GOLD)             # coin payment
        c.circle(mx + 52, 962, 15, GOLD)
        c.text(mx + 52, 963, "$", 20, WOOD_D)
    # tiny "tips" jar by the mice
    c.rect(452, 916, 62, 72, GLASS)
    c.rect(446, 904, 74, 14, WOOD_D)
    c.circle(472, 962, 13, GOLD)
    c.circle(496, 968, 11, GOLD)
    c.text(483, 940, "TIPS", 20, INK)

    return c


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        os.makedirs(out_dir, exist_ok=True)
    except OSError:
        out_dir = "."
    draw().save(os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
