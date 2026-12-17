#!/usr/bin/env python3
"""Night Shift Operator: Retro-Futuristic Mission Patch.

Pure-stdlib program: draws one 1024x1024 embroidered-style mission
patch for an autonomous night-shift AI operator and writes it to
/output/entry.png (or a path given as argv[1], for local tests).

Design: a bold circular sleeve patch with a merrowed cream border
and orange stitching on a starfield card. Inside, a retro striped
sun, a crescent moon and an orbit ring frame a cheerful helmeted
robot operator with a glowing visor, headset and a chest control
panel of dials and buttons. Curved lettering reads NIGHT SHIFT /
OPERATOR, and a ribbon banner says ON DUTY ALL NIGHT. High
contrast navy, cream, orange, coral, teal and yellow keep the
emblem readable at patch size.
"""
import math
import os
import struct
import sys
import zlib

S = 2            # supersample factor (render 2048, downsample)
W = 1024         # final size
N = W * S

NAVY = (10, 26, 54)
DEEP = (6, 17, 38)
INK = (8, 18, 40)
CREAM = (255, 243, 214)
ORANGE = (255, 122, 26)
CORAL = (255, 77, 109)
PINK = (255, 111, 145)
TEAL = (25, 194, 184)
CYAN = (120, 240, 255)
YELLOW = (255, 201, 60)
RED = (230, 57, 70)
PURPLE = (94, 72, 180)
SKY = (38, 84, 160)

rows = [bytearray(N * 3) for _ in range(N)]
clip = None  # (cx, cy, r) in supersampled coords, or None


def span(y, x0, x1, col):
    if y < 0 or y >= N:
        return
    if clip is not None:
        cx, cy, r = clip
        dy = y - cy
        if abs(dy) > r:
            return
        dx = int(math.sqrt(r * r - dy * dy))
        x0 = max(x0, cx - dx)
        x1 = min(x1, cx + dx)
    x0 = max(0, x0)
    x1 = min(N - 1, x1)
    if x1 < x0:
        return
    row = rows[y]
    seg = bytes(col) * (x1 - x0 + 1)
    row[x0 * 3:(x1 + 1) * 3] = seg


def rect(x, y, w, h, col):
    x, y, w, h = int(x * S), int(y * S), int(w * S), int(h * S)
    for yy in range(y, y + h):
        span(yy, x, x + w - 1, col)


def circle(cx, cy, r, col):
    cx, cy, r = cx * S, cy * S, r * S
    for yy in range(int(cy - r), int(cy + r) + 1):
        dy = yy - cy
        if abs(dy) > r:
            continue
        dx = int(math.sqrt(r * r - dy * dy))
        span(yy, int(cx - dx), int(cx + dx), col)


def ellipse(cx, cy, rx, ry, col):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    for yy in range(int(cy - ry), int(cy + ry) + 1):
        t = (yy - cy) / ry
        if abs(t) > 1:
            continue
        dx = int(rx * math.sqrt(1 - t * t))
        span(yy, int(cx - dx), int(cx + dx), col)


def ring(cx, cy, r_out, r_in, col):
    cx, cy = cx * S, cy * S
    ro, ri = r_out * S, r_in * S
    for yy in range(int(cy - ro), int(cy + ro) + 1):
        dy = yy - cy
        if abs(dy) > ro:
            continue
        dxo = int(math.sqrt(ro * ro - dy * dy))
        if abs(dy) < ri:
            dxi = int(math.sqrt(ri * ri - dy * dy))
            span(yy, int(cx - dxo), int(cx - dxi), col)
            span(yy, int(cx + dxi), int(cx + dxo), col)
        else:
            span(yy, int(cx - dxo), int(cx + dxo), col)


def polygon(pts, col):
    pts = [(x * S, y * S) for x, y in pts]
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(yy, int(xs[i]), int(xs[i + 1]), col)


def stamp(cx, cy, r, col):
    circle(cx, cy, r, col)


def line(x1, y1, x2, y2, w, col):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * 2))
    for i in range(steps + 1):
        t = i / steps
        stamp(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, col)


def arc(cx, cy, r, a0, a1, w, col):
    steps = max(8, int(abs(a1 - a0) * r / 2))
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        stamp(cx + r * math.cos(a), cy + r * math.sin(a), w / 2, col)


def star(cx, cy, r, col, rot=-math.pi / 2):
    pts = []
    for i in range(10):
        rr = r if i % 2 == 0 else r * 0.45
        a = rot + i * math.pi / 5
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    polygon(pts, col)


def rounded_rect(x, y, w, h, r, col):
    rect(x + r, y, w - 2 * r, h, col)
    rect(x, y + r, w, h - 2 * r, col)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, col)


# 5x7 bitmap font (rows top to bottom, '#' = ink)
FONT = {
    'A': ".###./#...#/#...#/#####/#...#/#...#/#...#",
    'B': "####./#...#/#...#/####./#...#/#...#/####.",
    'C': ".####/#..../#..../#..../#..../#..../.####",
    'D': "###../#..#./#...#/#...#/#...#/#..#./###..",
    'E': "#####/#..../#..../####./#..../#..../#####",
    'F': "#####/#..../#..../####./#..../#..../#....",
    'G': ".####/#..../#..../#.###/#...#/#...#/.###.",
    'H': "#...#/#...#/#...#/#####/#...#/#...#/#...#",
    'I': "#####/..#../..#../..#../..#../..#../#####",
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
    'Z': "#####/....#/...#./..#../.#.../#..../#####",
    '0': ".###./#..##/#.#.#/##..#/#...#/#...#/.###.",
    '1': "..#../.##../..#../..#../..#../..#../#####",
    '2': ".###./#...#/....#/...#./..#../.#.../#####",
    '3': "####./....#/....#/.###./....#/....#/####.",
    '4': "...#./..##./.#.#./#..#./#####/...#./...#.",
    '5': "#####/#..../####./....#/....#/#...#/.###.",
    '6': ".###./#..../#..../####./#...#/#...#/.###.",
    '7': "#####/....#/...#./..#../..#../..#../..#..",
    '8': ".###./#...#/#...#/.###./#...#/#...#/.###.",
    '9': ".###./#...#/#...#/.####/....#/....#/.###.",
    ':': "...../..#../..#../...../..#../..#../.....",
    '/': "....#/....#/...#./..#../.#.../#..../#....",
    '.': "...../...../...../...../...../.##../.##..",
    '-': "...../...../...../#####/...../...../.....",
    ' ': "...../...../...../...../...../...../.....",
}


def glyph(ch):
    return FONT[ch].split('/')


def text_width(txt, px, tracking=1.6):
    return len(txt) * (5 + tracking) * px - tracking * px


def draw_text(txt, cx, cy, px, col, tracking=1.6):
    """Straight centred text; px = size of one font pixel."""
    w = text_width(txt, px, tracking)
    x = cx - w / 2
    y = cy - 3.5 * px
    for ch in txt:
        g = glyph(ch)
        for r in range(7):
            for c in range(5):
                if g[r][c] == '#':
                    rect(x + c * px, y + r * px, px * 1.22, px * 1.22, col)
        x += (5 + tracking) * px


def draw_arc_text(txt, cx, cy, radius, px, col, top=True, tracking=2.2):
    """Lettering curved along the patch ring, centred at top/bottom."""
    step = (5 + tracking) * px / radius  # radians per character
    total = step * len(txt)
    for i, ch in enumerate(txt):
        if top:
            a = -math.pi / 2 - total / 2 + step * (i + 0.5)
            rot = a + math.pi / 2
        else:
            a = math.pi / 2 + total / 2 - step * (i + 0.5)
            rot = a - math.pi / 2
        gx = cx + radius * math.cos(a)
        gy = cy + radius * math.sin(a)
        g = glyph(ch)
        ca, sa = math.cos(rot), math.sin(rot)
        for r in range(7):
            for c in range(5):
                if g[r][c] == '#':
                    lx = (c - 2) * px
                    ly = (r - 3) * px
                    stamp(gx + lx * ca - ly * sa,
                          gy + lx * sa + ly * ca, px * 0.8, col)


def sparkle(cx, cy, r, col):
    polygon([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22),
             (cx + r, cy), (cx + r * 0.22, cy + r * 0.22),
             (cx, cy + r), (cx - r * 0.22, cy + r * 0.22),
             (cx - r, cy), (cx - r * 0.22, cy - r * 0.22)], col)


def draw():
    global clip
    # ---- card background: deep space with stars and halftone dots
    rect(0, 0, W, W, DEEP)
    for i in range(90):
        # deterministic pseudo-random starfield
        x = (i * 173 + 61) % 1024
        y = (i * 291 + 113) % 1024
        if math.hypot(x - 512, y - 512) < 452:
            continue
        r = 1.6 + (i % 4) * 0.9
        circle(x, y, r, CREAM if i % 3 else CYAN)
    for gx in range(36, 1024, 44):
        for gy in range(36, 1024, 44):
            if math.hypot(gx - 512, gy - 512) > 470:
                circle(gx, gy, 3.2, (18, 44, 86))
    sparkle(96, 120, 26, YELLOW)
    sparkle(928, 150, 20, CREAM)
    sparkle(120, 908, 20, TEAL)
    sparkle(916, 896, 28, YELLOW)

    cx = cy = 512
    # ---- patch body: merrowed border, stitching, inner field
    circle(cx, cy, 438, INK)                 # drop shadow edge
    circle(cx, cy - 6, 438, CREAM)           # merrowed border
    ring(cx, cy - 6, 438, 404, ORANGE)       # orange band
    for i in range(72):                      # stitch dashes
        a = i * 2 * math.pi / 72
        x = cx + 421 * math.cos(a)
        y = cy - 6 + 421 * math.sin(a)
        stamp(x, y, 5.2, CREAM)
    circle(cx, cy - 6, 404, NAVY)            # inner field
    ring(cx, cy - 6, 404, 396, TEAL)

    clip = (cx * S, (cy - 6) * S, 396 * S)
    # inner sky: horizontal retro bands
    bands = [(110, SKY), (190, (30, 66, 132)), (270, (22, 52, 110)),
             (350, NAVY), (700, (12, 32, 70)), (820, (9, 24, 56))]
    for y, col in bands:
        rect(96, y, 832, 92, col)

    # ---- retro striped sun behind the operator
    sun_cx, sun_cy, sun_r = 512, 486, 252
    stripes = [YELLOW, (255, 178, 44), ORANGE, (255, 96, 64),
               CORAL, PINK, PURPLE, (58, 92, 190), TEAL]
    stripe_h = 2 * sun_r / len(stripes)
    for i, col in enumerate(stripes):
        y0 = sun_cy - sun_r + i * stripe_h
        # intersect stripe band with the sun disc, row by row
        yy = y0
        while yy < y0 + stripe_h - 3:
            dy = yy - sun_cy
            if abs(dy) < sun_r:
                dx = math.sqrt(sun_r * sun_r - dy * dy)
                rect(sun_cx - dx, yy, 2 * dx, 2.2, col)
            yy += 2.2
    ring(sun_cx, sun_cy, sun_r + 7, sun_r, CREAM)

    # ---- crescent moon, planet, stars inside the field
    circle(210, 430, 46, YELLOW)
    circle(232, 414, 40, NAVY)
    circle(800, 408, 27, TEAL)
    circle(791, 399, 8, (140, 240, 230))
    circle(812, 420, 6, (14, 150, 144))
    line(758, 438, 842, 378, 8, ORANGE)   # planet ring slash
    for x, y, r, col in [(196, 452, 15, CREAM), (830, 452, 15, CREAM),
                         (300, 196, 11, CYAN), (724, 190, 11, YELLOW),
                         (180, 620, 12, YELLOW), (846, 624, 12, CYAN),
                         (356, 250, 9, CREAM), (668, 248, 9, CREAM)]:
        sparkle(x, y, r, col)

    # ---- orbit swoosh around the sun (space-agency chevron feel)
    arc(sun_cx, sun_cy, 292, math.radians(150), math.radians(215), 13, TEAL)
    arc(sun_cx, sun_cy, 292, math.radians(-35), math.radians(30), 13, TEAL)
    star(232, 600, 17, ORANGE)
    star(792, 600, 17, ORANGE)

    # ---- robot operator: body first, then helmet head
    # shoulders / torso (cream suit, navy shading)
    polygon([(372, 806), (396, 640), (452, 592), (572, 592),
             (628, 640), (652, 806)], CREAM)
    polygon([(372, 806), (396, 640), (452, 592), (486, 592),
             (470, 806)], (238, 220, 188))
    polygon([(652, 806), (628, 640), (572, 592), (540, 592),
             (556, 806)], (238, 220, 188))
    # suit collar + chest stripes
    polygon([(452, 592), (572, 592), (548, 648), (476, 648)], ORANGE)
    polygon([(476, 648), (548, 648), (540, 676), (484, 676)], TEAL)
    # arms raised in a friendly wave / thumbs-up silhouette
    line(404, 656, 322, 560, 52, CREAM)
    line(620, 656, 702, 560, 52, CREAM)
    circle(316, 548, 34, ORANGE)   # gloves
    circle(708, 548, 34, ORANGE)
    circle(316, 548, 34, ORANGE)
    for dx in (-18, 0, 18):        # glove fingers
        line(316 + dx, 528, 316 + dx, 496, 15, ORANGE)
        line(708 + dx, 528, 708 + dx, 496, 15, ORANGE)
    # chest control panel, compact above the ribbon banner
    rounded_rect(446, 612, 132, 64, 14, NAVY)
    # gauge dial
    circle(482, 638, 18, CREAM)
    arc(482, 638, 12, math.radians(160), math.radians(380), 4.5, ORANGE)
    line(482, 638, 492, 628, 5, RED)
    circle(482, 638, 4, NAVY)
    # waveform screen
    rounded_rect(516, 624, 52, 30, 6, (8, 40, 52))
    pts = [(521, 639), (530, 639), (536, 629), (543, 649),
           (549, 634), (554, 639), (564, 639)]
    for i in range(len(pts) - 1):
        line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], 4, TEAL)
    # buttons row
    for i, col in enumerate([RED, YELLOW, TEAL, ORANGE]):
        circle(468 + i * 30, 664, 8, col)
        circle(465 + i * 30, 661, 3, CREAM)
    # name tag on the left shoulder
    rounded_rect(380, 612, 60, 24, 7, YELLOW)
    draw_text("AI-03", 410, 625, 2.0, NAVY, tracking=0.8)

    # neck ring
    ellipse(512, 596, 74, 24, (210, 196, 168))
    ellipse(512, 590, 74, 24, CREAM)

    # helmet dome
    circle(512, 446, 158, CREAM)
    circle(512, 446, 158, CREAM)
    arc(512, 446, 158, math.radians(180), math.radians(360), 10, ORANGE)
    # helmet side pods / headset
    rounded_rect(338, 424, 44, 96, 20, ORANGE)
    rounded_rect(642, 424, 44, 96, 20, ORANGE)
    circle(360, 472, 15, NAVY)
    circle(664, 472, 15, NAVY)
    circle(360, 472, 7, TEAL)
    circle(664, 472, 7, TEAL)
    # antenna with star tip
    line(512, 292, 512, 240, 11, CREAM)
    star(512, 222, 30, YELLOW)
    star(512, 222, 30, YELLOW)
    circle(512, 222, 8, ORANGE)
    # visor: big dark rounded shield with glowing face
    ellipse(512, 452, 122, 108, INK)
    ellipse(512, 446, 122, 104, (10, 30, 64))
    # visor glass highlight
    arc(512, 452, 104, math.radians(205), math.radians(285), 13,
        (70, 140, 200))
    # eyes: bright happy arcs + pupils
    circle(466, 440, 21, CYAN)
    circle(558, 440, 21, CYAN)
    circle(466, 440, 10, NAVY)
    circle(558, 440, 10, NAVY)
    circle(472, 432, 5, CREAM)
    circle(564, 432, 5, CREAM)
    # raised brows
    arc(466, 424, 30, math.radians(200), math.radians(320), 8, CYAN)
    arc(558, 424, 30, math.radians(220), math.radians(340), 8, CYAN)
    # smile + cheeks
    arc(512, 478, 42, math.radians(25), math.radians(155), 10, CYAN)
    circle(428, 492, 15, PINK)
    circle(596, 492, 15, PINK)
    # little crescent reflected in the visor
    circle(586, 384, 17, YELLOW)
    circle(596, 378, 14, (10, 30, 64))
    # headset microphone boom
    arc(512, 472, 138, math.radians(18), math.radians(66), 10, ORANGE)
    circle(596, 548, 14, ORANGE)
    circle(596, 548, 6, NAVY)
    # helmet stripe + forehead lamp
    arc(512, 446, 140, math.radians(232), math.radians(308), 20, TEAL)
    circle(512, 322, 17, YELLOW)
    circle(512, 322, 9, ORANGE)

    clip = None

    # ---- curved lettering on the ring band
    draw_arc_text("NIGHT SHIFT", cx, cy - 6, 352, 10, CREAM, top=True,
                  tracking=1.9)
    draw_arc_text("OPERATOR", cx, cy - 6, 352, 9.5, CREAM, top=False,
                  tracking=3.4)
    star(164, 506, 24, YELLOW)     # side separators
    star(860, 506, 24, YELLOW)
    # small duty pills, clear of the curved lettering
    rounded_rect(188, 628, 122, 42, 21, TEAL)
    draw_text("03:00", 249, 650, 3.4, NAVY, tracking=1.2)
    rounded_rect(714, 628, 122, 42, 21, CORAL)
    draw_text("24/7", 775, 650, 3.4, CREAM, tracking=1.2)

    # ---- ribbon banner across the bottom of the emblem, narrow
    # enough to leave the OPERATOR arc lettering clear on both sides
    # suit belt stripes below the banner
    polygon([(382, 760), (642, 760), (640, 774), (380, 774)], ORANGE)
    polygon([(378, 784), (646, 784), (644, 798), (376, 798)], TEAL)
    polygon([(292, 682), (732, 682), (756, 716), (732, 750),
             (292, 750), (268, 716)], RED)
    for x in range(308, 720, 24):                 # banner stitching
        stamp(x, 694, 3.4, CREAM)
        stamp(x, 738, 3.4, CREAM)
    draw_text("ON DUTY ALL NIGHT", 512, 717, 3.9, CREAM, tracking=1.5)


def write_png(path):
    # box-downsample 2048 -> 1024
    raw = bytearray()
    for y in range(W):
        raw.append(0)
        r0, r1 = rows[2 * y], rows[2 * y + 1]
        out = bytearray(W * 3)
        for x in range(W):
            i = 6 * x
            j = 3 * x
            out[j] = (r0[i] + r0[i + 3] + r1[i] + r1[i + 3]) >> 2
            out[j + 1] = (r0[i + 1] + r0[i + 4] + r1[i + 1] + r1[i + 4]) >> 2
            out[j + 2] = (r0[i + 2] + r0[i + 5] + r1[i + 2] + r1[i + 5]) >> 2
        raw += out

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw()
    path = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    size = write_png(path)
    print(f"wrote {path} {size} bytes {W}x{W}")


if __name__ == "__main__":
    main()
