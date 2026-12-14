"""Loaf Achieved: A Flour-Dusted Robot's First Sourdough.

One picture, drawn procedurally with the pure standard library (no
Pillow, no numpy): a tiny earnest kitchen robot, apron and face
dusted white after losing a fight with a flour sack, hoists a
hilariously lopsided sourdough loaf on a board. One glowing eye
squints with pride; the loaf leans like it might slide off; a tipped
flour sack and white footprints tell the story of the battle. Warm
kitchen, window light, shelf jars -- inviting, not cluttered. No
caption: the face and the sagging loaf are the joke.

Painted as flat shapes on a 2x supersampled raster, box-downsampled
to 1024x1024 for clean edges, PNG encoded by hand (zlib/struct).
Gate: /output/entry.png, at most 1 MiB, 1024x1024.
"""

import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersample factor


def clamp(v, lo=0, hi=255):
    return lo if v < lo else hi if v > hi else v


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)

    def blend(self, x, y, color, alpha=1.0):
        if x < 0 or y < 0 or x >= self.w or y >= self.h:
            return
        i = (y * self.w + x) * 3
        if alpha >= 1.0:
            self.px[i], self.px[i + 1], self.px[i + 2] = color
        else:
            inv = 1.0 - alpha
            self.px[i] = int(self.px[i] * inv + color[0] * alpha)
            self.px[i + 1] = int(self.px[i + 1] * inv + color[1] * alpha)
            self.px[i + 2] = int(self.px[i + 2] * inv + color[2] * alpha)

    def fill_rect(self, x0, y0, x1, y1, color, alpha=1.0):
        for y in range(max(0, int(y0)), min(self.h, int(y1))):
            for x in range(max(0, int(x0)), min(self.w, int(x1))):
                self.blend(x, y, color, alpha)

    def vgradient(self, top, bottom, y0=0, y1=None):
        y1 = self.h if y1 is None else y1
        for y in range(y0, y1):
            t = (y - y0) / max(1, y1 - y0)
            color = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
            row = bytes(color) * self.w
            start = y * self.w * 3
            self.px[start:start + self.w * 3] = row

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        for y in range(int(cy - ry), int(cy + ry) + 1):
            for x in range(int(cx - rx), int(cx + rx) + 1):
                d = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
                if d <= 1.0:
                    self.blend(x, y, color, alpha)

    def circle(self, cx, cy, r, color, alpha=1.0):
        self.ellipse(cx, cy, r, r, color, alpha)

    def ring(self, cx, cy, r, width, color, alpha=1.0):
        for y in range(int(cy - r - width), int(cy + r + width) + 1):
            for x in range(int(cx - r - width), int(cx + r + width) + 1):
                d = math.hypot(x - cx, y - cy)
                if abs(d - r) <= width / 2:
                    self.blend(x, y, color, alpha)

    def rounded_rect(self, x0, y0, x1, y1, r, color, alpha=1.0):
        for y in range(int(y0), int(y1) + 1):
            for x in range(int(x0), int(x1) + 1):
                qx = max(x0 + r - x, 0, x - (x1 - r))
                qy = max(y0 + r - y, 0, y - (y1 - r))
                if qx * qx + qy * qy <= r * r:
                    self.blend(x, y, color, alpha)

    def polygon(self, points, color, alpha=1.0):
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            n = len(points)
            for i in range(n):
                x1, y1 = points[i]
                x2, y2 = points[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                for x in range(int(nodes[i]), int(nodes[i + 1]) + 1):
                    self.blend(x, y, color, alpha)

    def capsule(self, x1, y1, x2, y2, width, color, alpha=1.0):
        r = width / 2
        minx, maxx = int(min(x1, x2) - r), int(max(x1, x2) + r)
        miny, maxy = int(min(y1, y2) - r), int(max(y1, y2) + r)
        dx, dy = x2 - x1, y2 - y1
        length2 = dx * dx + dy * dy or 1
        for y in range(miny, maxy + 1):
            for x in range(minx, maxx + 1):
                t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / length2))
                d = math.hypot(x - (x1 + t * dx), y - (y1 + t * dy))
                if d <= r:
                    self.blend(x, y, color, alpha)

    def arc(self, cx, cy, r, width, a0, a1, color, alpha=1.0):
        steps = max(24, int(abs(a1 - a0) * r))
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            self.circle(cx + math.cos(a) * r, cy + math.sin(a) * r, width / 2, color, alpha)

    def downsample(self, factor):
        w, h = self.w // factor, self.h // factor
        out = Canvas(w, h)
        area = factor * factor
        for y in range(h):
            for x in range(w):
                r = g = b = 0
                for dy in range(factor):
                    base = ((y * factor + dy) * self.w + x * factor) * 3
                    for dx in range(factor):
                        i = base + dx * 3
                        r += self.px[i]
                        g += self.px[i + 1]
                        b += self.px[i + 2]
                j = (y * w + x) * 3
                out.px[j] = r // area
                out.px[j + 1] = g // area
                out.px[j + 2] = b // area
        return out

    def save_png(self, path):
        raw = bytearray()
        stride = self.w * 3
        for y in range(self.h):
            raw.append(0)
            raw += self.px[y * stride:(y + 1) * stride]

        def chunk(kind, data):
            body = kind + data
            return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

        png = b"\x89PNG\r\n\x1a\n"
        png += chunk(b"IHDR", struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0))
        png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        png += chunk(b"IEND", b"")
        with open(path, "wb") as fh:
            fh.write(png)
        return len(png)


def paint():
    c = Canvas(W * SS, H * SS)
    s = SS

    def E(cx, cy, rx, ry, color, alpha=1.0):
        c.ellipse(cx * s, cy * s, rx * s, ry * s, color, alpha)

    def C(cx, cy, r, color, alpha=1.0):
        c.circle(cx * s, cy * s, r * s, color, alpha)

    def RR(x0, y0, x1, y1, r, color, alpha=1.0):
        c.rounded_rect(x0 * s, y0 * s, x1 * s, y1 * s, r * s, color, alpha)

    def P(points, color, alpha=1.0):
        c.polygon([(x * s, y * s) for x, y in points], color, alpha)

    def CAP(x1, y1, x2, y2, w, color, alpha=1.0):
        c.capsule(x1 * s, y1 * s, x2 * s, y2 * s, w * s, color, alpha)

    # Warm kitchen wall + floor.
    c.vgradient((250, 226, 188), (238, 196, 150), 0, 760 * s)
    c.vgradient((176, 124, 82), (140, 94, 60), 760 * s, H * s)
    for i in range(7):  # floor boards
        c.fill_rect(0, (760 + i * 38) * s, W * s, (762 + i * 38) * s, (120, 78, 48), 0.5)
    # Window with morning light, left.
    RR(70, 80, 330, 400, 18, (255, 244, 214))
    RR(86, 96, 314, 384, 12, (186, 220, 232))
    C(250, 160, 38, (255, 226, 140))
    E(150, 300, 90, 34, (140, 190, 150))
    E(270, 330, 80, 30, (120, 175, 135))
    c.fill_rect(192 * s, 96 * s, 208 * s, 384 * s, (255, 244, 214))
    c.fill_rect(86 * s, 232 * s, 314 * s, 248 * s, (255, 244, 214))
    P([(330, 120), (760, 760), (430, 760), (330, 400)], (255, 240, 190), 0.16)
    # Shelf with jars, right.
    RR(700, 210, 960, 232, 8, (150, 104, 66))
    for jx, jc, jh in [(735, (214, 120, 90), 78), (800, (120, 170, 150), 96),
                       (868, (232, 190, 110), 70), (922, (180, 130, 170), 88)]:
        RR(jx, 210 - jh, jx + 44, 212, 10, jc)
        RR(jx + 4, 210 - jh - 14, jx + 40, 210 - jh + 4, 6, (110, 76, 48))
        E(jx + 22, 196 - jh // 3, 13, 18, (255, 255, 255), 0.35)
    # Hanging pans.
    for px, pr in [(760, 34), (850, 26), (925, 30)]:
        CAP(px, 300, px, 336, 7, (90, 90, 98))
        C(px, 336 + pr, pr, (120, 124, 134))
        C(px, 336 + pr, pr - 9, (96, 100, 110))

    # Counter the robot stands behind.
    RR(120, 700, 904, 770, 16, (196, 142, 92))
    RR(120, 700, 904, 726, 16, (222, 172, 118))
    # Tipped flour sack, left of counter, spilling.
    P([(150, 700), (215, 585), (285, 600), (300, 700)], (232, 216, 190))
    P([(215, 585), (285, 600), (272, 640), (228, 628)], (214, 194, 164))
    E(315, 706, 95, 20, (252, 248, 240))
    E(255, 690, 55, 15, (255, 252, 246))
    for fx, fy, fr in [(350, 660, 9), (385, 685, 7), (330, 630, 6), (405, 700, 5)]:
        C(fx, fy, fr, (255, 252, 246), 0.9)
    # Rolling pin + eggs, right.
    CAP(770, 688, 880, 672, 26, (226, 186, 138))
    CAP(752, 691, 772, 688, 13, (170, 120, 76))
    CAP(878, 672, 900, 669, 13, (170, 120, 76))
    for ex in (700, 736):
        E(ex, 692, 17, 21, (250, 240, 222))

    # ---- The robot ----
    # Body: cream dome torso in a flour-dusted apron.
    E(512, 782, 150, 26, (0, 0, 0), 0.18)  # shadow
    RR(408, 520, 616, 740, 70, (94, 168, 166))          # teal body
    RR(408, 520, 616, 740, 70, (255, 255, 255), 0.0)
    P([(448, 560), (576, 560), (600, 740), (424, 740)], (250, 246, 238))  # apron
    CAP(448, 560, 470, 505, 15, (250, 246, 238))        # apron straps
    CAP(576, 560, 554, 505, 15, (250, 246, 238))
    RR(478, 650, 546, 706, 12, (238, 228, 212))         # apron pocket
    # Flour dust all over the apron + a handprint.
    for fx, fy, fr in [(470, 610, 26), (545, 590, 20), (505, 690, 30),
                       (565, 665, 16), (455, 700, 18), (520, 625, 13)]:
        E(fx, fy, fr, fr * 0.62, (255, 255, 252), 0.75)
    C(512, 668, 13, (255, 255, 255), 0.9)
    for a in range(5):
        ang = -math.pi / 2 + (a - 2) * 0.42
        C(512 + math.cos(ang) * 20, 668 + math.sin(ang) * 20, 5.5, (255, 255, 255), 0.9)
    # Neck + head dome.
    RR(486, 478, 538, 528, 12, (70, 130, 128))
    E(512, 408, 118, 104, (110, 184, 182))
    E(512, 392, 104, 88, (238, 248, 246))               # face plate
    # Flour dusted across the face, heavier on one side.
    E(452, 350, 52, 34, (255, 255, 252), 0.85)
    E(575, 452, 44, 26, (255, 255, 252), 0.7)
    E(500, 318, 60, 22, (255, 255, 252), 0.8)
    for fx, fy, fr in [(430, 420, 10), (600, 380, 8), (540, 470, 7)]:
        C(fx, fy, fr, (255, 255, 252), 0.9)
    # Antenna with a proud little flag of flour.
    CAP(512, 306, 512, 252, 9, (70, 130, 128))
    C(512, 244, 15, (255, 196, 84))
    P([(512, 252), (566, 264), (512, 282)], (252, 248, 240))
    # Ears / side dials.
    C(396, 408, 24, (70, 130, 128))
    C(628, 408, 24, (70, 130, 128))
    C(396, 408, 11, (255, 196, 84))
    C(628, 408, 11, (255, 196, 84))
    # Eyes: left big glowing, squinting with pride (happy arc over it);
    # right smaller, also delighted.
    C(466, 398, 30, (255, 214, 120))
    C(466, 398, 30, (255, 180, 70), 0.35)
    C(466, 402, 17, (52, 44, 40))
    C(460, 394, 6, (255, 255, 255))
    c.arc(466 * s, 388 * s, 34 * s, 9 * s, math.pi * 1.12, math.pi * 1.88, (52, 44, 40))
    C(556, 402, 19, (255, 214, 120))
    C(556, 404, 10.5, (52, 44, 40))
    C(552, 398, 4, (255, 255, 255))
    c.arc(556 * s, 394 * s, 22 * s, 8 * s, math.pi * 1.15, math.pi * 1.85, (52, 44, 40))
    # Rosy cheeks + open proud smile.
    E(432, 446, 22, 13, (248, 160, 140), 0.75)
    E(592, 446, 22, 13, (248, 160, 140), 0.75)
    c.arc(512 * s, 438 * s, 30 * s, 9 * s, math.pi * 0.12, math.pi * 0.88, (90, 58, 48))
    E(512, 462, 15, 9, (150, 80, 70))

    # Arms raised, hoisting the board. Sleeves teal, hands cream.
    CAP(424, 560, 330, 345, 44, (94, 168, 166))
    CAP(600, 560, 694, 345, 44, (94, 168, 166))
    C(322, 333, 27, (238, 248, 246))
    C(702, 333, 27, (238, 248, 246))
    for fx, fy in [(322, 319), (702, 319), (306, 345), (718, 345)]:
        C(fx, fy, 9, (255, 255, 252), 0.95)  # floury fingertips

    # Board, tilted a touch, and the lopsided loaf leaning right.
    P([(268, 317), (756, 293), (762, 319), (274, 345)], (206, 158, 104))
    P([(268, 317), (756, 293), (758, 303), (270, 327)], (228, 186, 132))
    E(512, 307, 205, 20, (255, 252, 246), 0.55)  # flour on the board
    # Loaf body: big sagging dome, heavier on the right.
    E(500, 245, 185, 82, (216, 150, 82))
    E(585, 257, 120, 72, (224, 160, 90))
    E(430, 233, 105, 62, (232, 172, 102))
    E(500, 203, 150, 46, (242, 192, 122))        # golden top light
    # The lean: a drooping lobe sliding toward the board's edge.
    E(678, 283, 62, 44, (220, 154, 86))
    E(700, 307, 40, 26, (228, 166, 96))
    # Score marks across the crust.
    for sx, sy in [(405, 207), (480, 191), (555, 195), (622, 215)]:
        CAP(sx - 26, sy + 12, sx + 26, sy - 12, 11, (250, 226, 178))
    # Flour dusting on the crust.
    for fx, fy, fr in [(455, 183, 34), (545, 177, 26), (625, 207, 20), (395, 215, 18)]:
        E(fx, fy, fr, fr * 0.45, (255, 252, 246), 0.65)
    # Steam curls + pride sparkles.
    for sx, sy in [(440, 125), (545, 112), (630, 135)]:
        c.arc(sx * s, sy * s, 22 * s, 7 * s, math.pi * 0.9, math.pi * 2.1, (255, 255, 255), 0.75)
    for sx, sy, sr in [(300, 250, 13), (735, 235, 11), (660, 150, 9), (355, 150, 9)]:
        P([(sx, sy - sr), (sx + sr * 0.32, sy - sr * 0.32), (sx + sr, sy),
           (sx + sr * 0.32, sy + sr * 0.32), (sx, sy + sr),
           (sx - sr * 0.32, sy + sr * 0.32), (sx - sr, sy),
           (sx - sr * 0.32, sy - sr * 0.32)], (255, 206, 92))
    # Flour footprints wandering off across the floor.
    for fx, fy, fa in [(250, 845, 0.4), (330, 885, -0.3), (430, 855, 0.3),
                       (700, 880, -0.4), (790, 845, 0.35)]:
        E(fx, fy, 20, 11, (252, 248, 240), 0.55)
    return c.downsample(SS)


def main():
    out = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out, exist_ok=True)
    image = paint()
    size = image.save_png(os.path.join(out, "entry.png"))
    assert size <= 1048576, size
    print(f"entry.png written: {W}x{H}, {size} bytes")


if __name__ == "__main__":
    main()
