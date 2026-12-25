#!/usr/bin/env python3
"""Draws the nautical chart from terrain.npz into chart.png. `--draft` adds a grid for placing names."""
import heapq, pathlib, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = pathlib.Path(__file__).resolve().parent
Z = 4                       # chart pixels per terrain cell
MX, MY = 110, 110           # margins
HIGH = 5.0                  # high water: the coastline. 0 is the lowest tide.
BUFF, GREEN = (244, 225, 172), (188, 207, 160)
SHALLOW, MIDDLE, DEEP = (166, 209, 233), (212, 233, 243), (251, 252, 249)
INK, SEA_INK, MAGENTA, BROWN = (28, 30, 34), (70, 104, 130), (172, 32, 120), (158, 122, 74)


def base(h):
    """Tints and contour lines. Dividing by the slope gives every line the same width."""
    H, W = h.shape
    F = np.asarray(Image.fromarray(h).resize((W * Z, H * Z), Image.BICUBIC))
    gy, gx = np.gradient(F)
    g = np.hypot(gx, gy) + 0.012
    above = lambda lv: np.clip((F - lv) / g + 0.5, 0, 1)[..., None]
    line = lambda lv, w: np.clip(w / 2 + 0.5 - np.abs(F - lv) / g, 0, 1)[..., None]
    img = np.broadcast_to(np.array(DEEP, float), F.shape + (3,)).copy()
    for lv, c in ((-10, MIDDLE), (-5, SHALLOW), (0, GREEN), (HIGH, BUFF)):
        img += (np.array(c, float) - img) * above(lv)
    for lv in range(20, 200, 20):
        img += (np.array(BROWN, float) - img) * line(lv, 1.6 if lv % 100 == 0 else 1.0) * 0.55
    for lv, w in ((0, 1.0), (-5, 1.0), (-10, 1.1), (-20, 1.1), (-50, 1.2), (-100, 1.2)):
        img += (np.array(SEA_INK, float) - img) * line(lv, w) * 0.8
    img += (np.array(INK, float) - img) * line(HIGH, 2.4)
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)), F


def pieces(mask):
    """Connected pieces of a mask, largest first, as lists of (y, x)."""
    H, W = mask.shape
    todo, out = mask.copy(), []
    for y, x in zip(*np.nonzero(mask)):
        if todo[y, x]:
            todo[y, x] = False
            stack, cells = [(y, x)], []
            while stack:
                a, b = stack.pop()
                cells.append((a, b))
                for c, d in ((a - 1, b), (a + 1, b), (a, b - 1), (a, b + 1)):
                    if 0 <= c < H and 0 <= d < W and todo[c, d]:
                        todo[c, d] = False
                        stack.append((c, d))
            out.append(cells)
    return sorted(out, key=len, reverse=True)


FONTS = "/usr/share/fonts/gsfonts/%s.otf"
STYLES = {  # font, size, colour, extra letter spacing
    "sea": ("C059-Italic", 74, SEA_INK, 34), "bay": ("C059-Italic", 42, SEA_INK, 14), "water": ("C059-Italic", 27, SEA_INK, 2),
    "small": ("C059-Italic", 20, SEA_INK, 0), "island": ("C059-Roman", 34, INK, 8), "land": ("C059-Roman", 27, INK, 1),
    "cape": ("C059-Roman", 19, INK, 0), "renard": ("C059-Bold", 24, INK, 0), "hills": ("C059-Roman", 30, (120, 92, 56), 16),
    "town": ("NimbusSans-Regular", 20, INK, 0), "veillee": ("NimbusSans-Bold", 27, INK, 3), "light": ("NimbusSansNarrow-Regular", 18, MAGENTA, 0),
    "tiny": ("NimbusSansNarrow-Oblique", 16, INK, 0),
}


class Chart:
    def __init__(self, img, F):
        self.img, self.F = img, F
        self.d = ImageDraw.Draw(img)
        self.busy = np.zeros(F.shape, bool)  # where something is already printed
        self.rng = np.random.default_rng(24)
        self.f_big, self.f_small = (ImageFont.truetype(FONTS % "NimbusSansNarrow-Regular", k) for k in (18, 13))

    def shape(self, draw, box):
        """Draw at 4x inside box=(x0, y0, x1, y1), then shrink: smooth edges."""
        x0, y0, x1, y1 = map(int, box)
        c = self.img.crop((x0, y0, x1, y1)).resize(((x1 - x0) * 4, (y1 - y0) * 4), Image.NEAREST)
        draw(ImageDraw.Draw(c), lambda x, y: ((x - x0) * 4, (y - y0) * 4))
        self.img.paste(c.resize((x1 - x0, y1 - y0), Image.BOX), (x0, y0))

    def text(self, s, x, y, style, anchor="m", angle=0, halo=2, keep=True, pad=3):
        name, size, colour, gap = STYLES[style] if isinstance(style, str) else style
        f = ImageFont.truetype(FONTS % name, size)
        lines = s.split("/")
        widths = [f.getlength(l) + gap * (len(l) - 1) for l in lines]
        lh, w = size * 1.08, int(max(widths)) + 16
        m = Image.new("L", (w, int(lh * len(lines)) + 16))
        d = ImageDraw.Draw(m)
        for k, l in enumerate(lines):
            cx = 8 + {"l": 0, "m": (w - 16 - widths[k]) / 2, "r": w - 16 - widths[k]}[anchor]
            cy = 8 + lh * (k + 0.5)
            if gap:
                for ch in l:
                    d.text((cx, cy), ch, font=f, fill=255, anchor="lm")
                    cx += f.getlength(ch) + gap
            else:
                d.text((cx, cy), l, font=f, fill=255, anchor="lm")
        if angle:
            m = m.rotate(angle, Image.BICUBIC, expand=True)
        px = int(x - {"l": 8, "m": m.width / 2, "r": m.width - 8}[anchor])
        py = int(y - m.height / 2)
        box = (px, py, px + m.width, py + m.height)
        if halo:
            h = m.filter(ImageFilter.MaxFilter(halo * 2 + 1)).filter(ImageFilter.GaussianBlur(0.8))
            under = np.asarray(self.img.crop(box)).reshape(-1, 3)
            tone = max((BUFF, GREEN, SHALLOW, MIDDLE, DEEP), key=lambda c: (np.abs(under.astype(int) - c).sum(1) < 9).sum())
            self.img.paste(tone, box, h.point(lambda v: int(v * 0.85)))
        self.img.paste(colour, box, m)
        if keep:
            a = np.asarray(m.filter(ImageFilter.MaxFilter(pad * 2 + 1))) > 60
            y0, x0 = max(py, 0), max(px, 0)
            y1, x1 = min(py + m.height, self.busy.shape[0]), min(px + m.width, self.busy.shape[1])
            if y1 > y0 and x1 > x0:
                self.busy[y0:y1, x0:x1] |= a[y0 - py:y1 - py, x0 - px:x1 - px]
        return box

    def block(self, x, y, r):
        self.busy[max(0, int(y - r)):int(y + r), max(0, int(x - r)):int(x + r)] = True

    # -- land --
    def rivers(self, h, area):
        H, W = h.shape
        on = (area > 420) & (h > HIGH - 1)
        nxt = {}
        for y, x in zip(*np.nonzero(on)):
            best = None
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    a, b = y + dy, x + dx
                    if (dy or dx) and 0 <= a < H and 0 <= b < W and area[a, b] > area[y, x] and (best is None or area[a, b] < area[best]):
                        best = (a, b)
            nxt[(y, x)] = best
        heads = set(nxt) - set(v for v in nxt.values() if v)
        done = set()
        for s in sorted(heads, key=lambda q: -area[q]):
            chain, q = [], s
            while q is not None:
                chain.append(q)
                if q in done or q not in nxt:
                    break
                done.add(q)
                q = nxt[q]
            if len(chain) < 12:
                continue
            p = np.array(chain, float)
            k = np.pad(p, ((4, 4), (0, 0)), mode="edge")
            p2 = sum(k[i:i + len(p)] for i in range(9)) / 9
            p2[0], p2[-1] = p[0], p[-1]
            pts = [((b + 0.5) * Z, (a + 0.5) * Z) for a, b in p2]
            wd = np.clip(area[tuple(np.array(chain).T)] / 3500, 0.35, 1) * 3
            for i in range(len(pts) - 1):
                self.line(pts[i], pts[i + 1], (74, 128, 164), wd[i])

    def line(self, a, b, colour, w):
        box = (min(a[0], b[0]) - 4, min(a[1], b[1]) - 4, max(a[0], b[0]) + 5, max(a[1], b[1]) + 5)
        self.shape(lambda d, p: (d.line([p(*a), p(*b)], fill=colour, width=max(1, round(w * 4))),
                                 d.ellipse([p(b[0] - w / 2, b[1] - w / 2), p(b[0] + w / 2, b[1] + w / 2)], fill=colour)), box)

    def roads(self, h, towns):
        """The cheapest way from Veillée to each town, going round hills and water."""
        H, W = h.shape
        sx, sy = towns[0][1:3]
        dist, prev = np.full((H, W), np.inf), {}
        dist[sy, sx] = 0
        heap = [(0.0, sy, sx)]
        while heap:
            c, y, x = heapq.heappop(heap)
            if c > dist[y, x]:
                continue
            for dy, dx, l in ((0, 1, 1), (1, 0, 1), (0, -1, 1), (-1, 0, 1), (1, 1, 1.41), (1, -1, 1.41), (-1, 1, 1.41), (-1, -1, 1.41)):
                a, b = y + dy, x + dx
                if 0 <= a < H and 0 <= b < W and h[a, b] > HIGH + 0.7:
                    n = c + l * (1 + (abs(h[a, b] - h[y, x]) / l) ** 1.5 * 1.6 + (3 if h[a, b] < 8 else 0))
                    if n < dist[a, b]:
                        dist[a, b] = n
                        prev[(a, b)] = (y, x)
                        heapq.heappush(heap, (n, a, b))
        for t in towns[1:]:
            q, chain = (t[2], t[1]), []
            if not np.isfinite(dist[q]):
                continue  # it is on an island
            while q in prev:
                chain.append(q)
                q = prev[q]
            p = np.array(chain + [q], float)
            k = np.pad(p, ((5, 5), (0, 0)), mode="edge")
            p = sum(k[i:i + len(p)] for i in range(11)) / 11
            for i in range(0, len(p) - 2, 2):
                self.line((p[i][1] * Z, p[i][0] * Z), (p[i + 2][1] * Z, p[i + 2][0] * Z), (150, 84, 60), 1.7)

    def town(self, name, x, y, n, dx, dy, anchor, church):
        cx, cy, a = x * Z, y * Z, self.rng.uniform(-0.4, 0.4)
        spots = []
        for _ in range(4000):
            r, t = abs(self.rng.normal()) * (9 + n * 0.75), self.rng.uniform(0, 2 * np.pi)
            px, py = cx + 1.5 * r * np.cos(t), cy + 0.8 * r * np.sin(t)
            near = self.F[max(0, int(py) - 7):int(py) + 8, max(0, int(px) - 7):int(px) + 8]
            if near.size and near.min() > HIGH + 0.3 and all(abs(px - u) + abs(py - v) > 10 for u, v in spots) and (not church or np.hypot(px - cx, py - cy) > 11):
                spots.append((px, py))
                if len(spots) == n:
                    break
        for px, py in spots:
            w, h = self.rng.uniform(3, 5.5), self.rng.uniform(2, 3)
            ca, sa = np.cos(a), np.sin(a)
            self.shape(lambda d, p: d.polygon([p(px + i * w * ca - j * h * sa, py + i * w * sa + j * h * ca) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))], fill=INK), (px - 9, py - 9, px + 9, py + 9))
            self.block(px, py, 7)
        if church:
            self.shape(lambda d, p: (d.ellipse([p(cx - 4, cy - 1), p(cx + 4, cy + 7)], fill=INK), d.line([p(cx, cy - 9), p(cx, cy)], fill=INK, width=7), d.line([p(cx - 3.5, cy - 6), p(cx + 3.5, cy - 6)], fill=INK, width=7)), (cx - 10, cy - 12, cx + 10, cy + 10))
        self.text(name, cx + dx * Z, cy + dy * Z, "veillee" if church and n > 20 else "town", anchor)

    # -- sea --
    def light(self, x, y, s, side):
        x, y = x * Z, y * Z
        ang = np.radians(55 if side == "r" else 125)
        t = np.linspace(0, 1, 30)
        ax, ay, nx, ny = np.cos(ang), -np.sin(ang), np.sin(ang), np.cos(ang)
        w = 5.5 * np.sin(np.pi * t ** 1.9)
        left = [(x + ax * (4 + 28 * u) + nx * v, y + ay * (4 + 28 * u) + ny * v) for u, v in zip(t, w)]
        right = [(x + ax * (4 + 28 * u) - nx * v, y + ay * (4 + 28 * u) - ny * v) for u, v in zip(t, w)]
        star = [(x + (6.5 if k % 2 == 0 else 2.6) * np.sin(k * np.pi / 5), y - (6.5 if k % 2 == 0 else 2.6) * np.cos(k * np.pi / 5)) for k in range(10)]
        self.shape(lambda d, p: (d.polygon([p(*q) for q in left + right[::-1]], fill=MAGENTA), d.polygon([p(*q) for q in star], fill=INK)), (x - 40, y - 40, x + 40, y + 12))
        self.block(x, y, 9)
        self.block(x + ax * 18, y + ay * 18, 14)
        self.text(s, x + (-13 if side == "l" else 13), y + (-9 if side == "R" else 18 if "/" in s else 9), "light", "r" if side == "l" else "l")

    def buoy(self, x, y, kind):
        x, y = x * Z, y * Z
        up, down = [(-4, 0), (4, 0), (0, -7)], [(-4, -7), (4, -7), (0, 0)]
        tops = {"N": (up, up), "S": (down, down), "E": (down, up), "W": (up, down)}

        def draw(d, p):
            body = {"R": (206, 44, 44), "G": (34, 130, 74)}.get(kind, (238, 196, 40))
            d.line([p(x - 7, y), p(x + 7, y)], fill=INK, width=5)
            d.polygon([p(x - 5, y), p(x + 5, y), p(x + 2, y - 15), p(x - 2, y - 15)], fill=body, outline=INK, width=4)
            if kind in tops:
                d.polygon([p(x - 4, y - 5), p(x + 4, y - 5), p(x + 3, y - 10), p(x - 3, y - 10)], fill=INK)
                for k, tri in enumerate(tops[kind]):
                    d.polygon([p(x + a, y - 18 - 8 * k + b) for a, b in tri], fill=INK)
            elif kind == "R":
                d.rectangle([p(x - 3.5, y - 24), p(x + 3.5, y - 17)], fill=body, outline=INK, width=4)
            else:
                d.polygon([p(x - 4.5, y - 17), p(x + 4.5, y - 17), p(x, y - 25)], fill=body, outline=INK, width=4)
            d.ellipse([p(x - 2, y - 2), p(x + 2, y + 2)], fill=DEEP, outline=INK, width=4)
        self.shape(draw, (x - 12, y - 38, x + 12, y + 6))
        self.block(x, y - 12, 16)

    def wreck(self, x, y, s):
        x, y = x * Z, y * Z

        def draw(d, p):
            for k in range(0, 24, 2):
                d.arc([p(x - 19, y - 11), p(x + 19, y + 11)], k * 15, k * 15 + 15, fill=SEA_INK, width=6)
            d.line([p(x - 12, y), p(x + 12, y)], fill=INK, width=6)
            for u, l in ((-6, 4), (0, 6), (6, 4)):
                d.line([p(x + u, y - l), p(x + u, y + l)], fill=INK, width=6)
        self.shape(draw, (x - 22, y - 14, x + 22, y + 14))
        self.block(x, y, 22)
        self.text(s, x, y + 24, "tiny")

    def sounding(self, x, y, force=False):
        """Metres, with decimetres lowered when shallow. Heights that dry are underlined."""
        v = self.F[int(y), int(x)]
        t = abs(v)
        whole, tenth = (int(t), int(t * 10) % 10) if t < 21 else (round(float(t)), 0)
        big, small = self.f_big, self.f_small
        w = big.getlength(str(whole)) + (small.getlength(str(tenth)) + 1 if tenth else 0)
        x0, x1, y0, y1 = int(x - w / 2 - 3), int(x + w / 2 + 4), int(y - 10), int(y + 12)
        if x0 < 4 or y0 < 4 or x1 >= self.F.shape[1] - 4 or y1 >= self.F.shape[0] - 4 or self.busy[y0:y1, x0:x1].any():
            return False
        if self.F[y0:y1, x0:x1].max() > HIGH - 0.4:
            return False
        c = (52, 58, 66)
        self.d.text((x - w / 2, y), str(whole), font=big, fill=c, anchor="lm")
        if tenth:
            self.d.text((x + w / 2, y + 5), str(tenth), font=small, fill=c, anchor="rm")
        if v > 0:
            self.d.line([(x - w / 2, y + 9), (x - w / 2 + big.getlength(str(whole)), y + 9)], fill=c)
        self.busy[y0:y1, x0:x1] = True
        return True

    def soundings(self):
        F, taken = self.F, []
        H, W = F.shape

        def spacing(v):
            return np.interp(-v, [-5, 3, 12, 40, 110], [30, 34, 44, 62, 92])

        cell = 100
        grid = {}

        def far(x, y, r):
            gx, gy = int(x) // cell, int(y) // cell
            return all((x - a) ** 2 + (y - b) ** 2 > r * r for i in (-1, 0, 1) for j in (-1, 0, 1) for a, b in grid.get((gx + i, gy + j), ()))

        def put(x, y):
            if self.sounding(x, y):
                grid.setdefault((int(x) // cell, int(y) // cell), []).append((x, y))
                taken.append((x, y))
        # First the dangers: every spot that is shallower than all around it.
        R = 14
        peaks = [(F[y, x], x, y) for y in range(R, H - R, 2) for x in range(R, W - R, 2)
                 if -45 < F[y, x] < HIGH - 0.5 and F[y, x] >= F[y - 4, x] and F[y, x] >= F[y + 4, x] and F[y, x] >= F[y, x - 4] and F[y, x] >= F[y, x + 4]
                 and F[y, x] >= F[y - R:y + R + 1, x - R:x + R + 1].max() - 1e-3]
        for v, x, y in sorted(peaks, reverse=True):
            if far(x, y, spacing(v) * 0.75):
                put(x, y)
        n = len(taken)
        for _ in range(60000):
            x, y = self.rng.uniform(8, W - 8), self.rng.uniform(12, H - 12)
            v = F[int(y), int(x)]
            if v < HIGH - 0.5 and far(x, y, spacing(v)):
                put(x, y)
        print(len(taken), "soundings,", n, "of them on shoals")

    def contour_labels(self):
        F = self.F
        gy, gx = np.gradient(F)
        for lv, gap in ((-10, 420), (-20, 330), (-50, 380), (-100, 420)):
            ys, xs = np.nonzero(np.abs(F - lv) < 0.35 * np.hypot(gx, gy) + 1e-4)
            put = []
            for i in self.rng.permutation(len(xs)):
                x, y = xs[i], ys[i]
                if not (30 < x < F.shape[1] - 30 and 30 < y < F.shape[0] - 30) or self.busy[y - 11:y + 11, x - 15:x + 15].any():
                    continue
                if any((x - a) ** 2 + (y - b) ** 2 < gap * gap for a, b in put):
                    continue
                g = np.array([gx[y - 6:y + 7, x - 6:x + 7], gy[y - 6:y + 7, x - 6:x + 7]]).reshape(2, -1)
                straight = np.hypot(*g.mean(1)) / (np.hypot(*g).mean() + 1e-9)
                if straight < 0.93:
                    continue
                a = (np.degrees(np.arctan2(gx[y, x], gy[y, x])) + 90) % 180 - 90
                self.text(str(-lv), x, y, ("NimbusSansNarrow-Oblique", 16, SEA_INK, 0), angle=a, halo=3)
                put.append((x, y))

    def rose(self, x, y, R, decl):
        x, y = x * Z, y * Z

        def draw(d, p):
            at = lambda r, a: p(x + r * np.sin(np.radians(a)), y - r * np.cos(np.radians(a)))
            for r in (R, R * 0.70):
                d.ellipse([p(x - r, y - r), p(x + r, y + r)], outline=MAGENTA, width=5)
            for a in range(360):
                l = 14 if a % 10 == 0 else 10 if a % 5 == 0 else 6
                d.line([at(R, a), at(R - l, a)], fill=MAGENTA, width=4)
                if a % 5 == 0:
                    d.line([at(R * 0.70, a - decl), at(R * 0.70 - (10 if a % 10 == 0 else 6), a - decl)], fill=MAGENTA, width=4)
            for a in range(0, 360, 90):
                d.line([at(8, a), at(R * 0.52, a)], fill=MAGENTA, width=5)
            d.line([at(R * 0.46, 180 - decl), at(R * 0.60, -decl)], fill=MAGENTA, width=4)
            d.polygon([at(R * 0.68, -decl), at(R * 0.58, -decl - 3), at(R * 0.58, -decl + 3)], fill=MAGENTA)
            c = (x, y - R - 13)
            d.polygon([p(c[0] + (10 if k % 2 == 0 else 4) * np.sin(k * np.pi / 5), c[1] - (10 if k % 2 == 0 else 4) * np.cos(k * np.pi / 5)) for k in range(10)], fill=MAGENTA)
        self.shape(draw, (x - R - 30, y - R - 30, x + R + 30, y + R + 30))
        for a in range(0, 360, 30):
            r = R - 27
            self.text(f"{a:03d}", x + r * np.sin(np.radians(a)), y - r * np.cos(np.radians(a)), ("NimbusSansNarrow-Regular", 19, MAGENTA, 0), angle=-a, halo=0)
        self.text("Décl. 3° W 2026/diminue la nuit", x, y + R * 0.28, ("NimbusSansNarrow-Oblique", 17, MAGENTA, 0), halo=2)
        yy, xx = np.ogrid[:self.busy.shape[0], :self.busy.shape[1]]
        self.busy |= (xx - x) ** 2 + (yy - y) ** 2 < (R + 6) ** 2

    def panel(self, lines, x, y):
        """A block of text on land; the ground is cleared behind it first."""
        x, y = x * Z, y * Z
        fonts = [ImageFont.truetype(FONTS % f, s) for _, s, f, _ in lines]
        w = max(f.getlength(l[0]) for f, l in zip(fonts, lines)) / 2 + 30
        hh = sum(l[1] * 1.32 for l in lines)
        m = Image.new("L", self.img.size)
        ImageDraw.Draw(m).rectangle([x - w, y - hh / 2 - 16, x + w, y + hh / 2 + 16], fill=255)
        self.img.paste(BUFF, (0, 0), m.filter(ImageFilter.GaussianBlur(9)))
        yy = y - hh / 2
        for (s, size, f, c), font in zip(lines, fonts):
            yy += size * 0.66
            self.d.text((x, yy), s, font=font, fill=MAGENTA if c == "magenta" else INK, anchor="mm")
            yy += size * 0.66


def frame(img):
    """Margins, and the scale of latitude and longitude. One cell is 75 m, so one minute is 24.7 cells."""
    W, H = img.size
    out = Image.new("RGB", (W + 2 * MX, H + 2 * MY), DEEP)
    out.paste(img, (MX, MY))
    d = ImageDraw.Draw(out)
    f, fs = ImageFont.truetype(FONTS % "NimbusSans-Regular", 21), ImageFont.truetype(FONTS % "C059-Italic", 20)
    minute = 1852 / 75 * Z
    lon = minute * np.cos(np.radians(48.4))
    x0, y0, x1, y1 = MX, MY, MX + W, MY + H
    for k, w in ((0, 2), (10, 1), (24, 1), (32, 4)):
        d.rectangle([x0 - k, y0 - k, x1 + k, y1 + k], outline=INK, width=w)
    zero = MX + 420 * Z                     # the meridian of the fox
    for i in range(-60, 40):
        a, b = zero + i * lon, zero + (i + 1) * lon
        lo, hi = max(a, x0), min(b, x1)
        if hi > lo and i % 2 == 0:
            for y in (y0 - 10, y1 + 2):
                d.rectangle([lo, y, hi, y + 8], fill=INK)
        if x0 <= a <= x1:
            for k in range(0, 5):
                t = a + k * lon / 5
                if t < x1:
                    d.line([(t, y0 - (24 if k == 0 else 16)), (t, y0 - 10)], fill=INK); d.line([(t, y1 + 10), (t, y1 + (24 if k == 0 else 16))], fill=INK)
            if i % 5 == 0:
                s = "0°00'" if i == 0 else f"0°{abs(i):02d}' {'E' if i > 0 else 'W'}"
                for y in (y0 - 50, y1 + 50):
                    d.text((a, y), s, font=f, fill=INK, anchor="mm")
    base_lat = 48 * 60 + 14.6               # minutes of latitude at the bottom edge
    for m in range(int(base_lat), int(base_lat) + 21):
        a, b = y1 - (m - base_lat) * minute, y1 - (m + 1 - base_lat) * minute
        hi, lo = min(a, y1), max(b, y0)
        if hi > lo and m % 2 == 0:
            for x in (x0 - 10, x1 + 2):
                d.rectangle([x, lo, x + 8, hi], fill=INK)
        if y0 <= a <= y1:
            for x, s in ((x0 - 24, 1), (x1 + 10, 1)):
                d.line([(x, a), (x + 14, a)], fill=INK)
            if m % 5 == 0:
                for x, r in ((x0 - 52, 90), (x1 + 52, -90)):
                    t = Image.new("L", (90, 26)); ImageDraw.Draw(t).text((45, 13), f"48°{m - 2880:02d}' N", font=f, fill=255, anchor="mm")
                    t = t.rotate(r, expand=True); out.paste(INK, (int(x - 13), int(a - 45)), t)
    d.text((x0, y1 + 82), "Service hydrographique du Coin de Claude", font=fs, fill=INK, anchor="lm")
    d.text((x1, y1 + 82), "Carte nº 1", font=fs, fill=INK, anchor="rm")
    d.text((x1, y0 - 82), "Carte nº 1", font=fs, fill=INK, anchor="rm")
    # nautical miles
    bx, by = x0 + W * 0.5 - 2.5 * minute, y1 + 82
    for i in range(5):
        d.rectangle([bx + i * minute, by - 4, bx + (i + 1) * minute, by + 4], fill=INK if i % 2 == 0 else DEEP, outline=INK)
        d.text((bx + i * minute, by - 16), str(i), font=ImageFont.truetype(FONTS % "NimbusSans-Regular", 15), fill=INK, anchor="mm")
    d.text((bx + 5 * minute, by - 16), "5 milles marins", font=ImageFont.truetype(FONTS % "NimbusSans-Regular", 15), fill=INK, anchor="lm")
    return out


def main():
    t = np.load(HERE / "terrain.npz")
    h, area = t["h"], t["area"]
    img, F = base(h)
    if "--draft" in sys.argv:
        d = ImageDraw.Draw(img)
        f = ImageFont.truetype("/usr/share/fonts/gsfonts/NimbusSans-Bold.otf", 22)
        for x in range(0, h.shape[1], 40):
            d.line([(x * Z, 0), (x * Z, img.height)], fill=(200, 60, 60)); d.text((x * Z + 3, 2), str(x), fill=(200, 0, 0), font=f)
        for y in range(0, h.shape[0], 40):
            d.line([(0, y * Z), (img.width, y * Z)], fill=(200, 60, 60)); d.text((3, y * Z + 2), str(y), fill=(200, 0, 0), font=f)
        img.save(sys.argv[sys.argv.index("--draft") + 1])
        print("islands (x, y, cells, top):")
        for c in pieces(h > HIGH)[:40]:
            a = np.array(c); print((int(a[:, 1].mean()), int(a[:, 0].mean()), len(c), round(float(h[a[:, 0], a[:, 1]].max()), 1)), end=" ")
        print("\nrocks that dry:")
        for c in [c for c in pieces(h > 0) if h[tuple(np.array(c).T)].max() <= HIGH][:50]:
            a = np.array(c); print((int(a[:, 1].mean()), int(a[:, 0].mean()), len(c), round(float(h[a[:, 0], a[:, 1]].max()), 1)), end=" ")
        print("\nsummits:")
        for y in range(8, h.shape[0] - 8):
            for x in range(8, h.shape[1] - 8):
                if h[y, x] > 14 and h[y, x] == h[max(0, y - 18):y + 19, max(0, x - 18):x + 19].max(): print((x, y, int(h[y, x])), end=" ")
        print("\nbig rivers reaching the sea:")
        for y in range(2, h.shape[0] - 2):
            for x in range(2, h.shape[1] - 2):
                if area[y, x] > 700 and h[y, x] > HIGH and h[y - 1:y + 2, x - 1:x + 2].min() <= HIGH: print((x, y, int(area[y, x])), end=" ")
        print()

        return
    sys.path.insert(0, str(HERE))
    import names as N
    c = Chart(img, F)
    c.rivers(h, area)
    c.roads(h, N.TOWNS)
    c.panel(N.TITLE, 556, 219)
    c.panel(N.NOTE, 556, 306)
    for t in N.TOWNS:
        c.town(*t)
    for x, y, v in N.SUMMITS:
        c.shape(lambda d, p: d.polygon([p(x * Z - 5, y * Z + 4), p(x * Z + 5, y * Z + 4), p(x * Z, y * Z - 5)], fill=INK), (x * Z - 8, y * Z - 8, x * Z + 8, y * Z + 8))
        c.text(str(v), x * Z + 10, y * Z, ("NimbusSans-Regular", 18, INK, 0), "l")
    c.rose(108, 262, 165, 3)
    for s, x, y, style, anchor, angle in N.NAMES:
        c.text(s, x * Z, y * Z, style, anchor, angle)
    for l in N.LIGHTS:
        c.light(*l)
    for b in N.BUOYS:
        print("buoy", b, "in", round(float(-F[int(b[1] * Z), int(b[0] * Z)]), 1), "m")
        c.buoy(*b)
    for w in N.WRECKS:
        c.wreck(*w)
    y, x = np.unravel_index(np.argmin(np.where(np.pad(np.ones((F.shape[0] - 160, F.shape[1] - 160), bool), 80), F, 0)), F.shape)
    c.text("Fosse du/Grand Sommeil", x, y - 48, "small")
    c.sounding(x, y)
    c.contour_labels()
    c.soundings()
    out = frame(c.img)
    out.save(HERE / "chart.png", optimize=True)
    print(out.size, "deepest", round(float(-F.min())), "at", x // Z, y // Z)


if __name__ == "__main__":
    main()
