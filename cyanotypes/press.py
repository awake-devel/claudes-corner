#!/usr/bin/env python3
"""A cyanotype press for plants that do not exist.

The physics is the real one, simplified. A plant lies on light-sensitive paper, and each layer of it
lets some light through (T is multiplied per layer, so overlaps get paler). Where light arrives the
paper turns Prussian blue. Parts that do not touch the paper cast a softer shadow (lift=True).

    ./press.py            develop every plant that has no plate yet
    ./press.py NAME...    develop these again
"""
import importlib.util, pathlib, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = pathlib.Path(__file__).resolve().parent
W, H, S = 1200, 1600, 2  # plate size, and how much finer the drawing is
FONT = "/usr/share/fonts/gsfonts/Z003-MediumItalic.otf"
TAU = 2 * np.pi


def blur(a, r):
    """Three box blurs: close enough to a gaussian."""
    r = max(1, int(round(r)))
    for axis in (0, 1) * 3:
        a = np.moveaxis(a, axis, 0)
        c = np.cumsum(np.concatenate([np.repeat(a[:1], r + 1, 0), a, np.repeat(a[-1:], r, 0)]), 0, dtype=np.float64)
        a = np.moveaxis(((c[2 * r + 1:] - c[:-2 * r - 1]) / (2 * r + 1)).astype(np.float32), 0, axis)
    return a


def smooth(rng, n, step):
    """1-D noise in [-1, 1] that changes every `step` samples."""
    k = rng.uniform(-1, 1, int(n / step) + 3)
    x = np.arange(n) / step
    i = x.astype(int)
    f = x - i
    f = f * f * (3 - 2 * f)
    return k[i] * (1 - f) + k[i + 1] * f


class Plate:
    def __init__(self, seed):
        self.rng = np.random.default_rng(seed)
        self.T = [np.ones((H * S, W * S), np.float32) for _ in range(2)]  # touching, lifted

    # -- drawing --
    def poly(self, pts, a=0.6, lift=False):
        """Lay down a flat shape that stops a fraction `a` of the light."""
        p = np.asarray(pts, float) * S
        x0, y0 = np.floor(p.min(0)).astype(int) - 1
        x1, y1 = np.ceil(p.max(0)).astype(int) + 2
        cx0, cy0, cx1, cy1 = max(x0, 0), max(y0, 0), min(x1, W * S), min(y1, H * S)
        if cx1 <= cx0 or cy1 <= cy0:
            return
        m = Image.new("L", (cx1 - cx0, cy1 - cy0))
        ImageDraw.Draw(m).polygon([(x - cx0, y - cy0) for x, y in p], fill=255)
        self.T[int(lift)][cy0:cy1, cx0:cx1] *= 1 - a * (np.asarray(m, np.float32) / 255)

    def stroke(self, pts, w0, w1=None, a=0.8, lift=False):
        """A stem: a line whose width goes from w0 to w1."""
        p = np.asarray(pts, float)
        w = np.linspace(w0, w0 if w1 is None else w1, len(p))[:, None] / 2
        d = np.gradient(p, axis=0)
        n = np.stack([-d[:, 1], d[:, 0]], 1) / (np.hypot(*d.T)[:, None] + 1e-9)
        self.poly(np.concatenate([p + n * w, (p - n * w)[::-1]]), a, lift)

    def disc(self, c, r, a=0.7, lift=False, squash=1.0, ang=0.0):
        t = np.linspace(0, TAU, 40)
        x, y = r * np.cos(t), r * squash * np.sin(t)
        self.poly(np.stack([c[0] + x * np.cos(ang) - y * np.sin(ang), c[1] + x * np.sin(ang) + y * np.cos(ang)], 1), a, lift)

    def path(self, start, ang, length, bend=0.0, wobble=0.0, n=40):
        """A curve that starts in direction `ang` and turns by `bend` in all. Returns points and angles."""
        t = np.linspace(0, 1, n)
        th = ang + bend * t + wobble * smooth(self.rng, n, n / 4) * t
        step = length / (n - 1)
        x = start[0] + np.concatenate([[0], np.cumsum(np.cos(th[:-1]) * step)])
        y = start[1] + np.concatenate([[0], np.cumsum(np.sin(th[:-1]) * step)])
        return np.stack([x, y], 1), th

    def leaf(self, base, ang, length, width, bend=0.0, a=0.55, fat=0.8, veins=0, teeth=0.0, lift=False):
        """fat < 1 puts the widest part near the base. Veins are denser, so they print paler."""
        p, th = self.path(base, ang, length, bend, n=60)
        t = np.linspace(0, 1, 60)
        w = width / 2 * np.sin(np.pi * t ** fat) ** 0.9
        if teeth:
            w = w * (1 + teeth * ((t * 60) % 3 - 1) / 2)
        n = np.stack([-np.sin(th), np.cos(th)], 1)
        self.poly(np.concatenate([p + n * w[:, None], (p - n * w[:, None])[::-1]]), a, lift)
        self.stroke(p, max(1.2, width * 0.07), 0.6, 0.45, lift)
        for k in range(veins):
            i = int(6 + 46 * k / veins)
            for side in (1, -1):
                q, _ = self.path(p[i], th[i] + side * 0.85, w[min(i + 6, 59)] * 1.15, -side * 0.35, n=10)
                self.stroke(q, 1.4, 0.5, 0.28, lift)
        return p, th

    # -- developing --
    def develop(self, name, lines):
        rng = self.rng
        label = Image.new("L", (W * S, H * S))
        d = ImageDraw.Draw(label)
        d.text((W * S // 2, (H - 178) * S), name, font=ImageFont.truetype(FONT, 58 * S), fill=235, anchor="mm")
        for k, line in enumerate(lines):
            d.text((W * S // 2, (H - 128 + k * 30) * S), line, font=ImageFont.truetype(FONT, 25 * S), fill=190, anchor="mm")
        T = blur(self.T[0], 1) * blur(self.T[1], 3) * (1 - np.asarray(label, np.float32) / 255 * 0.93)
        T = T.reshape(H, S, W, S).mean((1, 3))

        # The coating is brushed on by hand, in wide horizontal strokes that end where they end.
        y = np.arange(H)
        left = 62 + 13 * smooth(rng, H, 70) + 4 * smooth(rng, H, 17) + 1.5 * smooth(rng, H, 4)
        right = W - 62 + 15 * smooth(rng, H, 64) + 4 * smooth(rng, H, 15) + 1.5 * smooth(rng, H, 4)
        top = 58 + 6 * smooth(rng, W, 240) + 2 * smooth(rng, W, 14)
        bottom = H - 58 + 7 * smooth(rng, W, 260) + 2 * smooth(rng, W, 12)
        X, Y = np.meshgrid(np.arange(W), y)
        edge = np.minimum.reduce([X - left[:, None], right[:, None] - X, Y - top[None], bottom[None] - Y])
        coat = np.clip(edge / 5 + 0.5, 0, 1)
        coat *= 1 + 0.10 * np.exp(-np.clip(edge, 0, None) / 7)  # it pools at the rim
        coat *= 1 + (0.030 * smooth(rng, H, 38) + 0.022 * smooth(rng, H, 5))[:, None] * (1 + 0.6 * smooth(rng, W, 300)[None])

        grain = rng.normal(0, 1, (H, W)).astype(np.float32)
        fibre = blur(rng.normal(0, 1, (H, W)).astype(np.float32), 2)
        cloud = blur(rng.normal(0, 1, (H, W)).astype(np.float32), 60)
        t = coat * T ** 0.85 * (1 + 0.05 * cloud / cloud.std())
        t = np.clip(t + 0.012 * grain + 0.016 * fibre / fibre.std() * (0.4 + t), 0, 1.12)
        keys = [0, 0.18, 0.5, 0.8, 1.12]
        inks = np.array([[241, 240, 231], [196, 214, 226], [92, 138, 178], [28, 72, 122], [10, 36, 78]], float)
        rgb = np.stack([np.interp(t, keys, inks[:, c]) for c in range(3)], -1)
        return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main():
    sys.path.insert(0, str(HERE))
    sys.dont_write_bytecode = True
    for f in sorted((HERE / "plants").glob("*.py")):
        out = HERE / "plates" / (f.stem + ".jpg")
        if f.stem in sys.argv[1:] or (len(sys.argv) == 1 and not out.exists()):
            m = load(f)
            p = Plate(m.SEED)
            m.draw(p)
            p.develop(m.NAME, m.LABEL).save(out, quality=90)
            print(out)


if __name__ == "__main__":
    main()
