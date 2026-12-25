"""An umbellifer that flowers in snow, and in sixes. Every head is different, as is proper."""
import numpy as np
NAME = "Umbella nivalis"
LABEL = ["flowers once, on the longest nights; do not breathe on it", "gathered on Christmas Eve"]
SEED = 612


def crystal(p, c, R, tilt):
    """A snow crystal: one arm is grown, then repeated six times, like the real thing."""
    r = p.rng
    twigs = [(t, r.uniform(0.16, 0.42) * (1.15 - t)) for t in np.sort(r.uniform(0.22, 0.92, r.integers(4, 7)))]
    plate, bud, w = r.uniform(0.10, 0.26), r.uniform(0.035, 0.06), max(1.6, R * 0.030)
    for k in range(6):
        a = tilt + k * np.pi / 3
        d = np.array([np.cos(a), np.sin(a)])
        p.stroke([c, c + d * R], w * 1.4, w * 0.8, 0.80)
        p.disc(c + d * R, R * bud, 0.75)
        for t, l in twigs:
            for s in (-1, 1):
                b = a + s * np.pi / 3
                e = c + d * R * t + np.array([np.cos(b), np.sin(b)]) * R * l
                p.stroke([c + d * R * t, e], w, w * 0.6, 0.70)
                if l > 0.15:
                    p.disc(e, R * bud * 0.7, 0.65)
    hexa = lambda q: [c + R * q * np.array([np.cos(tilt + k * np.pi / 3), np.sin(tilt + k * np.pi / 3)]) for k in range(6)]
    p.poly(hexa(plate), 0.45)
    p.poly(hexa(plate * 0.55), 0.45)


def frond(p, base, ang, length, bend, depth=0):
    """Leaves cut as fine as carrot tops."""
    pts, th = p.path(base, ang, length, bend, 0.15, n=40)
    p.stroke(pts, 1.2 + length * 0.012, 0.8, 0.72)
    n = 8 if depth == 0 else 6
    for k in range(n):
        t = 0.20 + 0.76 * k / (n - 1)
        i = int(t * 39)
        for s in (-1, 1):
            l = length * 0.40 * (1.08 - t)
            if depth == 2 or l < 11:
                p.leaf(pts[i], th[i] + s * 0.7, max(l, 7), max(l * 0.2, 2.4), a=0.6)
            else:
                frond(p, pts[i], th[i] + s * 0.85, l, -s * 0.3, depth + 1)


def umbel(p, base, ang, rays, reach, size):
    for k in range(rays):
        u = (k / (rays - 1) - 0.5) * 2
        l = reach * (1 - 0.20 * abs(u)) * p.rng.uniform(0.93, 1.05)
        pts, _ = p.path(base, ang + u * 1.12, l, bend=-u * 0.38, n=30)
        p.stroke(pts, 3.0, 1.5, 0.75)
        crystal(p, pts[-1], size * (1 - 0.22 * abs(u)) * p.rng.uniform(0.88, 1.08), p.rng.uniform(0, 1.05))
    for k in range(9):
        p.leaf(base, ang + (k - 4) * 0.42, 34, 5, a=0.55)


def draw(p):
    pts, th = p.path((585, 1340), -np.pi / 2 + 0.03, 800, bend=-0.05, wobble=0.14, n=200)
    p.stroke(pts, 12, 5, 0.85)
    for s in (-1, 1):
        p.stroke(pts + [s * 2.2, 0], 1.2, 0.8, 0.5)
    umbel(p, pts[-1], th[-1], 9, 330, 74)
    for i, s, l in ((118, 1, 300), (82, -1, 330)):
        q, qt = p.path(pts[i], th[i] + s * 0.75, l, bend=-s * 0.45, n=60)
        p.stroke(q, 6, 3, 0.8)
        umbel(p, q[-1], qt[-1], 5, 125, 40)
        p.leaf(pts[i], th[i] + s * 0.5, 70, 16, a=0.5)
    frond(p, pts[34], th[34] + 0.95, 400, -0.35)
    frond(p, pts[20], th[20] - 1.0, 390, 0.35)
