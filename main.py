#!/usr/bin/env python3
"""Deny Everything: a golden retriever, one exploded sofa cushion, no regrets.

Pure-stdlib procedural editorial cartoon.  A tiny scanline rasterizer
(ellipses, polygons, capsules, soft radial stamps) paints the scene into
an RGB buffer; a final pass adds painterly grain, warm light and a soft
vignette; a hand-rolled zlib/struct PNG encoder writes entry.png into
$MAKEFUN_OUTPUT_DIR (default /output).  No PIL, no numpy, no embedded
assets -- the grading sandbox only needs Python itself.  Deterministic:
every random choice comes from one fixed-seed generator.

The gag, in one frame: the dog sits dead centre, upright and proud, in
the crater of the cushion it has just destroyed.  White stuffing drifts
everywhere -- on the sofa, on the floor, in the air, on its nose -- the
torn seam gapes under one possessive paw, and the dog looks straight at
the viewer with the unshakeable calm of a creature certain that nothing
whatsoever has happened.
"""
import math
import os
import random
import struct
import zlib

W = H = 1024
RNG = random.Random(20261215)

# ---------------------------------------------------------------- palette
INK = (58, 36, 28)            # warm near-black for outlines
WALL_TOP = (250, 226, 190)
WALL_BOT = (238, 196, 152)
FLOOR_A = (168, 112, 70)
FLOOR_B = (140, 90, 54)
RUG = (176, 72, 62)
RUG_D = (142, 52, 48)
SOFA = (38, 110, 116)         # deep teal: golden dog + white fluff pop on it
SOFA_L = (62, 140, 146)
SOFA_D = (24, 78, 86)
SOFA_DD = (16, 56, 64)
GOLD = (232, 168, 84)
GOLD_L = (248, 202, 122)
GOLD_D = (198, 128, 54)
GOLD_DD = (164, 98, 40)
CREAM = (252, 236, 202)
FLUFF = (255, 253, 248)
FLUFF_SH = (214, 222, 232)
FLUFF_LINE = (148, 162, 178)
RED = (196, 52, 48)


def clamp(v, lo=0, hi=255):
    return lo if v < lo else hi if v > hi else int(v)


def mix(c1, c2, t):
    return (clamp(c1[0] + (c2[0] - c1[0]) * t),
            clamp(c1[1] + (c2[1] - c1[1]) * t),
            clamp(c1[2] + (c2[2] - c1[2]) * t))


def shade(c, f):
    return (clamp(c[0] * f), clamp(c[1] * f), clamp(c[2] * f))


def hash2(x, y):
    n = (x * 374761393 + y * 668265263) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFF) / 255.0


def vnoise(x, y, cell):
    gx, gy = x / cell, y / cell
    ix, iy = int(gx), int(gy)
    fx, fy = gx - ix, gy - iy
    sx = fx * fx * (3 - 2 * fx)
    sy = fy * fy * (3 - 2 * fy)
    a = hash2(ix, iy) + (hash2(ix + 1, iy) - hash2(ix, iy)) * sx
    b = hash2(ix, iy + 1) + (hash2(ix + 1, iy + 1) - hash2(ix, iy + 1)) * sx
    return a + (b - a) * sy


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.buf = bytearray(w * h * 3)

    def span(self, y, x0, x1, col, alpha=255):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        row = y * self.w * 3
        if alpha >= 255:
            self.buf[row + x0 * 3:row + (x1 + 1) * 3] = \
                bytes(col) * (x1 - x0 + 1)
        else:
            a = alpha / 255.0
            ia = 1.0 - a
            r, g, b = col
            buf = self.buf
            for x in range(x0, x1 + 1):
                i = row + x * 3
                buf[i] = int(r * a + buf[i] * ia)
                buf[i + 1] = int(g * a + buf[i + 1] * ia)
                buf[i + 2] = int(b * a + buf[i + 2] * ia)

    def px(self, x, y, col, alpha):
        if 0 <= x < self.w and 0 <= y < self.h and alpha > 0:
            i = (y * self.w + x) * 3
            a = alpha / 255.0
            ia = 1.0 - a
            buf = self.buf
            buf[i] = int(col[0] * a + buf[i] * ia)
            buf[i + 1] = int(col[1] * a + buf[i + 1] * ia)
            buf[i + 2] = int(col[2] * a + buf[i + 2] * ia)

    def rect(self, x0, y0, x1, y1, col, alpha=255):
        for y in range(int(y0), int(y1) + 1):
            self.span(y, x0, x1, col, alpha)

    def vgrad(self, x0, y0, x1, y1, top, bottom):
        n = max(1, int(y1) - int(y0))
        for i, y in enumerate(range(int(y0), int(y1) + 1)):
            self.span(y, x0, x1, mix(top, bottom, i / n))

    def ellipse(self, cx, cy, rx, ry, col, alpha=255, top=None, bottom=None,
                light=0.0):
        y0, y1 = int(cy - ry), int(cy + ry)
        for y in range(y0, y1 + 1):
            t = (y - cy) / ry
            if abs(t) > 1.0:
                continue
            half = rx * math.sqrt(1.0 - t * t)
            if top is None and light == 0.0:
                self.span(y, cx - half, cx + half, col, alpha)
            else:
                base = mix(top, bottom, (t + 1.0) / 2.0) if top else col
                xa, xb = int(cx - half), int(cx + half)
                for x in range(max(0, xa), min(self.w - 1, xb) + 1):
                    nx = (x - cx) / rx
                    f = 1.0 - light * (nx * 0.65 + t * 0.5)
                    self.px(x, y, shade(base, f), alpha)

    def oellipse(self, cx, cy, rx, ry, col, ow=6, alpha=255, top=None,
                 bottom=None, light=0.0):
        """Ellipse with a confident ink outline (dark shape behind)."""
        self.ellipse(cx, cy, rx + ow, ry + ow, INK, alpha)
        self.ellipse(cx, cy, rx, ry, col, alpha, top=top, bottom=bottom,
                      light=light)

    def rrect(self, x0, y0, x1, y1, r, col, alpha=255, top=None, bottom=None):
        for y in range(int(y0), int(y1) + 1):
            if y < y0 + r:
                dy = (y0 + r - y) / r
                inset = r - r * math.sqrt(max(0.0, 1.0 - dy * dy))
            elif y > y1 - r:
                dy = (y - (y1 - r)) / r
                inset = r - r * math.sqrt(max(0.0, 1.0 - dy * dy))
            else:
                inset = 0
            c = mix(top, bottom, (y - y0) / max(1.0, y1 - y0)) if top else col
            self.span(y, x0 + inset, x1 - inset, c, alpha)

    def orrect(self, x0, y0, x1, y1, r, col, ow=6, top=None, bottom=None):
        self.rrect(x0 - ow, y0 - ow, x1 + ow, y1 + ow, r + ow, INK)
        self.rrect(x0, y0, x1, y1, r, col, top=top, bottom=bottom)

    def poly(self, pts, col, alpha=255):
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys)), int(max(ys))
        n = len(pts)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                ax, ay = pts[i]
                bx, by = pts[(i + 1) % n]
                if (ay <= y < by) or (by <= y < ay):
                    xs.append(ax + (bx - ax) * (y - ay) / (by - ay))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, xs[i], xs[i + 1], col, alpha)

    def opoly(self, pts, col, ow=6, alpha=255):
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        big = []
        for x, y in pts:
            dx, dy = x - cx, y - cy
            d = max(1.0, math.hypot(dx, dy))
            big.append((x + dx / d * ow, y + dy / d * ow))
        self.poly(big, INK, alpha)
        self.poly(pts, col, alpha)

    def line(self, x0, y0, x1, y1, width, col, alpha=255):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(dist / max(1.0, width * 0.34)))
        r = width / 2.0
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, r,
                         col, alpha)

    def oline(self, x0, y0, x1, y1, width, col, ow=10, alpha=255):
        self.line(x0, y0, x1, y1, width + ow, INK, alpha)
        self.line(x0, y0, x1, y1, width, col, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, col, alpha=255):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) /
                           max(1.0, width * 0.32)))
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            self.ellipse(cx + rx * math.cos(a), cy + ry * math.sin(a),
                         width / 2.0, width / 2.0, col, alpha)

    def soft(self, cx, cy, rx, ry, col, alpha):
        y0, y1 = int(cy - ry), int(cy + ry)
        for y in range(max(0, y0), min(self.h - 1, y1) + 1):
            t = (y - cy) / ry
            half = rx * math.sqrt(max(0.0, 1.0 - t * t))
            for x in range(max(0, int(cx - half)),
                           min(self.w - 1, int(cx + half)) + 1):
                nx = (x - cx) / rx
                d = nx * nx + t * t
                if d < 1.0:
                    self.px(x, y, col, int(alpha * (1.0 - d) ** 1.4))


# ------------------------------------------------------------------ helpers
def puff(cv, cx, cy, r, seed, alpha=255, outline=True):
    """One clump of cushion stuffing: overlapping shaded white blobs."""
    rng = random.Random(seed)
    blobs = [(0.0, 0.0, 0.72)]
    for _ in range(6):
        a = rng.uniform(0, math.tau)
        d = rng.uniform(0.35, 0.75)
        blobs.append((math.cos(a) * d, math.sin(a) * d * 0.72,
                      rng.uniform(0.38, 0.58)))
    # soft drop shadow first so the clump sits IN the scene
    cv.ellipse(cx + r * 0.08, cy + r * 0.30, r * 0.95, r * 0.55,
               (30, 40, 48), 70)
    # jagged torn edges: little spikes around the clump silhouette
    if r > 26:
        for _ in range(7):
            a = rng.uniform(0, math.tau)
            bx, by = cx + math.cos(a) * r * 0.92, cy + math.sin(a) * r * 0.66
            tx, ty = cx + math.cos(a) * r * 1.22, cy + math.sin(a) * r * 0.88
            px_, py_ = -math.sin(a) * r * 0.13, math.cos(a) * r * 0.13
            cv.poly([(bx - px_, by - py_), (bx + px_, by + py_), (tx, ty)],
                    FLUFF)
    if outline:
        for dx, dy, s in blobs:
            cv.ellipse(cx + dx * r, cy + dy * r, r * s + 3.5, r * s * 0.86 + 3.5,
                       FLUFF_LINE, alpha)
    for dx, dy, s in blobs:
        cv.ellipse(cx + dx * r, cy + dy * r, r * s, r * s * 0.86, FLUFF,
                   alpha, top=(255, 255, 255), bottom=FLUFF_SH, light=0.10)
    # fibrous strands: short wispy strokes radiating through the clump
    # so it reads as torn batting, not soap suds
    for _ in range(6):
        a = rng.uniform(0, math.tau)
        d0 = rng.uniform(0.05, 0.45)
        x0 = cx + math.cos(a) * d0 * r
        y0 = cy + math.sin(a) * d0 * r * 0.72
        l = r * rng.uniform(0.22, 0.45)
        cv.line(x0, y0, x0 + math.cos(a + rng.uniform(-0.5, 0.5)) * l,
                y0 + math.sin(a + rng.uniform(-0.5, 0.5)) * l * 0.7,
                2.4, FLUFF_LINE, 52)
    # inner curls: little grey arcs sell "stuffing", not "snowball"
    for _ in range(3):
        a = rng.uniform(0, math.tau)
        d = rng.uniform(0.1, 0.55)
        cv.arc(cx + math.cos(a) * d * r, cy + math.sin(a) * d * r * 0.7,
               r * rng.uniform(0.16, 0.30), r * rng.uniform(0.10, 0.20),
               rng.uniform(0, 3), rng.uniform(3.4, 6.0), 3.2,
               FLUFF_LINE, 85)


def fur(cv, cx, cy, rx, ry, n, col, alpha=90, ln=16, seed=7, down=1.0):
    """Short directional fur strokes scattered inside an ellipse."""
    rng = random.Random(seed)
    for _ in range(n):
        a = rng.uniform(0, math.tau)
        d = math.sqrt(rng.uniform(0, 1))
        x = cx + math.cos(a) * d * rx
        y = cy + math.sin(a) * d * ry
        ang = math.pi / 2 + rng.uniform(-0.55, 0.55)
        l = ln * rng.uniform(0.6, 1.4)
        cv.line(x, y, x + math.cos(ang) * l * 0.4,
                y + math.sin(ang) * l * down, 3.0, col, alpha)


def fabric(cv, x0, y0, x1, y1, n, seed=11):
    rng = random.Random(seed)
    for _ in range(n):
        x = rng.uniform(x0, x1)
        y = rng.uniform(y0, y1)
        c = SOFA_L if rng.random() < 0.5 else SOFA_D
        cv.line(x, y, x + rng.uniform(6, 14), y + rng.uniform(-2, 2),
                2.4, c, 55)


# -------------------------------------------------------------------- scene
def draw_room(cv):
    cv.vgrad(0, 0, W - 1, 800, WALL_TOP, WALL_BOT)
    # wallpaper: faint vertical stripes + tiny diamonds
    for x in range(24, W, 64):
        cv.rect(x, 0, x + 26, 800, (255, 240, 210), 46)
    for gy in range(46, 780, 92):
        for gx in range(56, W, 128):
            cv.poly([(gx, gy - 9), (gx + 9, gy), (gx, gy + 9), (gx - 9, gy)],
                    (214, 164, 112), 60)
    # warm window light, upper left
    cv.soft(180, 120, 560, 420, (255, 246, 214), 90)
    # crooked picture frame: collateral damage, tilted by the explosion
    cx, cy, ang = 178, 168, -0.14
    ca, sa = math.cos(ang), math.sin(ang)

    def rot(x, y):
        return (cx + x * ca - y * sa, cy + x * sa + y * ca)
    cv.opoly([rot(-108, -82), rot(108, -82), rot(108, 82), rot(-108, 82)],
             (122, 78, 44), 7)
    cv.poly([rot(-90, -64), rot(90, -64), rot(90, 64), rot(-90, 64)],
            (196, 224, 226))
    cv.poly([rot(-90, 64), rot(-30, -6), rot(18, 64)], (96, 150, 110))
    cv.poly([rot(-8, 64), rot(48, -26), rot(90, 64)], (70, 128, 92))
    sx, sy = rot(52, -38)
    cv.ellipse(sx, sy, 20, 20, (250, 204, 92))
    # a second, smaller frame knocked fully askew on the right
    cx, cy, ang = 858, 150, 0.22
    ca, sa = math.cos(ang), math.sin(ang)
    cv.opoly([rot(-66, -52), rot(66, -52), rot(66, 52), rot(-66, 52)],
             (122, 78, 44), 6)
    cv.poly([rot(-50, -37), rot(50, -37), rot(50, 37), rot(-50, 37)],
            (246, 232, 206))
    hx, hy = rot(0, 2)
    cv.ellipse(hx - 16, hy - 8, 17, 15, RED)
    cv.ellipse(hx + 16, hy - 8, 17, 15, RED)
    cv.poly([rot(-30, 0), rot(30, 0), rot(0, 34)], RED)
    # floor: warm planks in perspective-ish bands
    cv.vgrad(0, 796, W - 1, H - 1, FLOOR_A, FLOOR_B)
    for i, y in enumerate(range(812, H, 44)):
        cv.rect(0, y, W - 1, y + 4, (110, 68, 40), 170)
        for x in range((i * 173) % 340, W, 340):
            cv.rect(x, y, x + 4, y + 44, (110, 68, 40), 130)
    rng = random.Random(31)
    for _ in range(260):  # wood grain
        x, y = rng.uniform(0, W), rng.uniform(800, H)
        cv.line(x, y, x + rng.uniform(24, 70), y + rng.uniform(-2, 2),
                2.0, (122, 76, 44), 60)
    cv.rect(0, 778, W - 1, 798, (250, 238, 216))          # skirting board
    cv.rect(0, 778, W - 1, 784, INK, 90)
    # rug under the crime scene
    cv.oellipse(512, 946, 452, 92, RUG, 6, top=(196, 88, 76), bottom=RUG_D)
    cv.ellipse(512, 946, 392, 68, RUG_D, 120)
    cv.ellipse(512, 946, 330, 50, RUG, 130)
    for x in range(150, 900, 62):                          # rug pattern ticks
        cv.poly([(x, 928), (x + 13, 946), (x, 964), (x - 13, 946)],
                (246, 214, 160), 110)


def draw_sofa(cv):
    # ground shadow
    cv.soft(512, 892, 470, 66, (52, 30, 20), 130)
    # backrest
    cv.orrect(118, 318, 906, 700, 64, SOFA, 7, top=SOFA_L, bottom=SOFA_D)
    # back cushions: two intact, centre one sagging behind the dog
    cv.orrect(152, 348, 392, 612, 44, SOFA, 6, top=SOFA_L, bottom=SOFA)
    cv.orrect(632, 348, 872, 612, 44, SOFA, 6, top=SOFA_L, bottom=SOFA)
    cv.orrect(400, 360, 624, 612, 44, SOFA_D, 6, top=SOFA, bottom=SOFA_DD)
    # tufting buttons on the intact cushions
    for bx in (212, 272, 332, 692, 752, 812):
        for by in (428, 512):
            cv.ellipse(bx, by, 9, 9, SOFA_DD)
            cv.ellipse(bx - 2, by - 3, 3.5, 3.5, SOFA_L)
            for a in (0.6, 2.2, 3.8, 5.4):   # crease lines from button
                cv.line(bx, by, bx + math.cos(a) * 34, by + math.sin(a) * 34,
                        3.0, SOFA_D, 90)
    fabric(cv, 140, 340, 884, 690, 700, seed=12)
    # seat base
    cv.orrect(108, 668, 916, 866, 40, SOFA_D, 7, top=SOFA, bottom=SOFA_DD)
    # seat cushions: left + right intact...
    cv.orrect(150, 640, 398, 768, 34, SOFA, 6, top=SOFA_L, bottom=SOFA_D)
    cv.orrect(626, 640, 874, 768, 34, SOFA, 6, top=SOFA_L, bottom=SOFA_D)
    # ...centre cushion: the crater.  Dark torn cavity, jagged rim.
    cv.orrect(398, 640, 626, 772, 34, SOFA_D, 6, top=SOFA, bottom=SOFA_D)
    crater = [(404, 700), (448, 664), (492, 690), (528, 658), (566, 688),
              (606, 666), (622, 712), (596, 748), (612, 772), (548, 762),
              (512, 782), (468, 760), (420, 776), (410, 736)]
    cv.opoly(crater, (18, 34, 38), 6)
    # piping seams on intact cushions
    for x0, x1 in ((166, 382), (642, 858)):
        cv.rrect(x0, 656, x1, 752, 26, SOFA_L, 70)
        cv.arc((x0 + x1) / 2, 704, (x1 - x0) / 2 - 8, 44, math.pi, math.tau,
               4, SOFA_D, 130)
    # arms: big rolled rests framing the dog
    for cx in (128, 896):
        cv.oellipse(cx, 648, 74, 150, SOFA, 7, top=SOFA_L, bottom=SOFA_D)
        cv.oellipse(cx, 528, 78, 62, SOFA, 7, top=SOFA_L, bottom=SOFA)
        cv.arc(cx, 528, 46, 34, 0.2, math.pi - 0.2, 5, SOFA_D, 140)
    fabric(cv, 70, 500, 200, 780, 160, seed=13)
    fabric(cv, 830, 500, 960, 780, 160, seed=14)
    # little wooden feet
    for fx in (168, 856):
        cv.opoly([(fx - 22, 862), (fx + 22, 862), (fx + 14, 902),
                  (fx - 14, 902)], (104, 64, 38), 5)


def draw_torn_flaps(cv):
    """Fabric flaps peeled back from the burst seam + loose stitching."""
    flaps = [
        ([(404, 706), (330, 664), (352, 726), (398, 748)], SOFA_L),
        ([(620, 706), (696, 660), (676, 730), (628, 750)], SOFA_L),
        ([(452, 772), (428, 834), (496, 800), (512, 782)], SOFA),
        ([(572, 772), (600, 836), (532, 802), (512, 782)], SOFA),
    ]
    for pts, col in flaps:
        cv.opoly(pts, col, 6)
        # pale underside lining near the tip
        tip = pts[1]
        cv.ellipse(tip[0], tip[1], 17, 12, (226, 216, 192), 200)
    # burst stitching: dashed pale thread along the torn rim
    rim = [(404, 700), (448, 664), (492, 690), (528, 658), (566, 688),
           (606, 666), (622, 712)]
    for i in range(len(rim) - 1):
        x0, y0 = rim[i]
        x1, y1 = rim[i + 1]
        for t in (0.08, 0.32, 0.56, 0.80):
            x = x0 + (x1 - x0) * t
            y = y0 + (y1 - y0) * t - 12
            cv.line(x - 7, y, x + 7, y - 3, 4.5, (250, 232, 178))
    # loose threads curling out of the seam
    for sx, sy, ph in ((420, 724, 0.0), (606, 724, 2.1), (512, 776, 4.0)):
        pts = [(sx + math.sin(ph + t * 5.2) * 16, sy + t * 58)
               for t in [i / 14 for i in range(15)]]
        for i in range(len(pts) - 1):
            cv.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                    3.4, (250, 232, 178), 220)
    # one escaped cushion button, mid-air with motion ticks
    cv.oellipse(764, 420, 17, 17, SOFA_DD, 4)
    cv.ellipse(758, 414, 5, 5, SOFA_L)
    for a in (-0.5, 0.0, 0.5):
        cv.line(764 + math.cos(a + 2.6) * 34, 420 + math.sin(a + 2.6) * 34,
                764 + math.cos(a + 2.6) * 56, 420 + math.sin(a + 2.6) * 56,
                4.5, INK, 150)


def draw_dog(cv):
    cx = 512
    # ---- tail: a proud golden plume curving out to the right, fluff-tipped
    tail = [(640, 720), (716, 700), (776, 646), (806, 578), (798, 516)]
    for wdt, col in ((86, INK), (72, GOLD_D), (46, GOLD)):
        for i in range(len(tail) - 1):
            cv.line(tail[i][0], tail[i][1], tail[i + 1][0], tail[i + 1][1],
                    wdt, col)
    fur(cv, 760, 620, 60, 110, 90, GOLD_L, 110, 20, seed=21)
    fur(cv, 760, 620, 60, 110, 50, GOLD_DD, 80, 18, seed=22)

    # ---- haunches splayed either side, planted in the wreckage
    for s in (-1, 1):
        cv.oellipse(cx + s * 168, 716, 96, 104, GOLD, 7,
                    top=GOLD_L, bottom=GOLD_D, light=0.12)
        fur(cv, cx + s * 168, 716, 80, 88, 110, GOLD_D, 80, 18,
            seed=23 + s)
        # hind paw flopped outward, toes up
        cv.oellipse(cx + s * 238, 796, 62, 40, GOLD_L, 6,
                    top=CREAM, bottom=GOLD, light=0.08)
        for t in (-24, 24):
            cv.line(cx + s * 238 + t, 806, cx + s * 238 + t, 828,
                    4.5, INK, 160)

    # ---- torso: upright, chest out, utterly unbothered
    cv.oellipse(cx, 622, 158, 176, GOLD, 7, top=GOLD_L, bottom=GOLD_D,
                light=0.14)
    # cream chest bib with a zigzag fur edge
    bib = [(cx, 486)]
    for i in range(9):
        t = i / 8
        bib.append((cx - 66 + 132 * t, 552 + 128 * math.sin(t * math.pi) +
                    (7 if i % 2 else -3)))
    bib.append((cx, 486))
    cv.poly(bib, CREAM, 205)
    fur(cv, cx, 640, 128, 140, 130, GOLD_D, 42, 16, seed=25)
    fur(cv, cx, 600, 90, 110, 60, (255, 240, 210), 55, 14, seed=26)

    # ---- front legs: left planted straight, right possessively on the flap
    cv.oline(cx - 92, 640, cx - 104, 782, 62, GOLD, 12)
    fur(cv, cx - 98, 716, 26, 70, 60, GOLD_D, 80, 16, seed=27)
    cv.oellipse(cx - 106, 798, 52, 34, GOLD_L, 6, top=CREAM, bottom=GOLD)
    for t in (-24, 0, 24):
        cv.line(cx - 106 + t, 782, cx - 106 + t, 804, 4.5, INK, 170)
    # right leg reaches out and PINS a torn flap + fluff pile: "mine. was
    # always like this."
    cv.oline(cx + 96, 636, 692, 744, 62, GOLD, 12)
    fur(cv, 640, 700, 60, 44, 70, GOLD_D, 80, 16, seed=28)
    cv.oellipse(712, 758, 58, 38, GOLD_L, 6, top=CREAM, bottom=GOLD)
    for t in (-26, 0, 26):
        cv.line(712 + t, 740, 712 + t, 764, 4.5, INK, 170)

    # ---- collar + tag
    cv.arc(cx, 500, 118, 66, 0.25, math.pi - 0.25, 30, INK)
    cv.arc(cx, 500, 118, 66, 0.25, math.pi - 0.25, 19, RED)
    cv.oellipse(cx, 572, 21, 21, (246, 196, 84), 4)
    cv.ellipse(cx - 6, 565, 6, 6, (255, 240, 190))

    # ---- ears: long floppy golden curtains framing the denial
    for s in (-1, 1):
        pts = [(cx + s * 118, 300), (cx + s * 196, 352), (cx + s * 208, 470),
               (cx + s * 172, 566), (cx + s * 112, 540), (cx + s * 96, 420)]
        cv.opoly(pts, GOLD_D, 7)
        inner = [(cx + s * 128, 336), (cx + s * 178, 386), (cx + s * 184, 470),
                 (cx + s * 158, 536), (cx + s * 120, 508), (cx + s * 112, 420)]
        cv.poly(inner, GOLD, 220)
        fur(cv, cx + s * 152, 448, 42, 108, 80, GOLD_DD, 48, 19,
            seed=29 + s)
        fur(cv, cx + s * 152, 448, 42, 108, 70, GOLD_L, 80, 20,
            seed=31 + s)

    # ---- head: big, centred, direct eye contact with the viewer
    cv.oellipse(cx, 392, 168, 152, GOLD, 8, top=GOLD_L, bottom=GOLD,
                light=0.13)
    # forehead blaze + cheek ruffs
    cv.ellipse(cx, 300, 74, 58, GOLD_L, 150)
    for s in (-1, 1):
        cv.ellipse(cx + s * 128, 470, 56, 66, GOLD_L, 170)
    fur(cv, cx, 330, 140, 90, 70, GOLD_D, 34, 13, seed=33)
    # muzzle
    cv.oellipse(cx, 478, 92, 66, CREAM, 6, top=(255, 246, 224),
                bottom=(240, 214, 168), light=0.06)
    # nose: big, glossy, a single fluff perched on it (drawn later)
    cv.oellipse(cx, 448, 44, 32, (52, 34, 32), 5, top=(92, 62, 58),
                bottom=(38, 24, 24), light=0.2)
    cv.ellipse(cx - 15, 436, 13, 8, (255, 244, 232), 220)
    cv.line(cx, 478, cx, 500, 6, INK)
    # the smirk: calm, asymmetric, deeply pleased with itself
    cv.arc(cx - 34, 492, 36, 24, 0.15, math.pi * 0.62, 7, INK)
    cv.arc(cx + 40, 486, 42, 28, math.pi * 0.30, math.pi * 0.92, 7, INK)
    cv.line(cx + 76, 498, cx + 90, 486, 6, INK)  # smirk corner kicked up
    # whisker freckles
    for s in (-1, 1):
        for dx, dy in ((52, 470), (68, 484), (48, 490)):
            cv.ellipse(cx + s * dx, dy, 3.4, 3.4, GOLD_DD, 180)
    # eyes: wide, innocent, locked on the viewer; brows raised in protest
    for s in (-1, 1):
        ex = cx + s * 76
        cv.oellipse(ex, 386, 30, 34, (255, 252, 246), 6)
        cv.ellipse(ex + 11, 392, 18, 22, (84, 48, 26))      # iris: side-glance
        cv.ellipse(ex + 12, 394, 12, 15, (30, 18, 14))      # pupil
        cv.ellipse(ex + 4, 380, 7.5, 7.5, (255, 255, 255))
        cv.ellipse(ex + 8, 400, 4, 4, (255, 255, 255), 220)
        # confident upper lid line
        cv.arc(ex, 384, 36, 40, math.pi * 1.08, math.pi * 1.92, 8, INK)
        # uneven brows: left raised in protest, right flat and smug
        brow_y = 324 if s < 0 else 336
        cv.arc(ex, brow_y, 42, 26, math.pi * 1.12, math.pi * 1.88, 10, GOLD_DD)
        cv.arc(ex, brow_y, 42, 26, math.pi * 1.12, math.pi * 1.88, 5, GOLD_D)
    # blush of pure innocence
    for s in (-1, 1):
        cv.soft(cx + s * 122, 452, 42, 26, (244, 150, 120), 70)


def draw_fluff_everywhere(cv):
    # stuffing bursting from the crater, around (never over) the dog --
    # kept to the sides so the torn seam and front legs stay readable
    puff(cv, 366, 712, 56, seed=101)
    puff(cv, 656, 706, 52, seed=102)
    puff(cv, 410, 800, 44, seed=103)
    puff(cv, 618, 802, 42, seed=104)
    # drifts piled on the intact cushions and arms
    puff(cv, 252, 676, 52, seed=106)
    puff(cv, 782, 668, 50, seed=107)
    puff(cv, 150, 500, 42, seed=108)
    puff(cv, 878, 496, 44, seed=109)
    puff(cv, 214, 596, 38, seed=110)
    puff(cv, 822, 600, 40, seed=111)
    # the possessive paw's prize pile (paw redrawn over it below)
    puff(cv, 716, 776, 50, seed=112)
    # floor drifts spilling off the sofa onto the rug
    puff(cv, 196, 884, 62, seed=113)
    puff(cv, 838, 890, 66, seed=114)
    puff(cv, 372, 920, 50, seed=115)
    puff(cv, 664, 926, 52, seed=116)
    puff(cv, 512, 956, 44, seed=117)
    puff(cv, 96, 806, 40, seed=118)
    puff(cv, 932, 812, 42, seed=119)
    # airborne fluff: a radial halo of evidence around the dog
    rng = random.Random(120)
    for i in range(18):
        a = rng.uniform(0, math.tau)
        d = rng.uniform(300, 470)
        x = 512 + math.cos(a) * d
        y = 500 + math.sin(a) * d * 0.82
        if y < 90 or y > 900 or x < 50 or x > 974:
            continue
        if abs(x - 512) < 210 and 220 < y < 580:   # keep the face clear
            continue
        puff(cv, x, y, rng.uniform(17, 34), seed=200 + i)
    # tiny stray wisps everywhere
    for i in range(44):
        x = rng.uniform(40, 984)
        y = rng.uniform(120, 980)
        if abs(x - 512) < 190 and 230 < y < 560:
            continue
        puff(cv, x, y, rng.uniform(8, 17), seed=300 + i, outline=False)
    # incriminating details ON the dog: fluff hat, nose fluff, ear fluff
    puff(cv, 512, 238, 46, seed=401)
    puff(cv, 552, 424, 24, seed=402)
    puff(cv, 336, 470, 30, seed=403)
    puff(cv, 800, 522, 34, seed=404)               # tail tip
    puff(cv, 452, 640, 30, seed=405)               # chest


def paw(cv, cx, cy, rx, ry):
    """A front paw: plain oval, two short toe ticks at the front edge."""
    cv.oellipse(cx, cy, rx, ry, GOLD_L, 6, top=CREAM, bottom=GOLD)
    for t in (-0.36, 0.36):
        cv.line(cx + t * rx, cy + ry * 0.28, cx + t * rx, cy + ry * 0.78,
                4.5, INK, 170)


def redraw_paw(cv):
    """Foreground pass: torn seam on the cushion's front face, then both
    front legs + paws back on top of the fluff so the pose reads --
    left paw planted, right paw pinning its prize pile."""
    # jagged tear across the front of the centre cushion, stuffing
    # bulging out of it, burst stitching along both lips
    # torn slits across both seat cushions beside the dog, stuffing
    # bulging out -- the burst seam in the same focal plane as the dog
    for sx0, sx1, sy in ((176, 348, 724), (676, 848, 724)):
        slit = [(sx0, sy), (sx0 + 44, sy - 20), (sx0 + 88, sy + 4),
                (sx0 + 128, sy - 18), (sx1, sy + 2), (sx1 - 30, sy + 26),
                (sx0 + 84, sy + 16), (sx0 + 34, sy + 28)]
        cv.opoly(slit, (14, 28, 32), 5)
        for i in range(6):
            x = sx0 + 16 + i * 27
            cv.line(x - 7, sy - 26, x + 7, sy - 30, 4.5, (250, 232, 178))
    puff(cv, 258, 722, 34, seed=701)
    puff(cv, 762, 722, 32, seed=702)
    tear = [(340, 824), (420, 798), (492, 828), (560, 796), (632, 826),
            (686, 808), (676, 862), (592, 848), (516, 872), (440, 848),
            (348, 864)]
    cv.opoly(tear, (14, 28, 32), 7)
    # fabric flaps peeled down from the tear, pale lining showing
    for fx, flip in ((430, -1), (596, 1)):
        cv.opoly([(fx - 50, 820), (fx + 50, 820), (fx + 34, 862),
                  (fx + flip * 6, 850), (fx - 30, 866)], SOFA_L, 6)
        cv.poly([(fx - 32, 828), (fx + 32, 828), (fx + 20, 854),
                 (fx - 18, 856)], (226, 216, 192), 200)
    puff(cv, 512, 814, 27, seed=601)
    puff(cv, 424, 812, 20, seed=602)
    puff(cv, 604, 810, 20, seed=605)
    for i in range(13):
        x = 366 + i * 25
        cv.line(x - 8, 804, x + 8, 800, 5, (250, 232, 178))
    # left front leg + paw, planted in the crater; shoulder blob melts
    # the leg into the torso so it is not a detached sausage
    cv.oline(420, 648, 408, 782, 60, GOLD, 12)
    cv.ellipse(420, 644, 44, 42, GOLD)
    fur(cv, 414, 716, 24, 66, 26, GOLD_D, 42, 14, seed=603)
    paw(cv, 406, 800, 54, 34)
    # right front leg reaching out to pin the torn flap / fluff pile
    cv.oline(604, 644, 692, 744, 60, GOLD, 12)
    cv.ellipse(602, 640, 46, 42, GOLD)
    fur(cv, 648, 700, 52, 40, 28, GOLD_D, 42, 14, seed=604)
    paw(cv, 712, 760, 58, 38)
    puff(cv, 668, 792, 24, seed=501)
    puff(cv, 760, 794, 22, seed=502)


def finish(cv):
    """Painterly grain + warm light + vignette; also gives the PNG its
    dense, detailed byte weight instead of flat-vector smoothness."""
    buf = cv.buf
    for y in range(H):
        ny = (y - 470) / 620.0
        row = y * W * 3
        for x in range(W):
            nx = (x - 512) / 620.0
            d = nx * nx + ny * ny
            vig = 1.0 - 0.20 * max(0.0, d - 0.55)
            warm = 1.0 + 0.05 * max(0.0, 1.0 - (x + y) / 1500.0)
            # coarse 2px grain cells + 4-step quantize: painterly tooth
            # without the per-pixel entropy that blows the 1 MiB gate
            grain = (hash2(x // 2, y // 2) - 0.5) * 9.0
            blotch = (vnoise(x, y, 90) - 0.5) * 8.0
            i = row + x * 3
            f = vig * warm
            for k, extra in ((0, 2), (1, 0), (2, -2)):
                v = buf[i + k] * f + grain + blotch + extra
                buf[i + k] = clamp(round(v / 4.0) * 4)


def write_png(cv, path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(1)                              # filter: Sub
        rowb = cv.buf[y * stride:(y + 1) * stride]
        raw += rowb[:3]
        raw += bytes((rowb[i] - rowb[i - 3]) & 0xFF
                     for i in range(3, stride))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    cv = Canvas(W, H)
    draw_room(cv)
    draw_sofa(cv)
    draw_torn_flaps(cv)
    draw_dog(cv)
    draw_fluff_everywhere(cv)
    redraw_paw(cv)
    finish(cv)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    n = write_png(cv, path)
    print("wrote %s (%d bytes, %dx%d)" % (path, n, W, H))


if __name__ == "__main__":
    main()
