#!/usr/bin/env python3
"""Wordless cartoon: a proud guard dog cheer-lifts a raccoon to the cookie jar.
Pure stdlib rasterizer: polygon/ellipse/capsule shapes at 2x, box-downsampled,
encoded as PNG with zlib+struct. Deterministic, no text anywhere."""
import math, os, struct, zlib

W = H = 1024
S = 2                      # supersampling factor
SW, SH = W * S, H * S
buf = bytearray(SW * SH * 3)

INK   = (59, 35, 20)
CREAM = (255, 243, 214)

def _set_span(y, x0, x1, col):
    if y < 0 or y >= SH: return
    x0 = max(0, x0); x1 = min(SW - 1, x1)
    if x1 < x0: return
    i = (y * SW + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)

def poly(pts, col):
    """Scanline polygon fill. pts in 1024-space."""
    p = [(x * S, y * S) for x, y in pts]
    ys = [q[1] for q in p]
    y0, y1 = max(0, int(min(ys))), min(SH - 1, int(max(ys)))
    n = len(p)
    for y in range(y0, y1 + 1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            x1, yy1 = p[i]; x2, yy2 = p[(i + 1) % n]
            if (yy1 <= yc < yy2) or (yy2 <= yc < yy1):
                xs.append(x1 + (yc - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _set_span(y, int(math.ceil(xs[i] - 0.5)), int(math.floor(xs[i + 1] - 0.5)), col)

def ellipse_pts(cx, cy, rx, ry, rot=0.0, a0=0.0, a1=2 * math.pi, n=56):
    cr, sr = math.cos(rot), math.sin(rot)
    out = []
    for i in range(n + 1):
        t = a0 + (a1 - a0) * i / n
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        out.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
    return out

def ellipse(cx, cy, rx, ry, col, rot=0.0):
    poly(ellipse_pts(cx, cy, rx, ry, rot), col)

def stroke(pts, width, col, closed=False):
    """Thick polyline: segment quads + round joints."""
    seq = list(pts) + ([pts[0]] if closed else [])
    r = width / 2.0
    for (x1, y1), (x2, y2) in zip(seq, seq[1:]):
        dx, dy = x2 - x1, y2 - y1
        L = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / L * r, dx / L * r
        poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
              (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], col)
    for x, y in seq:
        ellipse(x, y, r, r, col, n=20) if False else poly(ellipse_pts(x, y, r, r, n=20), col)

def shape(pts, col, ow=7):
    if ow: stroke(pts, ow, INK, closed=True)
    poly(pts, col)

def ell(cx, cy, rx, ry, col, rot=0.0, ow=7):
    pts = ellipse_pts(cx, cy, rx, ry, rot)
    if ow: stroke(pts, ow, INK, closed=True)
    poly(pts, col)

def capsule(p1, p2, width, col, ow=7):
    if ow: stroke([p1, p2], width + ow, INK)
    stroke([p1, p2], width, col)

def curve(p0, p1, p2, width, col, ow=0):
    pts = []
    for i in range(25):
        t = i / 24
        x = (1-t)**2*p0[0] + 2*(1-t)*t*p1[0] + t*t*p2[0]
        y = (1-t)**2*p0[1] + 2*(1-t)*t*p1[1] + t*t*p2[1]
        pts.append((x, y))
    if ow: stroke(pts, width + ow, INK)
    stroke(pts, width, col)
    return pts

def rrect(x, y, w, h, r, col, ow=0):
    pts = []
    for cx, cy, a0 in ((x+w-r, y+r, -math.pi/2), (x+w-r, y+h-r, 0),
                       (x+r, y+h-r, math.pi/2), (x+r, y+r, math.pi)):
        pts += ellipse_pts(cx, cy, r, r, a0=a0, a1=a0 + math.pi/2, n=10)
    shape(pts, col, ow)

def heart(cx, cy, s, col):
    pts = []
    for i in range(41):
        t = 2 * math.pi * i / 40
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2*t) - 2 * math.cos(3*t) - math.cos(4*t)
        pts.append((cx + x * s / 16, cy - y * s / 16))
    shape(pts, col, 5)

def sparkle(cx, cy, s, col):
    pts = [(cx, cy-s), (cx+s*0.22, cy-s*0.22), (cx+s, cy), (cx+s*0.22, cy+s*0.22),
           (cx, cy+s), (cx-s*0.22, cy+s*0.22), (cx-s, cy), (cx-s*0.22, cy-s*0.22)]
    shape(pts, col, 4)

def cookie(cx, cy, r, rot=0.0):
    ell(cx, cy, r, r * 0.92, (222, 160, 84), rot, 6)
    for dx, dy in ((-0.4, -0.3), (0.35, -0.45), (0.05, 0.1), (-0.45, 0.4), (0.5, 0.35)):
        cr, sr = math.cos(rot), math.sin(rot)
        ellipse(cx + (dx*cr - dy*sr) * r, cy + (dx*sr + dy*cr) * r,
                r * 0.16, r * 0.14, (101, 58, 28))

# ---------------------------------------------------------------- scene
def draw():
    # background: warm wall gradient
    top, bot = (255, 236, 196), (255, 205, 150)
    for y in range(H):
        t = y / H
        col = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
        _set_span(y * S, 0, SW - 1, col); _set_span(y * S + 1, 0, SW - 1, col)
    # backsplash tiles (upper right, behind counter)
    rrect(540, 40, 484, 285, 6, (140, 205, 196), 0)
    for gx in range(540, 1025, 81):
        stroke([(gx, 40), (gx, 325)], 4, (110, 180, 172))
    for gy in range(40, 326, 71):
        stroke([(540, gy), (1024, gy)], 4, (110, 180, 172))
    # round night window, top left
    ell(150, 150, 118, 118, (46, 62, 110), ow=12)
    ellipse(105, 105, 34, 34, (255, 238, 170))
    ellipse(122, 96, 30, 30, (46, 62, 110))
    for sx, sy, ss in ((205, 90, 7), (225, 165, 6), (80, 205, 6), (180, 225, 5)):
        sparkle(sx, sy, ss + 6, (255, 240, 180))
    stroke([(150, 34), (150, 266)], 10, (150, 96, 55))
    stroke([(34, 150), (266, 150)], 10, (150, 96, 55))
    ell(150, 150, 118, 118, (46, 62, 110), ow=0) if False else None
    stroke(ellipse_pts(150, 150, 118, 118), 12, (150, 96, 55), closed=True)

    # floor
    poly([(0, 884), (1024, 884), (1024, 1024), (0, 1024)], (196, 132, 80))
    for fx in range(-200, 1200, 170):
        stroke([(fx, 1024), (fx + 90, 884)], 5, (172, 112, 64))
    stroke([(0, 884), (1024, 884)], 8, INK)
    # rug under dog
    ell(330, 952, 300, 52, (214, 84, 78), ow=7)
    ell(330, 952, 238, 36, (232, 116, 102), ow=0)

    # ---- kitchen counter / cabinets (right)
    rrect(588, 348, 436, 540, 10, (66, 140, 140), 8)          # cabinet body
    for dx in (612, 812):                                      # doors
        rrect(dx, 392, 176, 300, 14, (82, 158, 156), 6)
        ellipse(dx + 150 if dx < 700 else dx + 26, 545, 13, 13, (255, 205, 92))
        stroke(ellipse_pts(dx + 150 if dx < 700 else dx + 26, 545, 13, 13), 5, INK, closed=True)
    rrect(612, 716, 376, 128, 14, (82, 158, 156), 6)           # drawer
    capsule((745, 780), (855, 780), 16, (255, 205, 92), 6)
    rrect(552, 308, 472, 52, 16, (170, 104, 58), 8)            # countertop slab
    rrect(552, 308, 472, 20, 10, (198, 132, 76), 0)

    # ---- cookie jar tipped on its side, mouth facing the raccoon
    # jar body (glass) lying horizontally
    jar = ellipse_pts(932, 228, 88, 80)
    shape(jar, (196, 232, 238), 8)
    ell(932, 228, 88, 80, (196, 232, 238), ow=0)
    # cookies visible inside jar
    cookie(965, 200, 32, 0.4); cookie(958, 258, 29, -0.3); cookie(918, 232, 27, 0.9)
    # jar mouth rim (left opening)
    ell(856, 228, 28, 64, (150, 205, 216), ow=8)
    ell(856, 228, 16, 50, (92, 58, 34), ow=0)
    # glass highlight
    curve((895, 165), (950, 150), (992, 188), 13, (240, 252, 255))
    curve((905, 162), (918, 228), (905, 294), 6, (150, 205, 216))
    curve((972, 168), (984, 228), (972, 288), 6, (150, 205, 216))
    # lid knocked off, upside down on counter
    ell(972, 326, 40, 14, (214, 84, 78), ow=6)
    ellipse(972, 311, 12, 10, (214, 84, 78))
    stroke(ellipse_pts(972, 311, 12, 10), 5, INK, closed=True)
    # cookies spilling onto counter + a snack sack at far right edge
    cookie(812, 302, 25, 0.2)

    # soft shadows
    ell(330, 918, 240, 30, (150, 92, 52), ow=0)
    ell(760, 892, 210, 22, (150, 92, 52), ow=0)

    # ================= DOG (big, left, standing, cheer-lifting)
    GOLD, GOLD_D, BROWN = (240, 176, 92), (222, 148, 66), (146, 90, 48)
    # wagging tail (behind body, sweeping left) + motion arcs
    curve((215, 760), (80, 720), (62, 585), 58, GOLD, 9)
    curve((86, 640), (70, 585), (92, 540), 52, CREAM, 0)
    for r_ in (95, 140):
        pts = ellipse_pts(150, 700, r_, r_ * 0.8, a0=math.radians(150), a1=math.radians(215), n=16)
        stroke(pts, 9, (200, 120, 70))
    # hind legs + big feet
    capsule((255, 800), (235, 905), 92, GOLD, 8)
    capsule((420, 800), (455, 905), 92, GOLD, 8)
    ell(215, 925, 82, 34, CREAM, ow=8)
    ell(482, 925, 82, 34, CREAM, ow=8)
    for tx in (168, 205, 242):
        stroke([(tx, 905), (tx, 928)], 6, INK)
    for tx in (435, 472, 509):
        stroke([(tx, 905), (tx, 928)], 6, INK)
    # body (pear)
    ell(345, 720, 185, 215, GOLD, ow=9)
    ell(360, 765, 118, 150, CREAM, ow=0)                       # belly
    ell(238, 640, 52, 74, GOLD_D, 0.5, 0)                      # spot
    # raised front arms reaching up-right to hold raccoon's feet
    capsule((425, 715), (675, 518), 72, GOLD_D, 8)
    capsule((468, 612), (602, 498), 72, GOLD, 8)
    # head
    ell(320, 452, 190, 168, GOLD, ow=9)
    # floppy ears
    ell(152, 470, 58, 128, BROWN, 0.28, 8)
    ell(492, 452, 54, 118, BROWN, -0.35, 8)
    ell(160, 500, 30, 86, (176, 118, 70), 0.28, 0)
    # forehead spot
    ell(320, 330, 74, 42, GOLD_D, 0, 0)
    # muzzle
    ell(345, 535, 118, 82, CREAM, ow=7)
    # open beaming grin with tongue lolling out
    mouth = ellipse_pts(345, 548, 82, 56, a0=math.radians(8), a1=math.radians(172), n=28)
    shape(mouth + [(345, 548)], (122, 52, 44), 7)
    ell(378, 600, 34, 52, (244, 128, 150), -0.25, 7)           # tongue
    stroke([(378, 562), (386, 622)], 6, (214, 92, 118))
    # teeth hint
    rrect(300, 540, 34, 24, 8, (255, 255, 255), 5)
    # nose (big, shiny) above grin
    ell(345, 488, 44, 32, (52, 36, 34), ow=6)
    ellipse(330, 478, 14, 9, (255, 255, 255))
    stroke([(345, 518), (345, 540)], 7, INK)
    # dopey proud eyes looking up-right at raccoon
    for ex in (252, 408):
        ell(ex, 428, 40, 46, (255, 255, 255), ow=7)
        ellipse(ex + 17, 406, 19, 22, (52, 36, 34))
        ellipse(ex + 23, 398, 7, 8, (255, 255, 255))
    # raised happy brows
    curve((214, 366), (254, 338), (294, 362), 12, BROWN)
    curve((368, 362), (410, 334), (450, 358), 12, BROWN)
    # rosy cheeks
    ellipse(205, 528, 34, 22, (248, 160, 140))
    ellipse(478, 520, 30, 20, (248, 160, 140))
    # guard collar: red band, gold studs, round tag (no lettering)
    collar = ellipse_pts(335, 612, 148, 52, a0=math.radians(15), a1=math.radians(165), n=28)
    stroke(collar, 40, (214, 64, 62))
    stroke(ellipse_pts(335, 612, 148, 52, a0=math.radians(15), a1=math.radians(165), n=28), 40, (214, 64, 62))
    for ang in (35, 65, 95, 125, 152):
        a = math.radians(ang)
        ellipse(335 + 148 * math.cos(a), 612 + 52 * math.sin(a), 10, 10, (255, 205, 92))
    ell(335, 682, 27, 27, (255, 205, 92), ow=6)
    sparkle(335, 682, 13, (255, 240, 180))

    # second raised arm redrawn in the foreground (the first pass is buried
    # behind the head/ear and the other arm, leaving a single plank): a
    # lighter, steeper arm to the left paw so the two-paw cheer-lift reads
    capsule((498, 662), (604, 504), 58, GOLD, 8)
    curve((528, 612), (562, 560), (592, 522), 10, GOLD_D)
    # dog paws cupping raccoon feet (drawn after arms, under raccoon)
    ell(608, 492, 52, 34, CREAM, -0.3, 8)
    ell(682, 508, 52, 34, CREAM, 0.25, 8)

    # ================= RACCOON (tiny, lifted, reaching into jar)
    GREY, GREY_D, MASK = (158, 166, 178), (104, 112, 128), (62, 66, 80)
    # big striped tail sweeping out to the right, hanging beside the cabinet
    curve((745, 440), (905, 470), (895, 640), 84, GREY, 8)
    for t in (0.22, 0.45, 0.68, 0.88):
        bx = (1-t)**2*745 + 2*(1-t)*t*905 + t*t*895
        by = (1-t)**2*440 + 2*(1-t)*t*470 + t*t*640
        capsule((bx - 34, by - 6), (bx + 34, by + 10), 30, MASK, 0)
    curve((895, 640), (888, 682), (852, 700), 62, GREY_D, 0)
    # legs down to dog's paws
    capsule((640, 435), (612, 480), 46, GREY, 7)
    capsule((700, 445), (680, 494), 46, GREY, 7)
    ell(608, 488, 34, 20, MASK, -0.2, 6)                       # feet on dog paws
    ell(682, 502, 34, 20, MASK, 0.2, 6)
    # body leaning toward jar
    ell(688, 372, 110, 126, GREY, -0.32, 8)
    ell(704, 396, 68, 86, (232, 236, 240), -0.32, 0)          # belly
    # loot sack clutched at its left side, cookies poking out of the tied top
    sack = [(592, 356), (560, 420), (578, 478), (640, 492), (676, 452), (664, 384), (628, 348)]
    shape(sack, (198, 152, 96), 7)
    cookie(600, 344, 23, 0.3); cookie(640, 338, 20, -0.4)
    curve((588, 362), (620, 346), (654, 364), 13, (150, 104, 58))
    capsule((652, 352), (618, 424), 40, GREY, 7)               # clutching arm over sack
    ell(614, 432, 24, 20, MASK, ow=6)
    # head (shifted left so the jar mouth stays visible)
    ell(722, 258, 94, 84, GREY, ow=8)
    # short rounded ears with pale inner
    shape([(658, 208), (640, 140), (706, 178)], GREY, 7)
    shape([(782, 204), (812, 138), (828, 210)], GREY, 7)
    shape([(664, 190), (656, 156), (688, 180)], (240, 200, 200), 0)
    shape([(794, 186), (808, 156), (816, 192)], (240, 200, 200), 0)
    # bandit mask
    ell(722, 248, 86, 42, MASK, -0.05, 0)
    ell(690, 202, 58, 28, GREY, 0, 0)                          # forehead back over mask top
    # sly half-lidded eyes glancing right at the jar
    for ex in (688, 758):
        ell(ex, 252, 23, 25, (255, 255, 255), ow=6)
        ellipse(ex + 11, 256, 11, 13, (40, 36, 40))
        ellipse(ex + 15, 251, 4, 5, (255, 255, 255))
        curve((ex - 23, 234), (ex, 224), (ex + 23, 234), 11, MASK)  # heavy lid
    # stuffed bulging cheeks + pointed muzzle
    ell(652, 306, 38, 32, (214, 220, 228), ow=6)
    ell(792, 306, 38, 32, (214, 220, 228), ow=6)
    ell(722, 312, 50, 38, (240, 243, 246), ow=6)
    ell(722, 290, 18, 13, (52, 40, 44), ow=5)                  # nose
    curve((684, 328), (722, 348), (762, 326), 9, INK)         # smug grin
    cookie(690, 344, 23, 0.15)                                 # cookie clamped in teeth
    ellipse(648, 288, 17, 11, (248, 170, 150))
    ellipse(796, 288, 17, 11, (248, 170, 150))
    for wy, tilt in ((306, -7), (318, 3)):                     # short whiskers
        stroke([(672, wy), (632, wy + tilt)], 5, INK)
        stroke([(772, wy), (812, wy + tilt)], 5, INK)
    # long reaching arm drawn OVER head/body, paw inside the jar mouth
    capsule((768, 348), (848, 252), 42, GREY, 7)
    cookie(826, 208, 31, 0.5)                                  # cookie being pulled out, big and clear of the rim
    ell(852, 248, 25, 21, MASK, ow=6)

    # overturned dog bowl + spilled kibble on the floor (guard off duty)
    shape([(754, 928), (922, 928), (892, 976), (784, 976)], (214, 84, 78), 7)
    ell(838, 928, 84, 24, (232, 116, 102), ow=6)
    ell(838, 928, 60, 15, (150, 96, 55), ow=5)
    sparkle(838, 958, 12, (255, 220, 170))
    for kx, ky in ((726, 962), (756, 978), (700, 982), (940, 970), (968, 952)):
        ellipse(kx, ky, 11, 9, (150, 96, 55))
        stroke(ellipse_pts(kx, ky, 11, 9), 4, INK, closed=True)

    # ---- falling cookies, crumbs, joy marks
    cookie(545, 315, 24, 0.7)
    for cx, cy in ((600, 250), (545, 520), (905, 520), (470, 300)):
        ellipse(cx, cy, 7, 6, (190, 128, 66))
    heart(505, 235, 34, (240, 96, 120))
    heart(425, 175, 24, (244, 128, 150))
    sparkle(585, 160, 26, (255, 196, 64))
    sparkle(940, 95, 22, (255, 196, 64))
    sparkle(88, 352, 20, (255, 196, 64))
    # scramble motion lines near raccoon feet
    for mx, my in ((560, 545), (730, 560)):
        stroke([(mx, my), (mx - 34, my + 20)], 8, (200, 120, 70))
        stroke([(mx + 8, my + 34), (mx - 22, my + 52)], 8, (200, 120, 70))

def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        r0 = (2 * y) * SW * 3; r1 = r0 + SW * 3; o = y * W * 3
        for x in range(W):
            i = r0 + x * 6; j = r1 + x * 6; k = o + x * 3
            out[k]     = (buf[i]   + buf[i+3] + buf[j]   + buf[j+3]) >> 2
            out[k + 1] = (buf[i+1] + buf[i+4] + buf[j+1] + buf[j+4]) >> 2
            out[k + 2] = (buf[i+2] + buf[i+5] + buf[j+2] + buf[j+5]) >> 2
    return out

def write_png(path, px):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw += px[y * W * 3:(y + 1) * W * 3]
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)

def main():
    draw()
    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"), downsample())

if __name__ == "__main__":
    main()
