#!/usr/bin/env python3
"""One Image: The Cat Is Innocent.

A prim orange cat sits with closed eyes and a slightly crooked halo,
front paws together like a statue -- while its impossibly long tail,
sneaking up behind it, is still in the act of pushing a flower vase
off the shelf. One clue, readable at thumbnail size.

Pure standard library: shapes are rasterised on a 2x supersampled
canvas, box-downsampled, and written as a PNG with zlib. Deterministic.
Writes /output/entry.png (1024x1024); an optional argv[1] overrides
the path for local previews.
"""
import math
import os
import struct
import sys
import zlib

SIZE = 1024
SS = 2
W = SIZE * SS

INK = (38, 50, 56)
WALL = (247, 232, 201)
WALL_DOT = (238, 216, 172)
FLOOR = (31, 122, 120)
FLOOR_DARK = (24, 100, 99)
RUG = (232, 106, 90)
RUG_RING = (247, 232, 201)
SHELF = (146, 90, 52)
SHELF_DARK = (112, 66, 36)
CAT = (245, 150, 55)
CAT_DARK = (214, 110, 32)
CAT_CREAM = (255, 243, 224)
PINK = (244, 130, 145)
GOLD = (250, 199, 60)
VASE = (64, 145, 190)
VASE_DARK = (43, 108, 150)
LEAF = (72, 160, 90)
FLOWER_A = (235, 80, 105)
FLOWER_B = (250, 199, 60)
FLOWER_C = (170, 110, 210)
WATER = (110, 195, 235)
WHITE = (255, 255, 255)


class Canvas:
    def __init__(self):
        self.px = bytearray(W * W * 3)

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= W:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        row = y * W * 3
        self.px[row + x0 * 3: row + (x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x, y, w, h, color):
        x, y, w, h = int(x * SS), int(y * SS), int(w * SS), int(h * SS)
        for yy in range(y, y + h):
            self._span(yy, x, x + w - 1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            half = rx * math.sqrt(1 - t * t)
            self._span(yy, int(cx - half), int(cx + half), color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def polygon(self, pts, color):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    nodes.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(yy, int(nodes[i]), int(nodes[i + 1]), color)

    def thick_line(self, pts, width, color):
        r = width / 2
        for i in range(len(pts) - 1):
            x1, y1 = pts[i]
            x2, y2 = pts[i + 1]
            steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / 3))
            for s in range(steps + 1):
                t = s / steps
                self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, color)

    def outlined_ellipse(self, cx, cy, rx, ry, color, ow=7):
        self.ellipse(cx, cy, rx + ow, ry + ow, INK)
        self.ellipse(cx, cy, rx, ry, color)

    def outlined_polygon(self, pts, color, grow=8):
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        big = []
        for x, y in pts:
            dx, dy = x - cx, y - cy
            d = math.hypot(dx, dy) or 1
            big.append((x + dx / d * grow, y + dy / d * grow))
        self.polygon(big, INK)
        self.polygon(pts, color)


def arc_pts(cx, cy, rx, ry, a0, a1, n=40):
    return [(cx + rx * math.cos(a0 + (a1 - a0) * i / n),
             cy + ry * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


def bezier(p0, p1, p2, p3, n=60):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        pts.append((
            u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
            u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1],
        ))
    return pts


def rotate(pts, cx, cy, deg):
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    return [(cx + (x - cx) * ca - (y - cy) * sa,
             cy + (x - cx) * sa + (y - cy) * ca) for x, y in pts]


def flower(c, x, y, r, petal):
    for k in range(5):
        a = k * 2 * math.pi / 5 - math.pi / 2
        c.circle(x + r * 0.85 * math.cos(a), y + r * 0.85 * math.sin(a), r * 0.72, INK)
    for k in range(5):
        a = k * 2 * math.pi / 5 - math.pi / 2
        c.circle(x + r * 0.85 * math.cos(a), y + r * 0.85 * math.sin(a), r * 0.58, petal)
    c.circle(x, y, r * 0.45, INK)
    c.circle(x, y, r * 0.34, GOLD)


def draw():
    c = Canvas()

    # --- room -------------------------------------------------------------
    c.rect(0, 0, SIZE, SIZE, WALL)
    for gx in range(70, SIZE, 150):
        for gy in range(70, 700, 150):
            c.circle(gx + (40 if (gy // 150) % 2 else 0), gy, 7, WALL_DOT)
    c.rect(0, 742, SIZE, SIZE - 742, FLOOR)
    c.rect(0, 742, SIZE, 14, FLOOR_DARK)
    c.rect(0, 716, SIZE, 26, WHITE)          # baseboard
    c.rect(0, 716, SIZE, 6, INK)
    # rug
    c.ellipse(400, 905, 360, 92, INK)
    c.ellipse(400, 905, 352, 85, RUG)
    c.ellipse(400, 905, 285, 62, RUG_RING)
    c.ellipse(400, 905, 272, 55, RUG)

    # --- shelf + tipping vase (the evidence) ------------------------------
    c.rect(596, 330, 392, 26, INK)
    c.rect(602, 334, 380, 18, SHELF)
    c.polygon([(640, 356), (676, 356), (640, 402)], SHELF_DARK)
    c.polygon([(912, 356), (948, 356), (948, 402)], SHELF_DARK)

    # vase body, tipped 38 degrees toward the shelf edge, base lifting
    vx, vy = 782, 300
    vase_local = [(-44, 30), (-58, -6), (-56, -38), (-28, -72), (-22, -100),
                  (22, -100), (28, -72), (56, -38), (58, -6), (44, 30)]
    vase_pts = rotate([(vx + x, vy + y) for x, y in vase_local], vx, vy + 30, 38)
    # stems + blooms spill out of the tilted mouth
    mouth = rotate([(vx, vy - 100)], vx, vy + 30, 38)[0]
    blooms = [(mouth[0] + 78, mouth[1] - 58, 33, FLOWER_A),
              (mouth[0] + 118, mouth[1] + 8, 29, FLOWER_B),
              (mouth[0] + 34, mouth[1] - 112, 27, FLOWER_C)]
    for bx, by, br, _ in blooms:
        c.thick_line(bezier(mouth, (mouth[0] + 60, mouth[1] - 40),
                            (bx - 30, by + 40), (bx, by), 24), 11, LEAF)
    c.outlined_polygon(vase_pts, VASE, grow=7)
    band = rotate([(vx - 58, vy - 6), (vx + 58, vy - 6),
                   (vx + 54, vy + 16), (vx - 54, vy + 16)], vx, vy + 30, 38)
    c.polygon(band, VASE_DARK)
    for bx, by, br, col in blooms:
        flower(c, bx, by, br, col)
    # one bloom already falling, water drops arcing off the shelf
    flower(c, 936, 478, 26, FLOWER_A)
    for dx, dy, dr in [(902, 392, 11), (934, 430, 9), (888, 456, 8),
                       (942, 548, 10), (914, 602, 8)]:
        c.ellipse(dx, dy, dr * 0.72, dr, WATER)
    # motion ticks by the vase
    for pts in [[(706, 196), (676, 172)], [(726, 238), (690, 226)],
                [(714, 282), (678, 282)]]:
        c.thick_line(pts, 10, INK)

    # --- the tail: still on the vase --------------------------------------
    tail = (bezier((548, 812), (742, 800), (872, 668), (862, 512), 50)
            + bezier((862, 512), (856, 404), (800, 344), (742, 306), 50)[1:])
    c.thick_line(tail, 58, INK)
    c.thick_line(tail, 42, CAT)
    # tail stripes
    for i in range(14, len(tail) - 6, 15):
        x, y = tail[i]
        c.circle(x, y, 21, CAT_DARK)
    c.thick_line(tail, 0.1, CAT)  # no-op keeps ordering obvious
    # redraw a clean orange core over stripe centres, tip stays striped
    core = tail[: int(len(tail) * 0.86)]
    c.thick_line(core, 30, CAT)
    for i in range(14, int(len(tail) * 0.86), 15):
        x, y = tail[i]
        c.ellipse(x, y, 20, 13, CAT_DARK)

    # --- the cat: prim, serene, blameless ---------------------------------
    # haunches + body
    c.outlined_ellipse(382, 726, 228, 196, CAT)
    c.outlined_ellipse(382, 612, 168, 196, CAT)
    c.ellipse(382, 648, 104, 148, CAT_CREAM)          # chest bib
    # side stripes
    for sx, sy in [(196, 660), (188, 716), (568, 660), (576, 716)]:
        c.thick_line([(sx, sy), (sx + (44 if sx < 382 else -44), sy + 12)], 17, CAT_DARK)
    # hind paws peeking out
    c.outlined_ellipse(196, 884, 74, 36, CAT)
    c.outlined_ellipse(568, 884, 74, 36, CAT)
    for px in (172, 204, 544, 576):
        c.thick_line([(px, 862), (px, 892)], 8, INK)
    # front legs straight down, paws together
    for lx in (330, 434):
        c.outlined_ellipse(lx, 772, 34, 122, CAT)
    c.outlined_ellipse(330, 890, 52, 34, CAT_CREAM)
    c.outlined_ellipse(434, 890, 52, 34, CAT_CREAM)
    for px in (312, 348, 416, 452):
        c.thick_line([(px, 868), (px, 896)], 8, INK)

    # ears
    c.outlined_polygon([(258, 330), (238, 176), (372, 248)], CAT, grow=8)
    c.outlined_polygon([(506, 330), (526, 176), (392, 248)], CAT, grow=8)
    c.polygon([(272, 302), (262, 212), (340, 256)], PINK)
    c.polygon([(492, 302), (502, 212), (424, 256)], PINK)

    # head
    c.outlined_ellipse(382, 398, 178, 162, CAT)
    # forehead stripes
    for sx in (330, 382, 434):
        c.thick_line([(sx, 252), (sx, 300)], 16, CAT_DARK)
    # muzzle
    c.ellipse(382, 478, 104, 66, CAT_CREAM)
    # closed, serene eyes (downward arcs)
    c.thick_line(arc_pts(306, 396, 42, 30, math.pi * 0.08, math.pi * 0.92), 13, INK)
    c.thick_line(arc_pts(458, 396, 42, 30, math.pi * 0.08, math.pi * 0.92), 13, INK)
    # raised innocent brows
    c.thick_line(arc_pts(306, 356, 40, 26, math.pi * 1.12, math.pi * 1.88), 9, CAT_DARK)
    c.thick_line(arc_pts(458, 356, 40, 26, math.pi * 1.12, math.pi * 1.88), 9, CAT_DARK)
    # nose + tiny smug mouth
    c.polygon([(362, 452), (402, 452), (382, 476)], PINK)
    c.thick_line(arc_pts(362, 478, 21, 16, 0, math.pi * 0.95), 9, INK)
    c.thick_line(arc_pts(402, 478, 21, 16, math.pi * 0.05, math.pi), 9, INK)
    # blush + whiskers
    c.ellipse(262, 472, 30, 17, PINK)
    c.ellipse(502, 472, 30, 17, PINK)
    for wy, tilt in [(448, -16), (478, 0), (508, 16)]:
        c.thick_line([(268, wy), (150, wy + tilt)], 7, INK)
        c.thick_line([(496, wy), (614, wy + tilt)], 7, INK)

    # crooked halo: innocence, slightly askew
    halo = rotate(arc_pts(382, 158, 104, 30, 0, 2 * math.pi, 72), 382, 158, -9)
    c.thick_line(halo + [halo[0]], 21, INK)
    c.thick_line(halo + [halo[0]], 13, GOLD)

    return c


def downsample(c):
    out = bytearray(SIZE * SIZE * 3)
    src = c.px
    for y in range(SIZE):
        r0 = (2 * y) * W * 3
        r1 = r0 + W * 3
        o = y * SIZE * 3
        for x in range(SIZE):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            j = o + 3 * x
            out[j] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) >> 2
            out[j + 1] = (src[i0 + 1] + src[i0 + 4] + src[i1 + 1] + src[i1 + 4]) >> 2
            out[j + 2] = (src[i0 + 2] + src[i0 + 5] + src[i1 + 2] + src[i1 + 5]) >> 2
    return out


def write_png(path, pixels):
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    write_png(out, downsample(draw()))


if __name__ == "__main__":
    main()
