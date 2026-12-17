#!/usr/bin/env python3
"""Deny Everything: The Cat on the Keyboard.

One-frame picture: a ginger cat sits on a big keyboard, one paw still
planted on the keys, the other raised in a "wasn't me" gesture, wearing
its most innocent denying face -- while the glowing screen behind it
shows the gibberish email it just sent to the BOSS.

Pure standard library. Renders at 2x and box-downsamples for clean
edges, then writes a PNG with a hand-rolled encoder.
"""
import math
import os
import struct
import zlib

SS = 2                      # supersample factor
W = H = 1024
CW, CH = W * SS, H * SS
buf = bytearray(CW * CH * 3)


def C(hexs):
    return (int(hexs[1:3], 16), int(hexs[3:5], 16), int(hexs[5:7], 16))


# ---------------------------------------------------------------- canvas
def blend(x, y, col, a=1.0):
    if 0 <= x < CW and 0 <= y < CH:
        i = (y * CW + x) * 3
        if a >= 1.0:
            buf[i], buf[i + 1], buf[i + 2] = col
        else:
            buf[i] = int(buf[i] * (1 - a) + col[0] * a)
            buf[i + 1] = int(buf[i + 1] * (1 - a) + col[1] * a)
            buf[i + 2] = int(buf[i + 2] * (1 - a) + col[2] * a)


def hline(x0, x1, y, col, a=1.0):
    if y < 0 or y >= CH:
        return
    x0 = max(0, x0)
    x1 = min(CW - 1, x1)
    if x1 < x0:
        return
    if a >= 1.0:
        row = bytes(col) * (x1 - x0 + 1)
        i = (y * CW + x0) * 3
        buf[i:i + len(row)] = row
    else:
        for x in range(x0, x1 + 1):
            blend(x, y, col, a)


def rect(x, y, w, h, col, a=1.0):
    x, y, w, h = int(x * SS), int(y * SS), int(w * SS), int(h * SS)
    for yy in range(y, y + h):
        hline(x, x + w - 1, yy, col, a)


def rrect(x, y, w, h, r, col, a=1.0):
    """Rounded rectangle (design coords)."""
    x, y, w, h, r = x * SS, y * SS, w * SS, h * SS, r * SS
    for yy in range(int(y), int(y + h)):
        cy = min(max(yy, y + r), y + h - r - 1)
        dy = yy - cy
        dx = math.sqrt(max(0.0, r * r - dy * dy)) if abs(dy) < r else r
        hline(int(x + r - dx), int(x + w - r + dx) - 1, yy, col, a)


def ellipse(cx, cy, rx, ry, col, a=1.0):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    for yy in range(int(cy - ry), int(cy + ry) + 1):
        t = (yy - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        hline(int(cx - dx), int(cx + dx), yy, col, a)


def poly(pts, col, a=1.0):
    p = [(x * SS, y * SS) for x, y in pts]
    ys = [q[1] for q in p]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        n = len(p)
        for i in range(n):
            x0, y0 = p[i]
            x1, y1 = p[(i + 1) % n]
            if (y0 <= yy < y1) or (y1 <= yy < y0):
                xs.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            hline(int(xs[i]), int(xs[i + 1]), yy, col, a)


def capsule(x0, y0, x1, y1, r, col, a=1.0):
    """Thick line segment with round caps (binary-searched scanlines)."""
    x0, y0, x1, y1, r = x0 * SS, y0 * SS, x1 * SS, y1 * SS, r * SS
    dx, dy = x1 - x0, y1 - y0
    L2 = dx * dx + dy * dy or 1.0
    r2 = r * r

    def inside(xx, yy):
        t = max(0.0, min(1.0, ((xx - x0) * dx + (yy - y0) * dy) / L2))
        px, py = x0 + t * dx, y0 + t * dy
        return (xx - px) ** 2 + (yy - py) ** 2 <= r2

    for yy in range(int(min(y0, y1) - r), int(max(y0, y1) + r) + 1):
        lo, hi = min(x0, x1) - r, max(x0, x1) + r
        # distance to the segment is convex in x: find both edges
        mid = (lo + hi) / 2
        if not inside(mid, yy):
            # scan coarsely for any inside point (thin diagonal case)
            found = None
            xx = lo
            while xx <= hi:
                if inside(xx, yy):
                    found = xx
                    break
                xx += r / 2
            if found is None:
                continue
            mid = found
        a_, b_ = lo, mid
        for _ in range(24):
            m = (a_ + b_) / 2
            if inside(m, yy):
                b_ = m
            else:
                a_ = m
        left = b_
        a_, b_ = mid, hi
        for _ in range(24):
            m = (a_ + b_) / 2
            if inside(m, yy):
                a_ = m
            else:
                b_ = m
        hline(int(left), int(a_), yy, col, a)


def outline_ellipse(cx, cy, rx, ry, col, fill, ow=7):
    ellipse(cx, cy, rx + ow, ry + ow, col)
    ellipse(cx, cy, rx, ry, fill)


def outline_poly(pts, col, fill, grow=1.045):
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    big = [(cx + (x - cx) * grow, cy + (y - cy) * grow) for x, y in pts]
    poly(big, col)
    poly(pts, fill)


# ---------------------------------------------------------------- font 5x7
FONT = {
    'A': ".###./#...#/#...#/#####/#...#/#...#/#...#",
    'B': "####./#...#/#...#/####./#...#/#...#/####.",
    'C': ".####/#..../#..../#..../#..../#..../.####",
    'D': "###../#..#./#...#/#...#/#...#/#..#./###..",
    'E': "#####/#..../#..../####./#..../#..../#####",
    'F': "#####/#..../#..../####./#..../#..../#....",
    'G': ".####/#..../#..../#.###/#...#/#...#/.###.",
    'H': "#...#/#...#/#...#/#####/#...#/#...#/#...#",
    'I': ".###./..#../..#../..#../..#../..#../.###.",
    'J': "..###/...#./...#./...#./...#./#..#./.##..",
    'K': "#...#/#..#./#.#../##.../#.#../#..#./#...#",
    'L': "#..../#..../#..../#..../#..../#..../#####",
    'M': "#...#/##.##/#.#.#/#.#.#/#...#/#...#/#...#",
    'N': "#...#/##..#/#.#.#/#..##/#...#/#...#/#...#",
    'O': ".###./#...#/#...#/#...#/#...#/#...#/.###.",
    'P': "####./#...#/#...#/####./#..../#..../#....",
    'Q': ".###./#...#/#...#/#...#/#.#.#/#..#./.##.#",
    'R': "####./#...#/#...#/####./#.#../#..#./#...#",
    'S': ".####/#..../#..../.###./....#/....#/####.",
    'T': "#####/..#../..#../..#../..#../..#../..#..",
    'U': "#...#/#...#/#...#/#...#/#...#/#...#/.###.",
    'V': "#...#/#...#/#...#/#...#/#...#/.#.#./..#..",
    'W': "#...#/#...#/#...#/#.#.#/#.#.#/##.##/#...#",
    'X': "#...#/.#.#./..#../..#../..#../.#.#./#...#",
    'Y': "#...#/#...#/.#.#./..#../..#../..#../..#..",
    'Z': "#####/....#/..#../..#../.#.../#..../#####",
    'a': "...../...../.####/....#/.####/#...#/.####",
    'b': "#..../#..../####./#...#/#...#/#...#/####.",
    'c': "...../...../.####/#..../#..../#..../.####",
    'd': "....#/....#/.####/#...#/#...#/#...#/.####",
    'e': "...../...../.###./#...#/#####/#..../.###.",
    'f': "..##./.#.../.#.../####./.#.../.#.../.#...",
    'g': "...../.####/#...#/#...#/.####/....#/.###.",
    'h': "#..../#..../####./#...#/#...#/#...#/#...#",
    'i': "..#../...../.##../..#../..#../..#../.###.",
    'j': "...#./...../..##./...#./...#./#..#./.##..",
    'k': "#..../#..../#..#./#.#../##.../#.#../#..#.",
    'l': ".##../..#../..#../..#../..#../..#../.###.",
    'm': "...../...../##.#./#.#.#/#.#.#/#.#.#/#.#.#",
    'n': "...../...../####./#...#/#...#/#...#/#...#",
    'o': "...../...../.###./#...#/#...#/#...#/.###.",
    'p': "...../...../####./#...#/#...#/####./#....",
    'q': "...../...../.####/#...#/#...#/.####/....#",
    'r': "...../...../#.##./##..#/#..../#..../#....",
    's': "...../...../.####/#..../.###./....#/####.",
    't': ".#.../.#.../####./.#.../.#.../.#.../..##.",
    'u': "...../...../#...#/#...#/#...#/#..##/.##.#",
    'v': "...../...../#...#/#...#/#...#/.#.#./..#..",
    'w': "...../...../#...#/#.#.#/#.#.#/#.#.#/.#.#.",
    'x': "...../...../#...#/.#.#./..#../.#.#./#...#",
    'y': "...../...../#...#/#...#/.####/....#/.###.",
    'z': "...../...../#####/...#./..#../.#.../#####",
    '0': ".###./#..##/#.#.#/##..#/#...#/#...#/.###.",
    '1': "..#../.##../..#../..#../..#../..#../.###.",
    '2': ".###./#...#/....#/..##./.#.../#..../#####",
    '3': "#####/...#./..#../...#./....#/#...#/.###.",
    '4': "...#./..##./.#.#./#..#./#####/...#./...#.",
    '5': "#####/#..../####./....#/....#/#...#/.###.",
    '6': "..##./.#.../#..../####./#...#/#...#/.###.",
    '7': "#####/....#/..#../..#../.#.../.#.../.#...",
    '8': ".###./#...#/#...#/.###./#...#/#...#/.###.",
    '9': ".###./#...#/#...#/.####/....#/..#../.##..",
    ':': "...../..#../..#../...../..#../..#../.....",
    ';': "...../..#../..#../...../..#../..#../.#...",
    '.': "...../...../...../...../...../.##../.##..",
    ',': "...../...../...../...../.##../.##../.#...",
    "'": "..#../..#../.#.../...../...../...../.....",
    '!': "..#../..#../..#../..#../..#../...../..#..",
    '?': ".###./#...#/....#/..##./..#../...../..#..",
    '-': "...../...../...../#####/...../...../.....",
    '/': "....#/....#/..#../..#../.#.../#..../#....",
    '(': "...#./..#../.#.../.#.../.#.../..#../...#.",
    ')': ".#.../..#../...#./...#./...#./..#../.#...",
    '+': "...../..#../..#../#####/..#../..#../.....",
    '=': "...../...../#####/...../#####/...../.....",
    '@': ".###./#...#/#.###/#.#.#/#.###/#..../.####",
    ' ': "...../...../...../...../...../...../.....",
}


def text(s, x, y, scale, col, a=1.0, bold=False):
    """Draw bitmap text; returns width in design px."""
    cx = x
    for ch in s:
        glyph = FONT.get(ch, FONT['?']).split('/')
        for gy, row in enumerate(glyph):
            for gx, px in enumerate(row):
                if px == '#':
                    rect(cx + gx * scale, y + gy * scale, scale, scale, col, a)
                    if bold:
                        rect(cx + gx * scale + scale * 0.55, y + gy * scale,
                             scale, scale, col, a)
        cx += 6 * scale
    return cx - x - scale


def text_w(s, scale):
    return len(s) * 6 * scale - scale


# ---------------------------------------------------------------- palette
INK = C('#3a2418')        # warm dark outline
NIGHT0 = C('#232c52')
NIGHT1 = C('#10162e')
DESK = C('#4a2f22')
DESK_D = C('#382216')
BEZEL = C('#23262e')
SCREEN = C('#e8f1ff')
SCREEN_BAR = C('#b9cdf2')
MAIL_INK = C('#22304d')
MAIL_DIM = C('#7d8fb3')
GREEN = C('#1e9e57')
FUR = C('#f59a3c')
FUR_D = C('#d97a24')
FUR_DD = C('#b85c14')
CREAM = C('#fff1dc')
PINK = C('#ff9db4')
PINK_D = C('#f2738f')
EYE_G = C('#3fae5a')
WHITE = C('#ffffff')
KEY = C('#e8e4da')
KEY_D = C('#c9c2b2')
KB_BODY = C('#33363f')
GLOW = C('#ffe9a8')


def scene():
    # ---- night room, screen glow wash
    for yy in range(H):
        t = yy / H
        col = tuple(int(NIGHT0[i] * (1 - t) + NIGHT1[i] * t) for i in range(3))
        rect(0, yy, W, 1, col)
    ellipse(512, 300, 560, 330, C('#5a74c9'), 0.35)
    ellipse(512, 300, 430, 250, C('#8fb0ff'), 0.25)

    # ---- desk
    rect(0, 700, W, 324, DESK)
    rect(0, 700, W, 10, DESK_D)
    for i, yy in enumerate(range(760, 1024, 64)):
        rect(0, yy, W, 4, DESK_D, 0.5)

    # ---- monitor
    rrect(78, 46, 868, 500, 26, INK)
    rrect(86, 54, 852, 484, 20, BEZEL)
    rrect(106, 74, 812, 420, 10, SCREEN)
    # mail window header
    rrect(106, 74, 812, 52, 10, SCREEN_BAR)
    rect(106, 104, 812, 22, SCREEN_BAR)
    for i, c in enumerate(('#ff6b6b', '#ffd93d', '#6bcb77')):
        ellipse(140 + i * 40, 100, 11, 11, C(c))
    text("MAIL", 280, 86, 4, MAIL_INK, bold=True)
    # address lines -- the crime, big and legible
    text("To:", 140, 150, 6, MAIL_DIM, bold=True)
    text("BOSS", 272, 142, 9, C('#c92a2a'), bold=True)
    rect(140, 216, 740, 4, MAIL_DIM, 0.6)
    text("Subject: asdfghjkl;;;;", 140, 236, 5, MAIL_INK, bold=True)
    rect(140, 282, 740, 4, MAIL_DIM, 0.6)
    gib = ["asdfghjkl; qwertyuiop 1234567890",
           "zxcvbnm,. qqqwwww eeee rrrr tttt",
           "pppp;;;; llll kkkk jjjj hhhh gggg"]
    for i, line in enumerate(gib):
        text(line, 140, 302 + i * 44, 4, MAIL_DIM)
    # SENT stamp up by the address line, clear of the cat's head
    sx, sy = 606, 140
    rrect(sx, sy, 262, 72, 12, GREEN)
    rrect(sx + 6, sy + 6, 250, 60, 9, SCREEN)
    text("SENT!", sx + 36, sy + 13, 7, GREEN, bold=True)
    # monitor stand (mostly hidden behind cat/keyboard)
    poly([(462, 546), (562, 546), (592, 640), (432, 640)], BEZEL)
    rrect(402, 636, 220, 22, 10, BEZEL)

    # ---- keyboard: big trapezoid in the foreground
    kb = [(70, 728), (954, 728), (1024, 1024), (0, 1024)]
    outline_poly(kb, INK, KB_BODY, 1.012)
    rows = [("1234567890", 750), ("QWERTYUIOP", 816),
            ("ASDFGHJKL;", 882), ("ZXCVBNM,.", 948)]
    pressed = {'J', 'K', 'L'}
    for ri, (keys, ky) in enumerate(rows):
        spread = 1.0 + ri * 0.055
        kw = 76 * spread
        total = len(keys) * kw + (len(keys) - 1) * 10 * spread
        x = 512 - total / 2
        for k in keys:
            hot = k in pressed
            rrect(x, ky + (7 if hot else 0), kw, 52, 9, INK)
            rrect(x + 3, ky + 3 + (7 if hot else 0), kw - 6, 46, 7,
                  GLOW if hot else KEY)
            text(k, x + kw / 2 - 10, ky + 12 + (7 if hot else 0), 4,
                 C('#8a5a00') if hot else C('#5a5548'), bold=True)
            x += kw + 10 * spread

    # ---- tail curling in front of the keyboard's right corner
    capsule(742, 972, 872, 992, 33, INK)
    capsule(742, 972, 872, 992, 25, FUR)
    capsule(872, 992, 946, 936, 33, INK)
    capsule(872, 992, 946, 936, 25, FUR)
    capsule(896, 966, 918, 990, 9, FUR_D)
    ellipse(950, 928, 29, 33, INK)
    ellipse(950, 928, 22, 26, CREAM)

    # ---- cat body sitting on the keyboard
    outline_ellipse(512, 812, 240, 218, INK, FUR, 8)
    # haunches
    outline_ellipse(318, 918, 94, 84, INK, FUR, 7)
    outline_ellipse(706, 918, 94, 84, INK, FUR, 7)
    # belly
    ellipse(512, 852, 146, 158, CREAM)
    # body stripes
    for sx, sy, ang in [(292, 724, 0.5), (278, 800, 0.2), (732, 724, -0.5),
                        (746, 800, -0.2)]:
        capsule(sx, sy, sx + 44 * math.sin(ang), sy + 52, 11, FUR_D)

    # ---- right paw (viewer right) planted on the J/K/L keys
    capsule(692, 752, 778, 888, 58, INK)
    capsule(692, 752, 778, 888, 49, FUR)
    outline_ellipse(792, 908, 74, 45, INK, FUR, 7)
    for tx in (-40, 0, 40):                      # toe beans on the keys
        ellipse(792 + tx, 932, 15, 11, PINK)
    # letters kicked off the pressed keys
    for ch, lx, ly, sc in [('j', 884, 800, 6), ('k', 926, 856, 6),
                           (';', 664, 812, 6)]:
        text(ch, lx + 3, ly + 3, sc, INK, bold=True)
        text(ch, lx, ly, sc, C('#c92a2a'), bold=True)

    # ---- head: big, close-up, centre stage
    hx, hy, hr = 512, 538, 206
    # ears
    outline_poly([(hx - 182, hy - 118), (hx - 206, hy - 272),
                  (hx - 58, hy - 182)], INK, FUR, 1.05)
    outline_poly([(hx + 182, hy - 118), (hx + 206, hy - 272),
                  (hx + 58, hy - 182)], INK, FUR, 1.05)
    poly([(hx - 164, hy - 140), (hx - 180, hy - 236), (hx - 90, hy - 176)],
         PINK)
    poly([(hx + 164, hy - 140), (hx + 180, hy - 236), (hx + 90, hy - 176)],
         PINK)
    outline_ellipse(hx, hy, hr, hr * 0.94, INK, FUR, 8)
    # muzzle / cheeks cream
    ellipse(hx, hy + 96, 128, 92, CREAM)
    ellipse(hx - 138, hy + 62, 62, 52, CREAM, 0.85)
    ellipse(hx + 138, hy + 62, 62, 52, CREAM, 0.85)
    # forehead tabby stripes
    for dx in (-64, 0, 64):
        capsule(hx + dx, hy - 196, hx + dx * 0.8, hy - 128, 12, FUR_D)
    # cheek stripes
    capsule(hx - 210, hy + 6, hx - 152, hy + 22, 10, FUR_D)
    capsule(hx + 210, hy + 6, hx + 152, hy + 22, 10, FUR_D)

    # ---- the innocent denying face
    # raised worried brows, tilted up toward the middle
    capsule(hx - 150, hy - 108, hx - 58, hy - 132, 11, INK)
    capsule(hx + 150, hy - 108, hx + 58, hy - 132, 11, INK)
    # huge pleading eyes looking straight at the viewer
    for sgn in (-1, 1):
        ex = hx + sgn * 104
        outline_ellipse(ex, hy - 34, 56, 66, INK, WHITE, 6)
        ellipse(ex, hy - 26, 40, 50, EYE_G)
        ellipse(ex, hy - 22, 21, 34, C('#14240f'))
        ellipse(ex - 14, hy - 52, 13, 13, WHITE)
        ellipse(ex + 12, hy - 4, 7, 7, WHITE)
    # nose + tiny "o" mouth of pure innocence
    poly([(hx - 22, hy + 52), (hx + 22, hy + 52), (hx, hy + 76)], PINK_D)
    outline_ellipse(hx, hy + 118, 17, 21, INK, C('#7a3b2e'), 5)
    ellipse(hx, hy + 128, 9, 8, PINK)
    # blush
    ellipse(hx - 168, hy + 84, 34, 20, PINK, 0.55)
    ellipse(hx + 168, hy + 84, 34, 20, PINK, 0.55)
    # whiskers
    for sgn in (-1, 1):
        for i, dy in enumerate((-14, 8, 30)):
            capsule(hx + sgn * 92, hy + 74 + dy * 0.4,
                    hx + sgn * 268, hy + 44 + dy * 1.5, 4, WHITE, 0.9)

    # ---- raised paw (viewer left): the universal "wasn't me"
    capsule(330, 740, 238, 600, 60, INK)
    capsule(330, 740, 238, 600, 51, FUR)
    outline_ellipse(226, 562, 66, 76, INK, FUR, 7)
    # toe beans facing the camera
    ellipse(226, 586, 30, 26, PINK)
    for tx, ty in [(-42, 524), (-15, 508), (15, 508), (42, 524)]:
        ellipse(226 + tx, ty, 14, 18, PINK)

    # ---- speech bubble: the denial itself, clear of the head
    bx, by = 34, 318
    rrect(bx - 6, by - 6, 292, 92, 30, INK)
    rrect(bx, by, 280, 80, 26, WHITE)
    poly([(bx + 232, by + 66), (bx + 312, by + 118), (bx + 206, by + 80)],
         INK)
    poly([(bx + 230, by + 62), (bx + 300, by + 108), (bx + 206, by + 76)],
         WHITE)
    text("wasn't me.", bx + 22, by + 22, 4, INK, bold=True)


# ---------------------------------------------------------------- output
def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            i = ((2 * y) * CW + 2 * x) * 3
            j = (y * W + x) * 3
            for ch in range(3):
                out[j + ch] = (buf[i + ch] + buf[i + 3 + ch] +
                               buf[i + CW * 3 + ch] +
                               buf[i + CW * 3 + 3 + ch]) // 4
    return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack('>I', len(data)) + tag + data
        return c + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)

    png = (b'\x89PNG\r\n\x1a\n' +
           chunk(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0)) +
           chunk(b'IDAT', zlib.compress(bytes(raw), 9)) +
           chunk(b'IEND', b''))
    with open(path, 'wb') as f:
        f.write(png)
    return len(png)


def main():
    scene()
    rgb = downsample()
    out = os.environ.get('ENTRY_OUT', '/output/entry.png')
    os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
    n = write_png(out, rgb)
    print(f'wrote {out}: {W}x{H}, {n} bytes')


if __name__ == '__main__':
    main()
