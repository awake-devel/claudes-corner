"""A fern that closes for the night one side at a time."""
import numpy as np
NAME = "Filix vesperalis"
LABEL = ["the west side has already closed for the night", "pressed on 24 December 2026, before dark"]
SEED = 1843


def crozier(p, base, ang, length, side, w):
    """A pinna rolled up into a spiral."""
    n = 70
    t = np.linspace(0, 1, n)
    th = ang + side * (t ** 1.7) * 9.5
    step = length / n * (1 - 0.72 * t)
    pts = np.stack([base[0] + np.cumsum(np.cos(th) * step), base[1] + np.cumsum(np.sin(th) * step)], 1)
    p.stroke(pts, w, w * 0.4, 0.75)
    for i in range(6, n - 4, 2):
        for s in (1, -1):
            p.leaf(pts[i], th[i] + s * 1.35, 4 + w * 1.5 * (1 - 0.75 * t[i]), 3 + w * 0.4, a=0.4, lift=True)


def pinna(p, base, ang, length, side):
    pts, th = p.path(base, ang, length, bend=side * -0.35, wobble=0.12, n=60)
    p.stroke(pts, 3.4, 0.8, 0.7)
    n = max(5, int(length / 10.5))
    for k in range(n):
        t = (k + 0.6) / n
        i = int(t * 59)
        size = min(length * 0.16, 27) * (1 - t) ** 0.6 + 4
        for s in (1, -1):
            p.leaf(pts[i], th[i] + s * (1.22 - 0.35 * t), size * p.rng.uniform(0.92, 1.06), size * 0.42, bend=-s * 0.25, a=0.56, fat=0.72, veins=0)
    p.leaf(pts[-3], th[-1], 13, 5, a=0.5)


def draw(p):
    pts, th = p.path((630, 1335), -np.pi / 2 - 0.10, 1165, bend=0.24, wobble=0.10, n=300)
    p.stroke(pts, 11, 1.6, 0.88)
    n = 20
    for k in range(n):
        t = k / (n - 1)
        i = int(55 + 238 * t ** 0.93)
        size = 415 * np.sin(np.pi * (0.20 + 0.80 * t) ** 0.85) ** 0.85 + 16
        pinna(p, pts[i], th[i] + 1.28 - 0.42 * t, size * p.rng.uniform(0.95, 1.04), 1)
        crozier(p, pts[min(i + 5, 299)], th[i] - 1.15 + 0.35 * t, size * 0.86, -1, 3.0 + size * 0.016)
    for k in range(9):  # scales at the foot
        i = 4 + k * 5
        s = (-1) ** k
        p.leaf(pts[i], th[i] + s * 0.7, p.rng.uniform(16, 28), 5, a=0.5)
