"""Geometrik, süsleme ve ince çizgi dövme tasarımlarını çizer (SVG) -> verilen klasöre.

    python3 tools/tattoo-designs/draw.py <çıktı klasörü>     # PNG'ye build.mjs çevirir
"""
import math
import os
import random
import sys

INK = '#111'
S = 1200
C = S / 2


def P(r, a, cx=C, cy=C):
    a = math.radians(a - 90)
    return cx + r * math.cos(a), cy + r * math.sin(a)


def f(*v):
    return ' '.join(f'{x:.1f}' for x in v)


def line(a, b, w=4):
    return f'<path d="M{f(*a)}L{f(*b)}" stroke-width="{w}"/>'


def circ(r, w=4, cx=C, cy=C, fill='none', dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ''
    return f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" stroke-width="{w}" fill="{fill}"{d}/>'


def dot(p, r):
    return f'<circle cx="{p[0]:.1f}" cy="{p[1]:.1f}" r="{r:.1f}" fill="{INK}" stroke="none"/>'


def petal(r0, r1, half, a, tip=.0, belly=.5, w=4, fill='none', cx=C, cy=C):
    """r0'dan r1'e yaprak; half: en geniş yerdeki açı."""
    p0, p1 = P(r0, a, cx, cy), P(r1, a, cx, cy)
    rb = r0 + (r1 - r0) * belly
    l1, l2 = P(r0 + (r1 - r0) * .18, a - half, cx, cy), P(rb + (r1 - rb) * .45, a - half * 1.05, cx, cy)
    q1, q2 = P(r0 + (r1 - r0) * .18, a + half, cx, cy), P(rb + (r1 - rb) * .45, a + half * 1.05, cx, cy)
    return f'<path d="M{f(*p0)}C{f(*l1, *l2, *p1)}C{f(*q2, *q1, *p0)}Z" stroke-width="{w}" fill="{fill}"/>'


def ring(n, fn, off=0):
    return ''.join(fn(i * 360 / n + off, i) for i in range(n))


def stipple(inside, density, n, rnd, box=(0, 0, S, S), r=(1.6, 3.2)):
    """Nokta tekniği: density(x,y) 0..1 olasılıkla nokta; aralarında en az mesafe."""
    out, cell, G = [], 7, {}
    for _ in range(n):
        x, y = rnd.uniform(box[0], box[2]), rnd.uniform(box[1], box[3])
        if not inside(x, y):
            continue
        d = density(x, y)
        if rnd.random() > d:
            continue
        k = (int(x / cell), int(y / cell))
        if k in G:
            continue
        G[k] = 1
        out.append(dot((x, y), r[0] + (r[1] - r[0]) * d))
    return ''.join(out)


def star(cx, cy, r, w=0, k=.16, n=4, rot=0):
    pts = []
    for i in range(n * 2):
        pts.append(P(r if i % 2 == 0 else r * k, rot + i * 180 / n, cx, cy))
    return f'<path d="M{"L".join(f(*p) for p in pts)}Z" fill="{INK}" stroke="none"/>'


def leaf(x, y, a, L, wd, vein=True, fill='none', w=4):
    """a yönüne (derece, 0=yukarı) uzanan yaprak."""
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    T = lambda u, v: (x + u * c + v * s, y + u * s - v * c)
    d = f'M{f(x, y)}C{f(*T(-wd, L * .28), *T(-wd * .75, L * .72), *T(0, L))}C{f(*T(wd * .75, L * .72), *T(wd, L * .28), x, y)}Z'
    o = f'<path d="{d}" stroke-width="{w}" fill="{fill}"/>'
    if vein:
        o += line((x, y), T(0, L * .82), w * .6)
        for t in (.25, .42, .58):
            for q in (-1, 1):
                o += line(T(0, L * t), T(q * wd * .5 * (1 - t * .55), L * (t + .16)), w * .45)
    return o


def path(pts, w=4, close=False, fill='none'):
    """Catmull-Rom yumuşak eğri."""
    n = len(pts)
    g = (lambda i: pts[i % n]) if close else (lambda i: pts[max(0, min(n - 1, i))])
    d = 'M' + f(*pts[0])
    for i in range(n if close else n - 1):
        p0, p1, p2, p3 = g(i - 1), g(i), g(i + 1), g(i + 2)
        d += 'C' + f(p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6,
                     p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6, *p2)
    return f'<path d="{d}{"Z" if close else ""}" stroke-width="{w}" fill="{fill}"/>'


def taper(pts, w0, w1=1):
    """Ucu incelen fırça çizgisi."""
    L, R = [], []
    n = len(pts)
    for i, p in enumerate(pts):
        a, b = pts[max(0, i - 1)], pts[min(n - 1, i + 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        m = math.hypot(dx, dy) or 1
        t = i / (n - 1)
        w = w0 + (w1 - w0) * t
        L.append((p[0] - dy / m * w / 2, p[1] + dx / m * w / 2)); R.append((p[0] + dy / m * w / 2, p[1] - dx / m * w / 2))
    return f'<path d="M{"L".join(f(*p) for p in L + R[::-1])}Z" fill="{INK}" stroke="none"/>'


# ------------------------------------------------------------------ tasarımlar
def mandala_lotus():
    o = dot((C, C), 14) + circ(30, 4)
    o += ring(8, lambda a, i: petal(30, 120, 24, a, w=4) + petal(40, 96, 13, a, w=0, fill=INK))
    o += circ(128, 3) + ring(32, lambda a, i: dot(P(142, a), 4.5)) + circ(156, 3)
    o += ring(16, lambda a, i: petal(156, 262, 11, a, w=4) + petal(168, 236, 6, a, w=2.5) + line(P(172, a), P(222, a), 2.5))
    o += ring(16, lambda a, i: petal(200, 300, 6, a, w=0, fill=INK), 11.25)
    o += circ(306, 6) + circ(318, 2.5)
    o += ring(16, lambda a, i: petal(318, 452, 11.2, a, belly=.55, w=5) + petal(330, 428, 7.6, a, w=2.5) +
              ''.join(line(P(346 + k * 12, a - 3.6 + k * .42), P(346 + k * 12, a + 3.6 - k * .42), 2.4) for k in range(7)))
    o += ring(16, lambda a, i: petal(392, 508, 4.6, a, w=4) + dot(P(526, a), 7) + dot(P(545, a), 4.5) + dot(P(559, a), 3), 11.25)
    o += ring(16, lambda a, i: dot(P(470, a), 6) + dot(P(486, a), 4) + dot(P(498, a), 2.6))
    return o


def mandala_dot():
    rnd = random.Random(3)
    o = star(C, C, 70, n=8, k=.45) + circ(84, 4)
    o += ring(12, lambda a, i: petal(84, 214, 15, a, w=4.5) + petal(96, 188, 9, a, w=2.5) + dot(P(130, a), 6))
    o += circ(222, 2.5) + circ(232, 5)
    o += ring(24, lambda a, i: f'<path d="M{f(*P(232, a - 7.5))}Q{f(*P(300, a), *P(232, a + 7.5))}" stroke-width="4"/>' + dot(P(250, a), 5))
    o += circ(282, 2.5)
    o += ring(12, lambda a, i: petal(282, 520, 15.5, a, belly=.42, w=6) + petal(300, 470, 10, a, belly=.42, w=3) + petal(316, 410, 5, a, w=0, fill=INK))
    o += ring(12, lambda a, i: petal(330, 470, 7, a, w=4) + star(*P(505, a), 22), 15)

    def dens(x, y):
        r = math.hypot(x - C, y - C)
        a = (math.degrees(math.atan2(y - C, x - C)) + 90 + 15) % 30 - 15
        if r < 420 or abs(a) > 10 * (1 - (r - 420) / 110):
            return 0
        return max(0, .9 - (r - 420) / 110)
    o += stipple(lambda x, y: True, dens, 60000, rnd)

    def dens2(x, y):
        r = math.hypot(x - C, y - C)
        return .8 * (1 - (r - 84) / 60) if 90 < r < 144 else 0
    return o + stipple(lambda x, y: True, dens2, 30000, rnd, r=(1.4, 2.6))


def flower_of_life():
    R = 118
    ctr = [(q, r) for q in range(-2, 3) for r in range(-2, 3) if abs(q + r) <= 2]
    o = ''
    for q, r in ctr:
        o += circ(R, 3.6, C + R * (q + r / 2) * 1.0, C + R * r * math.sqrt(3) / 2)
    o += circ(R * 3 + 6, 7) + circ(R * 3 + 24, 3)
    o += ring(72, lambda a, i: line(P(R * 3 + 24, a), P(R * 3 + (46 if i % 6 == 0 else 36), a), 3))
    o += ring(12, lambda a, i: petal(R * 3 + 52, R * 3 + 128, 6, a, w=3.6) + dot(P(R * 3 + 146, a), 6) + dot(P(R * 3 + 164, a), 3.6))
    o += ring(12, lambda a, i: star(*P(R * 3 + 84, a), 17), 15)
    return o


def compass():
    o = circ(330, 6) + circ(312, 2.5) + circ(250, 2.5) + circ(238, 5)
    o += ring(72, lambda a, i: line(P(312, a), P(296 if i % 2 else 284, a), 5 if i % 6 == 0 else 2.6))
    o += ring(24, lambda a, i: dot(P(266, a), 5 if i % 3 else 0))

    def point(a, L, b, w):
        t, l, r_, z = P(L, a), P(b, a - 45), P(b, a + 45), (C, C)
        g = f'<path d="M{f(*z)}L{f(*l)}L{f(*t)}Z" fill="#fff" fill-opacity="0" stroke-width="{w}"/>'
        g += f'<path d="M{f(*z)}L{f(*r_)}L{f(*t)}Z" fill="{INK}" stroke-width="{w}"/>'
        for k in range(1, 9):  # açık yüzde tarama
            s = k / 9
            q = (l[0] + (t[0] - l[0]) * s, l[1] + (t[1] - l[1]) * s)
            m = (t[0] * s, t[1] * s)
            g += line(q, (z[0] + (t[0] - z[0]) * min(1, s * .9 + .1), z[1] + (t[1] - z[1]) * min(1, s * .9 + .1)), 1.8)
        return g
    o += ring(4, lambda a, i: point(a, 300, 52, 3), 45)
    clear = ring(4, lambda a, i: f'<path d="M{f(C, C)}L{f(*P(78, a - 45))}L{f(*P(520, a))}L{f(*P(78, a + 45))}Z" fill="#000" stroke="#000" stroke-width="16"/>')
    o = f'<mask id="m"><rect width="{S}" height="{S}" fill="#fff"/>{clear}</mask><g mask="url(#m)">{o}</g>'
    o += ring(4, lambda a, i: point(a, 520, 78, 4))
    o += ring(4, lambda a, i: dot(P(544, a), 8) + dot(P(566, a), 5) + dot(P(582, a), 3))
    o += ring(4, lambda a, i: petal(338, 420, 7, a, w=4) + petal(338, 392, 13, a - 9, w=3) + petal(338, 392, 13, a + 9, w=3) + dot(P(440, a), 6) + dot(P(456, a), 3.5), 45)
    return o


def moon_phases():
    rnd = random.Random(5)
    o = ''
    xs = [(-440, 46, -.75), (-290, 66, -.1), (0, 150, 0), (290, 66, .1), (440, 46, .75)]
    for dx, R, ph in xs:
        cx, cy = C + dx, C - 60
        if dx == 0:
            o += circ(R, 5, cx, cy) + circ(R + 16, 2.4, cx, cy)
            o += stipple(lambda x, y: math.hypot(x - cx, y - cy) < R - 5,
                         lambda x, y: max(0, min(1, (math.hypot(x - cx + 60, y - cy + 55) - 70) / 170)) ** 1.5, 40000, rnd,
                         (cx - R, cy - R, cx + R, cy + R), (1.4, 3))
            for a, b, c in ((-40, -50, 26), (35, 20, 36), (-55, 45, 18), (50, -70, 14), (0, 95, 16)):
                o += circ(c, 2.6, cx + a, cy + b)
        else:
            o += circ(R, 4, cx, cy)
            s = 1 if dx < 0 else -1
            k = R * (.45 if abs(dx) == 440 else -.05)
            o += f'<path d="M{f(cx, cy - R)}A{R} {R} 0 0 {1 if s < 0 else 0} {f(cx, cy + R)}A{f(abs(k) + 1, R)} 0 0 {(0 if s < 0 else 1) if k > 0 else (1 if s < 0 else 0)} {f(cx, cy - R)}Z" fill="{INK}" stroke="none"/>'
    cy = C - 60
    o += ring(24, lambda a, i: line(P(182, a, C, cy), P(222 if i % 2 else 252, a, C, cy), 3.4) if abs(((a + 90) % 180) - 90) < 62 else '')
    for i, L in enumerate((250, 215, 180)):
        o += ''.join(path([(C + q * L * t, cy + 262 + i * 34 + 34 * math.sin(t * math.pi) * (1 - i * .15)) for t in [k / 10 for k in range(11)]], 3) for q in (-1, 1)) if i == 0 else ''
    o += ''.join(line((C + dx, cy + 292 if dx else cy + 262), (C + dx, cy + 292 + L), 2.6) + star(C + dx, cy + 292 + L + 24, 24) for dx, L in ((-160, 40), (-80, 95), (0, 150), (80, 95), (160, 40)))
    o += star(C - 365, cy - 120, 24) + star(C + 365, cy - 120, 24) + star(C, cy - 300, 30)
    o += ''.join(dot((C + x, cy + y), 4) for x, y in ((-300, -150), (300, -150), (-420, -90), (420, -90), (-80, -290), (80, -290)))
    return o


def unalome():
    pts = []
    for i in range(260):  # sarmal
        t = i / 259
        a = t * 3.1 * 2 * math.pi
        r = 12 + 118 * t
        pts.append((C + r * math.sin(a), 690 - r * math.cos(a)))
    o = path(pts[::4], 7)
    x, y = pts[-4]
    z = [(x, y)]
    amp, yy = 92, 545
    for k in range(5):
        z += [(C + amp * (1 if k % 2 else -1), yy), (C + amp * .2 * (1 if k % 2 else -1), yy - 26)]
        amp *= .68; yy -= 46
    z += [(C, yy + 10), (C, yy - 60)]
    o += path(z, 7)
    o += dot((C, yy - 88), 9) + dot((C, yy - 114), 6.5) + dot((C, yy - 134), 4.5)
    cy = 1000
    for a, L, w in ((-74, 210, 40), (74, 210, 40), (-48, 225, 52), (48, 225, 52), (-23, 232, 56), (23, 232, 56), (0, 236, 60)):
        o += f'<g>{leaf(C, cy, a, L, w, False, w=5)}{leaf(C, cy, a, L * .74, w * .55, False, w=2.4)}</g>'
    o += path([(C - 250, cy + 14), (C - 120, cy + 44), (C, cy + 30), (C + 120, cy + 44), (C + 250, cy + 14)], 5)
    o += ''.join(dot((C + q * d, cy + 80 - d * .05), 6 - d / 60) for d in (0, 40, 80, 120, 160) for q in ((-1, 1) if d else (1,)))
    return o


def mountain():
    rnd = random.Random(11)
    R, cx, cy = 430, C, C
    o = circ(R, 7) + circ(R + 18, 2.4)
    top = [(170, 760), (300, 600), (352, 640), (470, 400), (520, 455), (600, 300), (668, 420), (712, 390), (820, 590), (868, 560), (1030, 760)]
    inside = lambda x, y: math.hypot(x - cx, y - cy) < R - 4

    def ridge(x):
        for a, b in zip(top, top[1:]):
            if a[0] <= x <= b[0]:
                return a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0])
        return 760
    clip = f'<clipPath id="c"><circle cx="{cx}" cy="{cy}" r="{R - 3}"/></clipPath>'
    g = f'<path d="M{"L".join(f(*p) for p in top)}" stroke-width="7" stroke-linejoin="round"/>'
    for px, py, L, sp in ((600, 300, 420, 1), (470, 400, 330, 1), (820, 590, 150, 1), (300, 600, 140, 1), (712, 390, 330, 1)):
        q = [(px, py)]
        for k in range(1, 9):
            q.append((px + (14 if k % 2 else -8) + k * 3 * sp, py + L * k / 9))
        g += f'<path d="M{"L".join(f(*p) for p in q)}" stroke-width="3.4"/>'
        for k in range(3, 40):  # gölgeli yamaç taraması
            t = k / 40
            y0 = py + L * t
            x0 = px + 26 * t + 6
            ln = (18 + 120 * t) * rnd.uniform(.55, 1)
            if ridge(min(1029, x0 + ln)) < y0 + ln * .75:
                g += line((x0, y0), (x0 + ln, y0 + ln * .78), 2.4)
    for i in range(64):  # çam ormanı
        x = 165 + i * 14 + rnd.uniform(-5, 5)
        h = rnd.uniform(70, 150) * (1.15 - .45 * math.sin((x - 170) / 860 * math.pi))
        b = 800 + rnd.uniform(-8, 14)
        d = f'M{f(x, b - h)}'
        n = 7
        for q in (1, -1):
            for k in (range(1, n + 1) if q > 0 else range(n, 0, -1)):
                w = h * .21 * k / n
                yk = b - h + h * k / n
                d += (f'L{f(x + q * w, yk)}L{f(x + q * w * .45, yk - 3)}' if q > 0 else f'L{f(x + q * w * .45, yk - 3)}L{f(x + q * w, yk)}')
        g += f'<path d="{d}Z" fill="{INK}" stroke="none"/>'
    g += f'<path d="M150 796H1050V840Q600 800 150 840Z" fill="{INK}" stroke="none"/>'
    for i in range(9):  # göl
        y = 862 + i * 18
        w = 300 - i * 26
        for a, b in ((-w, -w * .25), (-w * .1, w * .5), (w * .62, w)):
            g += line((C + a + rnd.uniform(-20, 20), y), (C + b + rnd.uniform(-20, 20), y), 3)
    g += circ(58, 5, 790, 300)
    g += stipple(lambda x, y: inside(x, y) and y < ridge(x) - 14 and math.hypot(x - 790, y - 300) > 66,
                 lambda x, y: max(0, (math.hypot(x - cx, y - cy) - 250) / 200) ** 2, 26000, rnd, r=(1.4, 2.8))
    return clip + o + f'<g clip-path="url(#c)">{g}</g>' + ring(4, lambda a, i: dot(P(R + 44, a), 7) + dot(P(R + 64, a), 4.5) + dot(P(R + 80, a), 3))


def band():
    """Kol bandı: yan yana sürebilen geometrik şerit."""
    o = ''
    x0, x1 = 20, 1180
    for y, w in ((420, 12), (442, 4), (758, 4), (780, 12)):
        o += line((x0, y), (x1, y), w)
    n = 10
    d = (x1 - x0) / n
    for i in range(n):
        x = x0 + d * (i + .5)
        for k, w in ((1, 5), (.66, 3)):
            o += f'<path d="M{f(x, 600 - 112 * k)}L{f(x + d / 2 * k, 600)}L{f(x, 600 + 112 * k)}L{f(x - d / 2 * k, 600)}Z" stroke-width="{w}"/>'
        o += f'<path d="M{f(x, 600 - 42)}L{f(x + 21, 600)}L{f(x, 642)}L{f(x - 21, 600)}Z" fill="{INK}" stroke="none"/>'
    for i in range(n + 1):
        x = x0 + d * i
        for q in (-1, 1):
            l, r = max(x0, x - d * .4), min(x1, x + d * .4)
            o += f'<path d="M{f(l, 600 + q * 128)}L{f(r, 600 + q * 128)}L{f(x, 600 + q * 34)}Z" fill="{INK}" stroke="none"/>'
    for i in range(int((x1 - x0) / 14.5) + 1):
        for y in (464, 736):
            o += ''
        o += dot((x0 + i * 14.5, 402), 3.2) + dot((x0 + i * 14.5, 798), 3.2)
    for i in range(20):
        x = x0 + (x1 - x0) / 20 * (i + .5)
        for q, y in ((-1, 392), (1, 808)):
            o += f'<path d="M{f(x - 27, y)}L{f(x, y + q * 42)}L{f(x + 27, y)}" stroke-width="4"/>' + dot((x, y + q * 14), 4)
    return o


def olive():
    rnd = random.Random(4)
    stem = [(300 + 620 * t + 40 * math.sin(t * 3), 1080 - 960 * t + 90 * math.sin(t * math.pi)) for t in [i / 24 for i in range(25)]]
    o = taper(stem, 11, 3)
    for i in range(2, 24):
        a, b = stem[i - 1], stem[min(24, i + 1)]
        dirn = math.degrees(math.atan2(b[0] - a[0], -(b[1] - a[1])))
        t = i / 24
        for q in (-1, 1):
            if (i + (q > 0)) % 2:
                o += leaf(*stem[i], dirn + q * (50 - 18 * t + rnd.uniform(-7, 7)), (205 - 85 * t) * rnd.uniform(.88, 1.05), 27 - 8 * t, False, w=4)
                L = (205 - 85 * t) * .8
                an = math.radians(dirn + q * (50 - 18 * t))
                o += line(stem[i], (stem[i][0] + L * math.sin(an), stem[i][1] - L * math.cos(an)), 2)
    o += leaf(*stem[24], 24, 120, 17, True, w=4)
    for i, q in ((5, 1), (9, -1), (12, 1), (16, -1)):
        x, y = stem[i]
        ex, ey = x + q * 52, y + 62
        o += path([(x, y), (x + q * 30, y + 22), (ex, ey)], 3.4)
        o += f'<g transform="rotate({-q * 22} {f(ex, ey + 32)})"><ellipse cx="{ex:.1f}" cy="{ey + 32:.1f}" rx="24" ry="35" fill="{INK}" stroke="none"/><path d="M{f(ex - 11, ey + 14)}q-5 14 0 30" stroke="#fff" stroke-width="5" class="cut"/></g>'
    return o


def lavender():
    rnd = random.Random(8)
    o = ''
    for bx, tx, ty, cv in ((560, 330, 190, -40), (590, 600, 90, 10), (625, 860, 210, 50), (575, 470, 330, -20), (612, 742, 350, 25)):
        st = [(bx + (tx - bx) * t + cv * math.sin(t * math.pi), 1130 + (ty - 1130) * t) for t in [i / 30 for i in range(31)]]
        o += taper(st, 6, 3)
        for i in range(17, 31):
            x, y = st[i]
            a, b = st[i - 1], st[min(30, i + 1)]
            dr = math.degrees(math.atan2(b[0] - a[0], -(b[1] - a[1])))
            k = 1 - abs(i - 22) / 14
            for q in (-1, 0, 1):
                L = (30 + 26 * k) * rnd.uniform(.85, 1.1)
                o += leaf(x, y, dr + q * rnd.uniform(38, 58), L, 13, False, INK if (i + q) % 3 == 0 else 'none', 3)
        for i, q in ((6, -1), (9, 1)):
            o += leaf(*st[i], q * 28 + (tx - bx) * .06, 150, 13, False, w=3.2)
    o += path([(520, 900), (590, 925), (672, 896)], 5) + path([(520, 912), (590, 938), (672, 908)], 5)
    o += path([(590, 930), (520, 880), (470, 900), (500, 945), (590, 930), (660, 880), (716, 898), (684, 945), (590, 930)], 4.5)
    o += path([(588, 934), (555, 1000), (520, 1030)], 4.5) + path([(594, 934), (630, 1000), (672, 1024)], 4.5)
    return o


def wildflowers():
    rnd = random.Random(21)
    o = ''

    def bloom(x, y, R, n, tilt, sq=1.0, core=.24):
        g = ''
        for i in range(n):
            a = i * 360 / n
            g += petal(R * core, R * rnd.uniform(.94, 1.05), 180 / n * 1.02, a, belly=.6, w=3.6, cx=0, cy=0)
            for d in (-.35, 0, .35):
                g += line(P(R * (core + .06), a + d * 180 / n, 0, 0), P(R * (.62 - abs(d) * .3), a + d * 180 / n, 0, 0), 1.8)
        g += ''.join(dot(P(R * core * math.sqrt(k / 26), k * 137.5, 0, 0), 3.2) for k in range(26)) + circ(R * core, 3, 0, 0)
        return f'<g transform="translate({f(x, y)}) rotate({tilt}) scale(1 {sq})">{g}</g>'
    F = [(600, 215, 128, 13, 0, .92), (345, 350, 100, 8, -18, .8), (850, 370, 108, 11, 20, .82), (480, 520, 74, 6, -8, .9), (735, 570, 80, 9, 12, .86)]
    for x, y, R, n, t, sq in F:
        st = [(x + (600 - x) * u + (x - 600) * .22 * math.sin(u * math.pi), y + R * sq * .3 + (1130 - y) * u) for u in [i / 160 for i in range(161)]]
        st = [p for p in st if math.hypot(p[0] - x, (p[1] - y) / sq) > R * .97]
        o += taper(st[::-1], 6, 3.4) + bloom(x, y, R, n, t, sq)
    for x, y, a, L in ((560, 860, -48, 190), (640, 880, 46, 200), (590, 960, -66, 170), (612, 980, 62, 165), (520, 740, -58, 130), (700, 760, 52, 130)):
        o += leaf(x, y, a, L, 30, True, w=3.6)
    for bx, by, tx, ty in ((596, 1000, 210, 560), (606, 1000, 1000, 590)):
        st = [(bx + (tx - bx) * u ** 1.3, by + (ty - by) * u) for u in [i / 16 for i in range(17)]]
        o += taper(st, 4.5, 2.4)
        for i in range(6, 17):
            q = 1 if i % 2 else -1
            o += path([st[i], (st[i][0] + q * 14, st[i][1] - 24), (st[i][0] + q * 24, st[i][1] - 34)], 2.4) + dot((st[i][0] + q * 26, st[i][1] - 40), 8)
    return o


def sun():
    rnd = random.Random(2)
    o = circ(168, 6) + circ(188, 2.5)
    o += stipple(lambda x, y: math.hypot(x - C, y - C) < 162, lambda x, y: max(0, (math.hypot(x - C + 50, y - C + 50) - 60) / 170) ** 1.6, 30000, rnd, (420, 420, 780, 780), (1.4, 3.1))

    def straight(a, i):
        l, r, t = P(196, a - 9), P(196, a + 9), P(505, a)
        g = f'<path d="M{f(*l)}L{f(*t)}L{f(*r)}" stroke-width="5"/><path d="M{f(*P(196, a))}L{f(*t)}L{f(*r)}Z" fill="{INK}" stroke="none"/>'
        return g + dot(P(530, a), 6) + dot(P(550, a), 4)

    def wavy(a, i):
        L, R = [], []
        for k in range(13):
            u = k / 12
            m = a + 5.5 * math.sin(u * 2 * math.pi) * (1 - u * .3)
            w = 7.5 * (1 - u) ** .9
            L.append(P(196 + 232 * u, m - w)); R.append(P(196 + 232 * u, m + w))
        return path(L + R[::-1][1:], 4.5) + path([P(206 + 170 * k / 8, a + 5.5 * math.sin((10 + 170 * k / 8) / 232 * 2 * math.pi)) for k in range(9)], 2.4)
    return o + ring(8, straight) + ring(8, wavy, 22.5) + ring(16, lambda a, i: line(P(212, a), P(268, a), 3), 11.25)


def arrow():
    o = line((C, 330), (C, 905), 7)
    o += f'<path d="M{C} 90L{C + 62} 262L{C} 226L{C - 62} 262Z" stroke-width="6"/><path d="M{C} 90L{C + 62} 262L{C} 226Z" fill="{INK}" stroke="none"/>'
    o += line((C, 226), (C, 330), 7) + ''.join(line((C - 13, y), (C + 13, y - 8), 5) for y in range(270, 326, 11))
    for q in (-1, 1):
        o += path([(C, 860), (C + q * 74, 920), (C + q * 78, 1010), (C + q * 70, 1110)], 5) + path([(C + q * 70, 1110), (C + q * 30, 1070), (C, 1050)], 5)
        o += ''.join(line((C, 880 + k * 13), (C + q * (30 + min(k, 5) * 7.5), 905 + k * 14.2), 3) for k in range(14))
    o += line((C, 860), (C, 1060), 6)
    for k in (.5, .75, 1):
        o += f'<path d="M{C} {600 - 118 * k}L{C + 118 * k} 600L{C} {600 + 118 * k}L{C - 118 * k} 600Z" stroke-width="{5 if k == 1 else 3}"/>'
    o += star(C, 600, 48, k=.3)
    for q in (-1, 1):
        o += dot((C + q * 142, 600), 7) + dot((C + q * 162, 600), 5) + dot((C + q * 178, 600), 3)
        o += leaf(C, 452, q * 58, 118, 19, True, w=4) + leaf(C, 760, q * 58, 118, 19, True, w=4) + leaf(C, 420, q * 40, 82, 14, False, INK, 3) + leaf(C, 806, q * 40, 82, 14, False, INK, 3)
    return o


def eye():
    """Işınlı göz / nazar."""
    rnd = random.Random(9)
    top = [(190, 600), (330, 470), (600, 395), (870, 470), (1010, 600)]
    bot = [(1010, 600), (870, 715), (600, 775), (330, 715), (190, 600)]
    o = path(top, 8) + path(bot, 6) + path([(230, 545), (350, 432), (600, 350), (850, 432), (970, 545)], 4)
    o += f'<clipPath id="e"><path d="M190 600C240 545 330 470 600 395C870 470 960 545 1010 600C960 660 870 715 600 775C330 715 240 660 190 600Z"/></clipPath>'
    g = circ(168, 6, C, 584) + circ(150, 2.4, C, 584) + circ(66, 0, C, 584, INK)
    g += ring(60, lambda a, i: line(P(74, a, C, 584), P(rnd.uniform(108, 146), a, C, 584), 3.2)) + ring(60, lambda a, i: line(P(148, a, C, 584), P(rnd.uniform(118, 136), a, C, 584), 2.4), 3)
    o += f'<g clip-path="url(#e)">{g}</g><circle cx="{C + 24}" cy="560" r="17" fill="#fff" stroke="none" class="cut"/>'
    o += ring(25, lambda a, i: '')
    for i in range(-8, 9):
        a = i * 9.4
        r0 = 330 - abs(i) * 1.5
        x0, y0 = P(1, a, 0, 0)
        e0 = (C + x0 * (300 + abs(i) * 11), 640 + y0 * (318 - abs(i) * 6))
        L = 150 if i % 2 == 0 else 92
        e1 = (e0[0] + x0 * L, e0[1] + y0 * L)
        o += taper([e0, e1], 13 if i % 2 == 0 else 7, 1.5) + (dot((e1[0] + x0 * 20, e1[1] + y0 * 20), 5) if i % 2 == 0 else '')
    for i, L in ((-3, 60), (-2, 100), (-1, 140), (0, 190), (1, 140), (2, 100), (3, 60)):
        x = C + i * 82
        y = 800 - abs(i) * 14
        o += line((x, y), (x, y + L), 3) + f'<path d="M{x} {y + L}q-19 34 0 50q19 -16 0 -50Z" fill="{INK}" stroke="none"/>'
    return o


def geo_rose():
    """Üstten görünen ince çizgi gül + yapraklar."""
    o = ''
    cx, cy = C, 520
    for a in (-128, -92, 92, 128, 180, -160, 158):
        x, y = P(235, a, cx, cy)
        o += leaf(x, y, a, 235 if abs(a) < 150 else 260, 62, True, w=5)
    cut = f'<circle cx="{cx}" cy="{cy}" r="262" fill="#000"/>'
    o = f'<mask id="r"><rect width="{S}" height="{S}" fill="#fff"/>{cut}</mask><g mask="url(#r)">{o}</g>'
    for R, n, off, w in ((300, 5, 0, 6), (236, 5, 36, 5.5), (176, 5, 8, 5), (122, 4, 40, 4.6), (76, 3, 10, 4.2)):
        for i in range(n):
            a = i * 360 / n + off
            h = 180 / n * 1.16
            pts = [P(R * k, a + d * h, cx, cy) for d, k in ((-1, .74), (-.82, .93), (-.45, 1.0), (-.12, .985), (0, 1.045), (.12, .985), (.45, 1.0), (.82, .93), (1, .74))]
            o += path(pts, w)
            o += path([P(R * k, a + d * h, cx, cy) for d, k in ((-.72, .87), (-.4, .93), (0, .955), (.4, .93), (.62, .885))], 2)
            for j in range(11):
                d = -.72 + j * .144
                L = .10 + .12 * abs(math.sin(j * 2.1 + i))
                o += line(P(R * .765, a + d * h, cx, cy), P(R * (.765 + L * .75), a + d * h * 1.02, cx, cy), 2)
    sp = [P(6 + 40 * t, t * 620, cx, cy) for t in [i / 22 for i in range(23)]]
    return o + path(sp, 4)


DESIGNS = {
    'mandala-lotus': mandala_lotus, 'mandala-nokta': mandala_dot, 'yasam-cicegi': flower_of_life, 'pusula-ruzgargulu': compass,
    'ay-evreleri': moon_phases, 'unalome-lotus': unalome, 'dag-orman': mountain, 'kol-bandi': band, 'zeytin-dali': olive,
    'lavanta': lavender, 'kir-cicekleri': wildflowers, 'gunes-isinli': sun, 'ok-bezemeli': arrow, 'isikli-goz': eye,
    'gul-cizgi': geo_rose,
}

if __name__ == '__main__':
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for n, fn in DESIGNS.items():
        body = fn()
        with open(os.path.join(out, n + '.svg'), 'w') as h:
            h.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {S} {S}" width="{S}" height="{S}"><g fill="none" stroke="{INK}" stroke-linecap="round" stroke-linejoin="round">{body}</g></svg>')
        print(n)
