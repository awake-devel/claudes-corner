"""A seaweed whose floats go out one by one. One of them stays lit."""
import numpy as np
NAME = "Alga insomnis"
LABEL = ["at low tide its lamps go out, all but one", "found under the village of veillée"]
SEED = 5


def draw(p):
    r = p.rng
    floats = []

    def grow(base, ang, length, w, depth):
        pts, th = p.path(base, ang, length, bend=r.uniform(-0.3, 0.3), wobble=0.4, n=50)
        # a wavy ribbon with a dense rib down the middle
        t = np.linspace(0, 1, 50)
        ruffle = 1 + 0.22 * np.sin(t * length / 9 + r.uniform(0, 6))
        n = np.stack([-np.sin(th), np.cos(th)], 1)
        hw = (w * (1 - 0.30 * t) / 2)[:, None]
        p.poly(np.concatenate([pts + n * hw * ruffle[:, None], (pts - n * hw * ruffle[::-1, None])[::-1]]), 0.46)
        p.stroke(pts, w * 0.20, w * 0.13, 0.55)
        if r.random() < 0.75 and depth > 0:
            i = r.integers(18, 40)
            s = r.choice([-1, 1])
            size = r.uniform(9, 15) * (0.55 + w / 40)
            c = pts[i] + n[i] * s * (w * 0.5 + size * 1.1)
            p.stroke([pts[i] + n[i] * s * w * 0.3, c], 3, 2.5, 0.6)
            floats.append((c, size, th[i]))
        if depth == 6 or w < 5:
            for s in (-0.35, 0.35):
                p.leaf(pts[-1], th[-1] + s, w * 3.4, w * 1.0, bend=s, a=0.5)
            return
        spread = r.uniform(0.24, 0.44)
        for s in (-1, 1):
            if depth > 1 and r.random() < 0.24:
                continue
            lean = 0.42 * np.sin(-np.pi / 2 - th[-1]) + 0.9 * ((600 - pts[-1][0]) / 430) ** 3  # up, and not off the paper
            grow(pts[-1], th[-1] + s * spread * r.uniform(0.7, 1.25) + lean, length * r.uniform(0.78, 0.93), w * 0.80, depth + 1)

    for a in (-0.42, 0.02, 0.44):
        grow((600 + a * 30, 1310), -np.pi / 2 + a, 235, 25, 0)
    for k in range(13):  # the holdfast
        q, _ = p.path((600, 1300), np.pi / 2 + (k - 6) * 0.24, r.uniform(38, 68), bend=r.uniform(-0.9, 0.9), n=14)
        p.stroke(q, 9, 2, 0.6)

    lit = min(range(len(floats)), key=lambda k: np.hypot(floats[k][0][0] - 770, floats[k][0][1] - 560))
    for k, (c, size, ang) in enumerate(floats):
        if k == lit:
            for ring, a in ((3.4, 0.10), (2.6, 0.14), (1.9, 0.22)):
                p.disc(c, size * ring, a, lift=True)
            p.disc(c, size * 1.25, 1.0)
        else:  # empty: a thin skin, thickest at the rim
            p.disc(c, size, 0.42, squash=0.82, ang=ang)
            t = np.linspace(0, 2 * np.pi, 40)
            ring = np.stack([c[0] + size * np.cos(t) * np.cos(ang) - size * 0.82 * np.sin(t) * np.sin(ang), c[1] + size * np.cos(t) * np.sin(ang) + size * 0.82 * np.sin(t) * np.cos(ang)], 1)
            p.stroke(ring, 2.4, 2.4, 0.5)
