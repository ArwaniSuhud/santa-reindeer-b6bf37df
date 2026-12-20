#!/usr/bin/env python3
"""One Image: Santa's Reindeer Caught Napping on the Job.

Pure-stdlib procedural illustration. Renders a 1024x1024 PNG of a
reindeer fast asleep in the snow on Christmas night: harness half
undone, bells spilled, sleigh waiting behind with a slack rope.
No text anywhere in the image. Supersampled 2x for anti-aliasing.
"""
import math
import os
import random
import struct
import sys
import zlib

W = 1024
SS = 2                      # supersample factor
SW, SH = W * SS, W * SS     # internal canvas size


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self):
        self.buf = bytearray(SW * SH * 3)
        self._tables = {}

    # -- low level span fill (internal coords, x in [x0, x1)) -------------
    def span(self, y, x0, x1, color, alpha=None):
        if y < 0 or y >= SH:
            return
        x0 = max(0, x0)
        x1 = min(SW, x1)
        if x1 <= x0:
            return
        base = (y * SW + x0) * 3
        end = base + (x1 - x0) * 3
        if alpha is None:
            self.buf[base:end] = bytes(color) * (x1 - x0)
        else:
            tables = self._blend_tables(color, alpha)
            for ch in range(3):
                seg = bytes(self.buf[base + ch:end:3]).translate(tables[ch])
                self.buf[base + ch:end:3] = seg

    def _blend_tables(self, color, alpha):
        key = (color, alpha)
        t = self._tables.get(key)
        if t is None:
            inv = 255 - alpha
            t = tuple(
                bytes((i * inv + color[ch] * alpha) // 255 for i in range(256))
                for ch in range(3)
            )
            self._tables[key] = t
        return t

    def fill_all_rows(self, y0, y1, color_fn):
        """Fill full-width rows; color_fn(t) with t in 0..1 across the band."""
        for y in range(max(0, y0), min(SH, y1)):
            t = (y - y0) / max(1, (y1 - y0))
            c = color_fn(t)
            base = y * SW * 3
            self.buf[base:base + SW * 3] = bytes(c) * SW

    # -- shapes (public coords are in 1024 space) -------------------------
    def poly(self, pts, color, alpha=None):
        p = [(x * SS, y * SS) for x, y in pts]
        rows = {}
        n = len(p)
        for i in range(n):
            x1, y1 = p[i]
            x2, y2 = p[(i + 1) % n]
            if y1 == y2:
                continue
            if y1 > y2:
                x1, y1, x2, y2 = x2, y2, x1, y1
            ya = max(0, math.ceil(y1 - 0.5))
            yb = min(SH - 1, math.floor(y2 - 0.5))
            dxdy = (x2 - x1) / (y2 - y1)
            for yi in range(ya, yb + 1):
                x = x1 + (yi + 0.5 - y1) * dxdy
                rows.setdefault(yi, []).append(x)
        for yi, xs in rows.items():
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.span(yi, int(round(xs[k])), int(round(xs[k + 1])),
                          color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0, alpha=None, seg=56):
        cr, sr = math.cos(rot), math.sin(rot)
        pts = []
        for i in range(seg):
            a = 2.0 * math.pi * i / seg
            ex, ey = rx * math.cos(a), ry * math.sin(a)
            pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
        self.poly(pts, color, alpha)

    def circle(self, cx, cy, r, color, alpha=None, seg=40):
        self.ellipse(cx, cy, r, r, color, 0.0, alpha, seg)

    def ribbon(self, pts, width, color, alpha=None, caps=True):
        """Thick stroked polyline with round joins/caps."""
        if len(pts) < 2:
            return
        hw = width / 2.0
        left, right = [], []
        n = len(pts)
        for i, (x, y) in enumerate(pts):
            if i == 0:
                dx, dy = pts[1][0] - x, pts[1][1] - y
            elif i == n - 1:
                dx, dy = x - pts[i - 1][0], y - pts[i - 1][1]
            else:
                dx, dy = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
            ln = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / ln, dx / ln
            left.append((x + nx * hw, y + ny * hw))
            right.append((x - nx * hw, y - ny * hw))
        self.poly(left + right[::-1], color, alpha)
        if caps:
            self.circle(pts[0][0], pts[0][1], hw, color, alpha, seg=20)
            self.circle(pts[-1][0], pts[-1][1], hw, color, alpha, seg=20)

    def curve(self, pts, width, color, alpha=None, caps=True, samples=48):
        """Catmull-Rom spline through pts, stroked."""
        if len(pts) == 2:
            self.ribbon(pts, width, color, alpha, caps)
            return
        ext = [pts[0]] + list(pts) + [pts[-1]]
        out = []
        segs = len(pts) - 1
        per = max(4, samples // segs)
        for s in range(segs):
            p0, p1, p2, p3 = ext[s], ext[s + 1], ext[s + 2], ext[s + 3]
            for i in range(per):
                t = i / per
                t2, t3 = t * t, t * t * t
                x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t +
                           (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
                           (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
                y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t +
                           (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
                           (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
                out.append((x, y))
        out.append(pts[-1])
        self.ribbon(out, width, color, alpha, caps)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=None, rot=0.0):
        cr, sr = math.cos(rot), math.sin(rot)
        steps = max(8, int(abs(a1 - a0) * 24))
        pts = []
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            ex, ey = rx * math.cos(a), ry * math.sin(a)
            pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
        self.ribbon(pts, width, color, alpha)


def lerp(c1, c2, t):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


# ---------------------------------------------------------------- palette
SKY_TOP = (10, 22, 58)
SKY_MID = (24, 48, 104)
SKY_LOW = (52, 84, 148)
MOON = (252, 240, 196)
MOON_SHADE = (232, 214, 160)
STAR = (255, 250, 220)
PINE_DARK = (16, 52, 56)
PINE = (22, 74, 70)
PINE_LIGHT = (34, 102, 92)
SNOW = (240, 246, 255)
SNOW_SHADE = (186, 206, 238)
SNOW_DEEP = (150, 176, 224)
FUR = (166, 106, 62)
FUR_DARK = (128, 78, 42)
FUR_LIGHT = (206, 152, 96)
CREAM = (244, 224, 188)
MUZZLE = (226, 188, 140)
ANTLER = (216, 186, 138)
ANTLER_DARK = (176, 144, 96)
NOSE = (226, 40, 44)
NOSE_LIGHT = (255, 120, 110)
RED = (196, 34, 40)
RED_DARK = (146, 22, 32)
RED_LIGHT = (232, 76, 70)
GOLD = (244, 184, 64)
GOLD_LIGHT = (255, 220, 130)
GOLD_DARK = (196, 138, 36)
GREEN = (34, 122, 72)
GREEN_DARK = (22, 90, 52)
WOOD = (110, 70, 40)
INK = (38, 26, 34)
CARROT = (240, 122, 36)
CARROT_TOP = (52, 150, 74)


# ---------------------------------------------------------------- scene
def pine(cv, x, base_y, h, color, snow=True):
    """Layered pine silhouette."""
    w = h * 0.42
    cv.poly([(x - 7, base_y), (x + 7, base_y), (x + 5, base_y - h * 0.16),
             (x - 5, base_y - h * 0.16)], WOOD)
    tiers = 4
    for i in range(tiers):
        t = i / tiers
        ty = base_y - h * (0.10 + 0.78 * t)
        tw = w * (1.0 - 0.62 * t)
        th = h * 0.34
        cv.poly([(x - tw / 2, ty), (x + tw / 2, ty), (x, ty - th)], color)
        if snow:
            cv.poly([(x - tw * 0.30, ty - th * 0.42), (x + tw * 0.30, ty - th * 0.42),
                     (x, ty - th * 0.98)], SNOW, alpha=200)


def bulb_string(cv, p1, p2, sag, rng, n=11, r=7):
    """Drooping string of coloured bulbs between two points."""
    (x1, y1), (x2, y2) = p1, p2
    line = []
    for i in range(33):
        t = i / 32
        line.append((x1 + (x2 - x1) * t,
                     y1 + (y2 - y1) * t + sag * 4 * t * (1 - t)))
    cv.ribbon(line, 3, (30, 40, 60))
    cols = [(255, 92, 84), (255, 196, 64), (96, 220, 140),
            (96, 180, 255), (255, 140, 200)]
    for i in range(n):
        t = (i + 0.5) / n
        bx = x1 + (x2 - x1) * t
        by = y1 + (y2 - y1) * t + sag * 4 * t * (1 - t)
        c = cols[i % len(cols)]
        cv.circle(bx, by + r + 3, r + 7, c, alpha=70, seg=20)
        cv.circle(bx, by + r + 3, r, c, seg=20)
        cv.circle(bx - r * 0.3, by + r * 0.6, r * 0.32, (255, 255, 255),
                  alpha=220, seg=12)


def bell(cv, x, y, r=13):
    cv.circle(x, y, r + 2.5, GOLD_DARK, seg=24)
    cv.circle(x, y, r, GOLD, seg=24)
    cv.ellipse(x - r * 0.35, y - r * 0.4, r * 0.34, r * 0.24, GOLD_LIGHT,
               rot=-0.6, seg=16)
    cv.arc(x, y + r * 0.15, r * 0.72, r * 0.72, 0.25, math.pi - 0.25, 3,
           GOLD_DARK)
    cv.circle(x, y + r * 0.62, r * 0.2, GOLD_DARK, seg=12)


def draw_background(cv, rng):
    # sky gradient
    cv.fill_all_rows(0, int(700 * SS),
                     lambda t: lerp(SKY_TOP, SKY_MID, t * 1.6) if t < 0.62
                     else lerp(SKY_MID, SKY_LOW, (t - 0.62) / 0.38))
    # stars
    for _ in range(170):
        x = rng.uniform(6, 1018)
        y = rng.uniform(6, 560) ** 1.0
        r = rng.choice([1.6, 2.0, 2.6, 3.2])
        a = rng.randint(120, 255)
        cv.circle(x, y, r, STAR, alpha=a, seg=10)
    for _ in range(16):  # sparkle stars
        x, y = rng.uniform(30, 990), rng.uniform(30, 430)
        s = rng.uniform(9, 15)
        cv.poly([(x, y - s), (x + s * 0.22, y - s * 0.22), (x + s, y),
                 (x + s * 0.22, y + s * 0.22), (x, y + s),
                 (x - s * 0.22, y + s * 0.22), (x - s, y),
                 (x - s * 0.22, y - s * 0.22)], STAR, alpha=235)
    # moon + glow, top right
    mx, my = 838, 158
    for i in range(14):
        r = 210 - i * 9
        cv.circle(mx, my, r, (255, 238, 180), alpha=9, seg=48)
    cv.circle(mx, my, 92, MOON, seg=64)
    cv.circle(mx - 34, my - 26, 17, MOON_SHADE, alpha=170, seg=24)
    cv.circle(mx + 30, my + 34, 13, MOON_SHADE, alpha=170, seg=24)
    cv.circle(mx + 44, my - 40, 10, MOON_SHADE, alpha=150, seg=20)
    cv.circle(mx - 8, my + 52, 9, MOON_SHADE, alpha=150, seg=20)
    # distant hill + pines
    hill = [(-20, 700), (120, 648), (320, 622), (540, 640), (760, 618),
            (940, 640), (1044, 668), (1044, 1044), (-20, 1044)]
    cv.poly(hill, (196, 216, 246))
    for x, h in [(52, 300), (128, 392), (212, 268), (952, 330), (1006, 240)]:
        pine(cv, x, 672, h, PINE_DARK)
    for x, h in [(88, 238), (176, 310), (896, 252)]:
        pine(cv, x, 690, h, PINE)
    # main snow field with rolling top edge
    field = [(-20, 1044), (-20, 742), (140, 700), (360, 724), (580, 700),
             (800, 720), (1044, 700), (1044, 1044)]
    cv.poly(field, SNOW)
    cv.ellipse(180, 980, 340, 90, SNOW_SHADE, alpha=110)
    cv.ellipse(880, 1000, 320, 96, SNOW_SHADE, alpha=100)
    cv.ellipse(560, 1050, 460, 110, (214, 228, 250), alpha=120)
    # string lights between the left pines
    bulb_string(cv, (128, 330), (300, 396), 46, rng, n=9, r=6.5)
    bulb_string(cv, (30, 430), (176, 420), 40, rng, n=8, r=6.5)


def gift(cv, x, y, w, h, body, ribbon_c, rot=0.0):
    cr, sr = math.cos(rot), math.sin(rot)

    def pt(dx, dy):
        return (x + dx * cr - dy * sr, y + dx * sr + dy * cr)

    cv.poly([pt(-w / 2, -h / 2), pt(w / 2, -h / 2), pt(w / 2, h / 2),
             pt(-w / 2, h / 2)], body)
    cv.poly([pt(-w * 0.09, -h / 2), pt(w * 0.09, -h / 2), pt(w * 0.09, h / 2),
             pt(-w * 0.09, h / 2)], ribbon_c)
    cv.poly([pt(-w / 2, -h * 0.09), pt(w / 2, -h * 0.09), pt(w / 2, h * 0.09),
             pt(-w / 2, h * 0.09)], ribbon_c)
    bx, by = pt(0, -h / 2)
    cv.ellipse(bx - w * 0.14, by - 6, w * 0.15, 8, ribbon_c, rot=rot - 0.5, seg=20)
    cv.ellipse(bx + w * 0.14, by - 6, w * 0.15, 8, ribbon_c, rot=rot + 0.5, seg=20)


def draw_sleigh(cv, rng):
    """Sleigh waiting at back-right, facing left toward the reindeer."""
    # shadow + runner tracks that stop dead
    cv.ellipse(800, 724, 215, 32, SNOW_DEEP, alpha=130)
    cv.curve([(1010, 760), (930, 748), (862, 744)], 7, SNOW_SHADE, alpha=190)
    cv.curve([(1010, 792), (924, 778), (850, 772)], 7, SNOW_SHADE, alpha=170)
    # runners (gold, curled at the front)
    for dy, col in [(14, GOLD_DARK), (-14, GOLD)]:
        cv.curve([(664, 668 + dy), (640, 700 + dy), (668, 724 + dy),
                  (760, 730 + dy), (920, 728 + dy), (978, 712 + dy)],
                 11, col)
    cv.curve([(664, 654), (630, 632), (634, 596), (668, 584)], 11, GOLD)
    cv.circle(672, 586, 13, GOLD, seg=20)
    # struts
    for x in (716, 806, 896):
        cv.ribbon([(x, 628), (x - 6, 700)], 11, GOLD_DARK)
    # body: swooping red hull
    hull = [(648, 540), (700, 600), (760, 636), (880, 640), (952, 606),
            (968, 512), (946, 470), (900, 496), (820, 516), (720, 522),
            (664, 512)]
    cv.poly(hull, RED_DARK)
    hull2 = [(656, 532), (706, 588), (764, 622), (876, 626), (940, 594),
             (954, 514), (936, 482), (896, 506), (818, 526), (722, 532),
             (672, 522)]
    cv.poly(hull2, RED)
    # gold trim swoosh + side panel
    cv.curve([(672, 556), (780, 600), (900, 592), (944, 540)], 9, GOLD)
    cv.ellipse(812, 566, 66, 30, RED_DARK, rot=-0.05)
    cv.ellipse(812, 564, 58, 24, RED_LIGHT, rot=-0.05)
    star = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = 21 if i % 2 == 0 else 9
        star.append((812 + rr * math.cos(a), 564 + rr * math.sin(a)))
    cv.poly(star, GOLD_LIGHT)
    # curled front prow
    cv.curve([(656, 532), (624, 500), (626, 458), (662, 442), (690, 462)],
             17, RED)
    cv.circle(688, 466, 15, GOLD, seg=22)
    # seat back (right, tall) with cushion
    cv.poly([(896, 512), (948, 470), (962, 420), (928, 398), (886, 442),
             (878, 496)], RED_DARK)
    cv.poly([(900, 500), (938, 464), (948, 428), (924, 414), (894, 450),
             (888, 492)], GREEN)
    # overflowing gift sack
    cv.ellipse(792, 486, 104, 74, GREEN_DARK, rot=-0.08)
    cv.ellipse(786, 476, 96, 66, GREEN, rot=-0.08)
    cv.ellipse(752, 442, 52, 34, (52, 148, 92), rot=-0.4)
    cv.curve([(716, 452), (780, 424), (852, 448)], 10, GOLD_DARK)
    gift(cv, 742, 414, 84, 70, RED, GOLD_LIGHT, rot=-0.16)
    gift(cv, 836, 404, 72, 62, (64, 110, 200), (255, 240, 200), rot=0.14)
    gift(cv, 788, 362, 62, 54, (150, 84, 190), GOLD_LIGHT, rot=-0.06)
    # lantern on a post at the front, glowing
    cv.ribbon([(664, 540), (650, 452)], 9, WOOD)
    lx, ly = 648, 424
    for i in range(9):
        cv.circle(lx, ly, 76 - i * 6, (255, 196, 90), alpha=11, seg=36)
    cv.poly([(lx - 20, ly - 30), (lx + 20, ly - 30), (lx + 14, ly - 44),
             (lx - 14, ly - 44)], GOLD_DARK)
    cv.poly([(lx - 19, ly - 30), (lx + 19, ly - 30), (lx + 15, ly + 30),
             (lx - 15, ly + 30)], (255, 214, 110))
    cv.ellipse(lx, ly + 4, 8, 15, (255, 150, 50), seg=20)
    cv.ellipse(lx, ly + 8, 4.5, 9, (255, 240, 190), seg=16)
    cv.poly([(lx - 21, ly + 30), (lx + 21, ly + 30), (lx + 16, ly + 42),
             (lx - 16, ly + 42)], GOLD_DARK)
    # garland of bulbs along the hull
    bulb_string(cv, (676, 540), (936, 516), 30, rng, n=9, r=6)


def antler(cv, base, lean, scale=1.0):
    """Branching antler made of tapering stroked segments."""
    bx, by = base
    main = [(bx, by),
            (bx + lean * 26 * scale, by - 78 * scale),
            (bx + lean * 44 * scale, by - 158 * scale),
            (bx + lean * 40 * scale, by - 232 * scale)]
    cv.curve(main, 21 * scale, ANTLER_DARK)
    cv.curve(main, 15 * scale, ANTLER)
    tines = [
        ((bx + lean * 14 * scale, by - 44 * scale),
         (bx + lean * 66 * scale, by - 92 * scale), 11),
        ((bx + lean * 34 * scale, by - 116 * scale),
         (bx - lean * 26 * scale, by - 168 * scale), 10),
        ((bx + lean * 43 * scale, by - 176 * scale),
         (bx + lean * 92 * scale, by - 214 * scale), 9),
        ((bx + lean * 41 * scale, by - 210 * scale),
         (bx - lean * 4 * scale, by - 262 * scale), 8),
    ]
    for p1, p2, w in tines:
        mid = ((p1[0] + p2[0]) / 2 + lean * 6, (p1[1] + p2[1]) / 2 - 10)
        cv.curve([p1, mid, p2], (w + 5) * scale, ANTLER_DARK)
        cv.curve([p1, mid, p2], w * scale, ANTLER)


def draw_reindeer(cv, rng):
    # --- snow hollow + faint snow-angel wings
    cv.ellipse(420, 862, 330, 74, SNOW_DEEP, alpha=150)
    cv.ellipse(420, 852, 300, 62, SNOW_SHADE, alpha=160)
    for s in (-1, 1):
        for k in range(3):
            cv.arc(430 + s * 250, 800, 130 - k * 26, 56 - k * 11,
                   math.pi * 1.08, math.pi * 1.92, 13,
                   SNOW_SHADE, alpha=120, rot=s * 0.35)
    # footprints wandering in, then giving up
    for x, y, r in [(756, 806, 0.4), (706, 828, -0.3), (656, 812, 0.5),
                    (612, 838, -0.4), (566, 866, 0.3)]:
        cv.ellipse(x, y, 17, 10, SNOW_DEEP, rot=r, alpha=170)

    # --- far-side legs (darker, behind body)
    cv.curve([(330, 800), (268, 848), (196, 856)], 44, FUR_DARK)
    cv.ellipse(182, 858, 30, 19, INK, rot=0.15)
    cv.curve([(560, 812), (628, 852), (700, 850)], 46, FUR_DARK)
    cv.ellipse(716, 848, 31, 20, INK, rot=-0.1)

    # --- tail flopped on the snow
    cv.ellipse(676, 700, 44, 30, FUR_DARK, rot=0.7)
    cv.ellipse(690, 712, 34, 22, CREAM, rot=0.7)

    # --- big sleeping body
    cv.ellipse(418, 742, 276, 134, FUR_DARK, rot=-0.055)
    cv.ellipse(414, 734, 268, 127, FUR, rot=-0.055)
    cv.ellipse(430, 792, 218, 82, FUR_LIGHT, rot=-0.05, alpha=190)
    cv.ellipse(448, 818, 176, 58, CREAM, rot=-0.04, alpha=235)
    # pale spots along the back
    for x, y, r in [(470, 648, 17), (540, 664, 14), (398, 640, 13),
                    (596, 696, 12), (330, 660, 11)]:
        cv.ellipse(x, y, r, r * 0.66, CREAM, alpha=150, rot=-0.2)
    # soft top shading
    cv.arc(414, 734, 258, 118, math.pi * 1.12, math.pi * 1.78, 26,
           FUR_DARK, alpha=90, rot=-0.055)

    # --- near hind leg stretched out, hoof twitching in a dream
    cv.curve([(540, 800), (612, 852), (690, 872)], 52, FUR)
    cv.curve([(540, 792), (612, 842), (688, 862)], 20, FUR_LIGHT, alpha=160)
    cv.ellipse(708, 872, 34, 22, INK, rot=-0.12)
    cv.ribbon([(700, 856), (712, 888)], 5, (90, 70, 80))
    # one hind leg kicked up over the rump, totally limp
    cv.curve([(606, 700), (668, 624), (724, 612)], 48, FUR)
    cv.curve([(724, 612), (762, 648), (758, 694)], 38, FUR)
    cv.ellipse(756, 706, 30, 21, INK, rot=0.5)
    # motion arcs by the dreaming hoof
    for r in (34, 52):
        cv.arc(742, 664, r, r, -0.5, 0.9, 6, (255, 255, 255), alpha=170)

    # --- front legs folded into a pillow under the chin
    cv.curve([(356, 812), (300, 858), (214, 866)], 50, FUR)
    cv.curve([(330, 846), (272, 884), (196, 888)], 46, FUR_LIGHT)
    cv.ellipse(182, 888, 32, 20, INK, rot=0.1)
    cv.ellipse(200, 866, 30, 19, INK, rot=0.05)

    # --- antlers (behind head)
    antler(cv, (292, 648), 1, 1.02)
    antler(cv, (238, 640), -1, 0.92)

    # --- droopy ear
    cv.ellipse(322, 692, 58, 26, FUR_DARK, rot=0.85)
    cv.ellipse(326, 698, 40, 16, (232, 170, 150), rot=0.85)

    # --- head resting sideways, tilted
    cv.ellipse(222, 722, 112, 96, FUR_DARK, rot=0.30)
    cv.ellipse(218, 716, 106, 90, FUR, rot=0.30)
    cv.ellipse(196, 668, 66, 44, FUR_LIGHT, rot=0.35, alpha=170)
    # muzzle
    cv.ellipse(138, 768, 66, 48, MUZZLE, rot=0.28)
    cv.ellipse(128, 756, 46, 32, CREAM, rot=0.28, alpha=200)
    # open sleepy mouth + tongue lolling out
    cv.ellipse(150, 806, 21, 14, (120, 52, 58), rot=0.3)
    cv.ellipse(158, 822, 15, 20, (244, 138, 150), rot=0.45)
    cv.ribbon([(158, 808), (162, 830)], 4, (214, 100, 118))
    # closed eye: peaceful downward curve + lashes
    cv.arc(232, 706, 30, 24, 0.15 * math.pi, 0.92 * math.pi, 8, INK)
    for dx in (-20, 0, 20):
        cv.ribbon([(232 + dx, 728 - abs(dx) * 0.18),
                   (232 + dx * 1.25, 740 - abs(dx) * 0.18)], 5, INK)
    # relaxed brow
    cv.arc(234, 684, 34, 22, 1.15 * math.pi, 1.8 * math.pi, 7, FUR_DARK)
    # rosy cheek
    cv.ellipse(262, 762, 30, 19, (244, 150, 140), alpha=130, rot=0.3)
    # big glowing red nose
    for i in range(7):
        cv.circle(88, 750, 76 - i * 7, (255, 110, 100), alpha=13, seg=36)
    cv.circle(88, 750, 37, (160, 24, 34), seg=40)
    cv.circle(88, 750, 33, NOSE, seg=40)
    cv.ellipse(76, 736, 13, 9, NOSE_LIGHT, rot=-0.6, seg=20)
    cv.circle(72, 732, 5, (255, 235, 230), seg=12)

    # --- Santa hat flopped over the forehead
    cv.curve([(196, 640), (150, 586), (104, 588), (84, 634)], 56, RED_DARK)
    cv.curve([(196, 634), (152, 582), (108, 584), (88, 628)], 46, RED)
    cv.circle(84, 646, 27, (255, 252, 246), seg=28)
    cv.circle(84, 646, 27, SNOW_SHADE, alpha=70, seg=28)
    cv.ellipse(212, 648, 74, 21, (255, 252, 246), rot=0.38)
    cv.ellipse(212, 657, 74, 15, SNOW_SHADE, rot=0.38, alpha=110)

    # --- harness: chest strap still on, bells shining
    cv.curve([(330, 632), (306, 724), (322, 824)], 40, RED_DARK)
    cv.curve([(330, 632), (306, 724), (322, 824)], 30, RED)
    cv.curve([(322, 640), (300, 724), (314, 816)], 7, GOLD_LIGHT, alpha=200)
    for x, y in [(326, 668), (312, 724), (318, 780)]:
        bell(cv, x, y, 15)
    # belly strap: on over the back, then loose end spilling to the snow
    cv.curve([(478, 626), (520, 700), (528, 780)], 36, RED_DARK)
    cv.curve([(478, 626), (520, 700), (528, 780)], 27, RED)
    bell(cv, 506, 664, 14)
    bell(cv, 526, 726, 14)
    # the undone half: strap snaking across the snow, bells spilled
    cv.curve([(528, 780), (566, 852), (640, 884), (724, 872), (786, 896)],
             26, RED_DARK)
    cv.curve([(528, 776), (566, 846), (640, 878), (724, 866), (786, 890)],
             19, RED)
    for x, y in [(600, 884), (678, 892), (752, 884)]:
        bell(cv, x, y, 14)
    # empty gold buckle at the strap's end
    cv.poly([(786, 872), (826, 880), (822, 912), (782, 904)], GOLD_DARK)
    cv.poly([(792, 880), (818, 885), (815, 904), (789, 898)], SNOW)
    cv.ribbon([(804, 882), (802, 902)], 6, GOLD_DARK)

    # --- snore bubbles drifting from the muzzle (no letters!)
    for x, y, r, a in [(96, 668, 15, 190), (66, 612, 23, 165),
                       (44, 542, 33, 140)]:
        cv.circle(x, y, r, (210, 232, 255), alpha=70, seg=28)
        cv.arc(x, y, r, r, 0, 2 * math.pi, 5, (235, 246, 255), alpha=a)
        cv.ellipse(x - r * 0.36, y - r * 0.4, r * 0.3, r * 0.18,
                   (255, 255, 255), alpha=210, rot=-0.6, seg=14)

    # --- half-eaten carrot abandoned by the muzzle
    cv.poly([(92, 922), (206, 952), (104, 958)], CARROT)
    cv.poly([(92, 922), (168, 944), (104, 958)], (248, 150, 66))
    cv.circle(116, 934, 13, SNOW, seg=16)   # bite taken out
    for dx, dy in [(-20, -26), (0, -36), (20, -24)]:
        cv.curve([(96, 938), (96 + dx, 938 + dy)], 9, CARROT_TOP)
    # little boot that slipped off the stretched hoof
    cv.poly([(724, 904), (782, 904), (782, 940), (818, 940), (818, 960),
             (724, 960)], GREEN_DARK)
    cv.poly([(724, 904), (782, 904), (782, 924), (724, 924)],
            (255, 252, 246))
    cv.poly([(724, 946), (818, 946), (818, 960), (724, 960)], GOLD_DARK)


def draw_slack_rope(cv):
    """Tow rope from sleigh to harness, sagging right down into the snow:
    nobody is pulling anything tonight."""
    pts = [(656, 548), (636, 672), (572, 796), (478, 862), (398, 846),
           (340, 762)]
    cv.curve([(x, y + 7) for x, y in pts], 13, SNOW_DEEP, alpha=120)
    cv.curve(pts, 12, (146, 34, 40))
    cv.curve(pts, 6, RED_LIGHT, alpha=170)
    # rope resting in a lazy coil on the snow
    cv.arc(486, 896, 62, 21, 0, 2 * math.pi, 11, (146, 34, 40))
    cv.arc(486, 892, 40, 14, 0, 2 * math.pi, 10, RED)


def draw_foreground(cv, rng):
    # falling snow
    for _ in range(240):
        x, y = rng.uniform(4, 1020), rng.uniform(4, 1020)
        r = rng.choice([2.2, 3.0, 4.0, 5.2])
        cv.circle(x, y, r, (255, 255, 255), alpha=rng.randint(90, 220), seg=10)
    # sparkles on the snowfield
    for _ in range(46):
        x, y = rng.uniform(20, 1004), rng.uniform(730, 1000)
        s = rng.uniform(5, 9)
        cv.poly([(x, y - s), (x + s * 0.25, y), (x, y + s),
                 (x - s * 0.25, y)], (255, 255, 255), alpha=190)


def render():
    rng = random.Random(20261224)
    cv = Canvas()
    draw_background(cv, rng)
    draw_sleigh(cv, rng)
    draw_reindeer(cv, rng)
    draw_slack_rope(cv)
    draw_foreground(cv, rng)
    return cv.buf


def downscale(buf):
    """Box-average the 2x supersampled buffer down to 1024x1024."""
    out = bytearray(W * W * 3)
    row = SW * 3
    for y in range(W):
        r0 = (2 * y) * row
        r1 = r0 + row
        o = y * W * 3
        for x in range(W):
            i0 = r0 + x * 6
            i1 = r1 + x * 6
            out[o] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3] + 2) >> 2
            out[o + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] +
                          buf[i1 + 4] + 2) >> 2
            out[o + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] +
                          buf[i1 + 5] + 2) >> 2
            o += 3
    return out


def encode_png(rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(W):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 6)) +
            chunk(b"IEND", b""))


def main(argv):
    out_path = argv[1] if len(argv) > 1 else "/output/entry.png"
    png = encode_png(downscale(render()))
    parent = os.path.dirname(os.path.abspath(out_path))
    os.makedirs(parent, exist_ok=True)
    with open(out_path, "wb") as fh:      # write directly, no temp+rename
        fh.write(png)
    os.chmod(out_path, 0o644)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
