"""A bindweed that was posted in a letter, still damp. One sprig grows in one panel of the folded sheet; the folds do the rest:
it printed itself through all six layers, fainter and softer the further it had to go."""
import numpy as np
from press import blur, smooth, H, W, S
NAME = "Convolvulus epistolaris"
LABEL = ["posted as a single sprig; it went on growing in the envelope", "unfolded on Christmas morning"]
SEED = 2512
X, Y0, Y1 = 600, 505, 935          # the creases: one upright, two level


def spline(pts, n=160):
    """A smooth curve through the points, and its direction."""
    p = np.asarray(pts, float)
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(q) - 2):
        t = np.linspace(0, 1, n // (len(p) - 1), endpoint=False)[:, None]
        a, b, c, d = q[i - 1:i + 3]
        out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    c = np.vstack(out + [p[-1:]])
    d = np.gradient(c, axis=0)
    return c, np.arctan2(d[:, 1], d[:, 0])


def place(shape, c, ang, size):
    s = np.asarray(shape, float) * size
    return np.stack([c[0] + s[:, 0] * np.cos(ang) - s[:, 1] * np.sin(ang), c[1] + s[:, 0] * np.sin(ang) + s[:, 1] * np.cos(ang)], 1)


def heart(p, c, ang, size):
    """The arrow-shaped leaf of a bindweed."""
    q, th = p.path(c, ang, size * .45, p.rng.uniform(-.5, .5), n=12)
    p.stroke(q, 2.6, 1.8, .7)
    half = [(0, 0), (-.16, .10), (-.30, .30), (-.24, .40), (-.02, .40), (.22, .33), (.48, .22), (.74, .10), (1, 0)]
    edge, _ = spline(half, 64)
    shape = np.vstack([edge, (edge * [1, -1])[::-1]])
    p.poly(place(shape, q[-1], th[-1], size), .5)
    p.stroke(place([(0, 0), (.95, 0)], q[-1], th[-1], size), 2, .6, .45)
    for k, (x, r) in enumerate(((.02, 2.3), (.08, 1.15), (.26, .75), (.45, .6))):
        for s in (-1, 1):
            l = (.40, .34, .30, .20)[k]
            p.stroke(place([(x, 0), (x + np.cos(r) * l, s * np.sin(r) * l)], q[-1], th[-1], size), 1.4, .5, .3)


def flower(p, c, R, tilt):
    """Open, seen from the front: a trumpet that was pleated like a letter, and still shows it."""
    t = np.linspace(0, 2 * np.pi, 120)
    r = R * (1 + .045 * np.cos(5 * (t - tilt)) + .012 * np.sin(11 * t))
    p.poly(np.stack([c[0] + r * np.cos(t), c[1] + r * np.sin(t)], 1), .42)
    for k in range(5):
        a = tilt + k * 2 * np.pi / 5
        p.poly(place([(.1, 0), (.55, .10), (1.03, 0), (.55, -.10)], c, a, R), .5)
        for s in (-1, 1):
            p.stroke(place([(.2, s * .05), (.93, s * .30)], c, a, R), 1.2, .5, .25)
    p.disc(c, R * .2, .6)


def bud(p, c, ang, size):
    q, th = p.path(c, ang, size * .8, .3, n=12)
    p.stroke(q, 2.4, 1.8, .7)
    p.leaf(q[-1], th[-1], size, size * .30, a=.62, fat=.75)
    for s in (-1, 1):
        p.leaf(q[-1], th[-1] + s * .35, size * .38, size * .14, a=.5)
    for k in range(4):                                                          # the twist
        p.stroke(place([(.2 + k * .17, -.12 + k * .02), (.32 + k * .17, .12 - k * .02)], q[-1], th[-1], size), 1.3, .7, .35)


def tendril(p, c, ang, length, turn):
    t = np.linspace(0, 1, 120)
    th = ang + turn * t ** 2.2
    step = length / 119 * (1 - .55 * t)
    p.stroke(np.stack([c[0] + np.cumsum(np.cos(th) * step), c[1] + np.cumsum(np.sin(th) * step)], 1), 2.4, 1, .7)


def draw(p):
    # -- the sprig, in the middle panel on the left. The vines leave through the creases.
    a, ath = spline([(118, 890), (150, 790), (232, 712), (300, 640), (400, 610), (505, 628), (612, 600)], 300)
    b, bth = spline([(300, 640), (268, 580), (300, 535), (290, 492)], 120)
    c, cth = spline([(150, 790), (235, 800), (322, 838), (420, 822), (478, 862), (470, 945)], 220)
    for q, w0, w1 in ((a, 7, 4), (b, 4, 3), (c, 5, 3.4)):
        p.stroke(q, w0, w1, .84)
    p.disc(a[0], 4.6, .6, squash=.5)                                            # where it was cut
    for q, th, at in ((a, ath, ((.13, -1, 60), (.30, -1, 74), (.42, 1, 66), (.72, -1, 72), (.86, 1, 70))),
                      (c, cth, ((.30, -1, 58), (.46, 1, 60), (.70, -1, 62), (.86, 1, 52))), (b, bth, ((.16, -1, 46),))):
        for t, side, size in at:
            i = int(t * (len(q) - 1))
            heart(p, q[i], th[i] + side * p.rng.uniform(.85, 1.15), size)
    for (x, y), R, (i, q) in (((468, 712), 52, (int(.62 * len(a)), a)), ((158, 640), 46, (int(.40 * len(a)), a)), ((362, 902), 0, (0, c))):
        if R:
            stalk, _ = spline([q[i], (np.array(q[i]) + (x, y)) / 2 + (12, 6), (x, y)], 30)
            p.stroke(stalk, 3, 2.4, .75)
            flower(p, (x, y), R, p.rng.uniform(0, 1.2))
    bud(p, a[int(.55 * len(a))], ath[int(.55 * len(a))] - 1.0, 44)
    bud(p, c[int(.60 * len(c))], cth[int(.60 * len(c))] + 1.2, 36)
    tendril(p, a[int(.93 * len(a))], ath[int(.93 * len(a))] - 1.1, 120, -9)
    tendril(p, b[int(.70 * len(b))], bth[int(.70 * len(b))] + 1.3, 130, 10)
    tendril(p, c[int(.12 * len(c))], cth[int(.12 * len(c))] + 1.0, 110, 9)

    # -- the letter is folded in three, then in two, and opened again
    x, y0, y1 = X * S, Y0 * S, Y1 * S
    one = p.T[0]
    panel = one[y0:y1, :x].copy()
    one[:] = 1
    up, down = panel[::-1], panel[::-1]
    for depth, part, top in ((0, panel, y0), (1, up, y0 - panel.shape[0]), (2, down, y1)):
        for d, half, left in ((depth, part, 0), (5 - depth, part[:, ::-1], x)):
            soft = blur(half, .6 + 1.3 * d) if d else half                       # each sheet of paper scatters the light
            lo = max(top, 0)
            view = one[lo:top + half.shape[0], left:left + half.shape[1]]
            view[:] = (soft ** (.86 ** d))[lo - top:, :]

    # -- the creases: the coating cracked, more where two folds cross
    r = p.rng
    for upright, at in ((True, x), (False, y0), (False, y1)):
        n = (H if upright else W) * S
        jog = at + (1.6 * smooth(r, n, 90) + .8 * smooth(r, n, 9)) * S / 2
        wear = np.clip(.42 + .30 * smooth(r, n, 60) + .45 * smooth(r, n, 6), 0, 1)
        for z in ((y0, y1) if upright else (x,)):
            wear = np.maximum(wear, np.exp(-np.abs(np.arange(n) - z) / 16))
        for k in range(-6, 7):
            i = (jog + k).astype(int)
            m = 1 - wear * .62 * np.exp(-(k / 2.6) ** 2)
            if upright:
                one[np.arange(n), i] *= m
            else:
                one[i, np.arange(n)] *= m
