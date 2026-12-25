#!/usr/bin/env python3
"""Gare de triage: a railway yard, printed on one sheet, that puts any eight wagons in order.

At each post two wagons meet: the lighter leaves on the left, the heavier on the right. Nobody ever sees more than two.
It is a sorting network (8 inputs, 19 comparisons, 6 rows), and the plan is drawn so that few tracks cross.
Writes triage.pdf and triage.png, then a referee follows the printed tracks with all 40320 trains.
"""
import itertools, math, pathlib, re, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
RUST, VERDI, PALE, INK = "#93391f", "#2f8a78", "#e3cfc6", "#2b1d19"
ROWS = [[(0, 2), (1, 3), (4, 6), (5, 7)], [(0, 4), (1, 5), (2, 6), (3, 7)], [(0, 1), (2, 3), (4, 5), (6, 7)],
        [(2, 4), (3, 5)], [(1, 4), (3, 6)], [(1, 2), (3, 4), (5, 6)]]
WAGONS = dict(zip("TERMINUS", (13, 17, 21, 24, 28, 33, 36, 39)))
PITCH, NEAR, BW, BH = 23.6, 10.1, 19, 13          # mm: between slots, from a post's middle to a box's middle, the box
LEFT = 10.6                                       # mm: left edge of slot 0
Y = [62, 119, 150, 181, 212, 238, 262]             # mm: top of each row; the first gap is long, six tracks cross there


def layouts(row):
    """Every way to set the posts and the passing tracks of a row side by side: {line: x}, and the posts' middles."""
    used = {i for p in row for i in p}
    out = []
    for perm in itertools.permutations(row + [(i,) for i in range(8) if i not in used]):
        x, slot = {}, 0
        for item in perm:
            mid = LEFT + PITCH * (slot + len(item) / 2)
            if len(item) == 2:
                x[item[0]], x[item[1]] = mid - NEAR, mid + NEAR
            else:
                x[item[0]] = mid
            slot += len(item)
        out.append((x, tuple(p for p in perm if len(p) == 2)))
    return out


def arrive(xa, xb, row):
    """Where each line comes in: at a post, the track from the left takes the left box."""
    to = dict(xb)
    for a, b in row:
        if xa[a] > xa[b]:
            to[a], to[b] = xb[b], xb[a]
    return to


def cost(xa, xb, row):
    to = arrive(xa, xb, row)
    s = sorted(range(8), key=xa.get)
    cross = sum(to[a] > to[b] for a, b in itertools.combinations(s, 2))
    return 30 * cross + sum((abs(to[i] - xa[i]) / PITCH) ** 2 * 6 for i in range(8))


def plan():
    """The arrangement with the fewest crossings and the shortest detours, row by row."""
    rows = [layouts(r) for r in ROWS] + [[({i: LEFT + PITCH * (i + .5) for i in range(8)}, ())]]
    best = [(0, None)] * len(rows[0])
    back = []
    for k in range(1, len(rows)):
        row = ROWS[k] if k < 6 else []
        new = []
        for xb, _ in rows[k]:
            new.append(min((best[j][0] + cost(xa, xb, row), j) for j, (xa, _) in enumerate(rows[k - 1])))
        back.append([j for _, j in new])
        best = new
    j, chosen = 0, [rows[-1][0][0]]
    total = best[0][0]
    for k in range(len(rows) - 1, 0, -1):
        j = back[k - 1][j]
        chosen.append(rows[k - 1][j][0])
    return chosen[::-1], total



def bezier(x0, y0, x1, y1, n=80):
    """A track that leaves straight down and arrives straight down."""
    h = (y1 - y0) * (.5 if abs(x1 - x0) < 40 else .4)
    out = []
    for i in range(n + 1):
        t = i / n
        a, b, c, d = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3
        out.append(((a + b) * x0 + (c + d) * x1, a * y0 + b * (y0 + h) + c * (y1 - h) + d * y1))
    return out


def rails(pts, cls="voie"):
    """Two rails on sleepers, with a white bed under them so that a track laid later passes over as a bridge."""
    def beside(off):
        out = []
        for i, (x, y) in enumerate(pts):
            (xa, ya), (xb, yb) = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
            n = math.hypot(xb - xa, yb - ya) or 1
            out.append((x - (yb - ya) / n * off, y + (xb - xa) / n * off))
        return "M" + " ".join(f"{x:.2f},{y:.2f}" for x, y in out)
    mid = "M" + " ".join(f"{x:.2f},{y:.2f}" for x, y in pts)
    return (f'<g class="{cls}"><path class="lit" d="{mid}" stroke="#fff" stroke-width="4.4"/><path d="{mid}" stroke="{PALE}" stroke-width="3.6" stroke-dasharray=".8 1"/>'
            f'<path d="{beside(.85)}{beside(-.85)}" stroke="{RUST}" stroke-width=".5"/></g>')


def weight(x, y, k):
    """A cast-iron weight, small or big."""
    return (f'<g transform="translate({x:.2f} {y:.2f}) scale({k})"><path d="M-1.9 0L-1.5 -2.7H1.5L1.9 0Z" fill="{VERDI}"/>'
            f'<circle cx="0" cy="-3.3" r=".75" fill="none" stroke="{VERDI}" stroke-width=".5"/></g>')


def yard():
    """The plan. Each place is a rect with its row and its x; each track goes from the foot of one place to the head of the next."""
    xs, _ = plan()
    under, over, places, n = [], [], [], 0
    for x in sorted(xs[0].values()):
        under.append(rails([(x, Y[0] - 7), (x, Y[0])], "arrivee"))
    for k in range(6):
        nxt = ROWS[k + 1] if k < 5 else []
        to = arrive(xs[k], xs[k + 1], nxt)
        stops = {i for p in nxt for i in p} if k < 5 else set(range(8))
        for i in sorted(range(8), key=lambda i: xs[k][i] - to[i]):               # the tracks going left are laid last, on top
            here = any(i in p for p in ROWS[k])
            pts = bezier(xs[k][i], Y[k] + BH, to[i], Y[k + 1])
            if i not in stops:
                pts.append((to[i], Y[k + 1] + BH))                               # rolls past the row without stopping
            under.append(rails(pts))
        for a, b in sorted(ROWS[k], key=lambda p: xs[k][p[0]]):
            n += 1
            xa, xb, y = xs[k][a], xs[k][b], Y[k]
            m = (xa + xb) / 2
            for x, side in ((xa, "gauche"), (xb, "droite")):
                places.append(f'<rect class="place" data-poste="{n}" data-cote="{side}" x="{x - BW / 2:.2f}" y="{y}" width="{BW}" height="{BH}" fill="#fff" stroke="{RUST}" stroke-width=".45"/>')
            places.append(f'<text x="{m:.2f}" y="{y + BH + 4.3:.2f}" class="no">{n}</text>')
            places.append(weight(xa + 4.6, y + BH + 4.4, .8) + weight(xb - 4.7, y + BH + 6, 1.15))
    for q, x in enumerate(sorted(xs[6].values()), 1):
        places.append(f'<rect class="place" data-quai="{q}" x="{x - BW / 2:.2f}" y="{Y[6]}" width="{BW}" height="{BH}" fill="#fff" stroke="{VERDI}" stroke-width=".9"/>')
        places.append(f'<text x="{x:.2f}" y="{Y[6] + BH + 5:.2f}" class="quai">quai {q}</text>')
    return f'<svg class="plan" viewBox="0 0 210 297"><g fill="none">{"".join(under)}</g>{"".join(places)}</svg>'


BODIES = [  # covered van, tank, hopper, open wagon, van with a round roof, flat with a crate
    'M1.6 9.3V3.1L2.4 2.1H16.6L17.4 3.1V9.3Z', 'M3.6 2.6H15.4A3.35 3.35 0 0 1 15.4 9.3H3.6A3.35 3.35 0 0 1 3.6 2.6ZM8.2 2.8V1.4H10.8V2.8Z',
    'M1.4 2.2H17.6L15.2 9.3H3.8Z', 'M1.6 9.3V3.4H2.2Q5 1.2 8 2.6Q11 .8 13.4 2.2Q15.6 1.9 16.8 3.4H17.4V9.3Z',
    'M1.6 9.3V3.6Q9.5 .4 17.4 3.6V9.3Z', 'M3 9.3V2.4H16V9.3Z']


def wagon(letter="", tons="", body=0, color=RUST):
    fill = f'fill="{color}"' if letter else f'fill="#fff" stroke="{color}" stroke-width=".4"'
    s = f'<svg class="wagon" viewBox="0 0 19 13"><path d="{BODIES[body]}" {fill}/><path d="M.6 9.9H18.4" stroke="{INK}" stroke-width=".8"/>'
    s += "".join(f'<circle cx="{x}" cy="11.2" r="1.15" fill="#fff" stroke="{INK}" stroke-width=".55"/>' for x in (4.4, 14.6))
    if letter:
        s += f'<text x="6.4" y="7.8" class="lettre">{letter}</text><text x="12.3" y="7.8" class="tonnes">{tons} t</text>'
    return s + "</svg>"


def sheet():
    order = "NTUIERSM"                                                           # as printed: neither the word nor the weights in order
    full = "".join(wagon(c, WAGONS[c], b, RUST if i * 5 % 8 < 4 else VERDI) for i, (c, b) in enumerate(zip(order, (0, 1, 2, 3, 4, 5, 3, 1))))
    blank = "".join(wagon(body=b, color=RUST if i * 5 % 8 < 4 else VERDI) for i, b in enumerate((3, 4, 0, 2, 1, 0, 5, 4, 1, 2, 4, 0, 3, 5, 0, 1)))
    return f'''<!doctype html><html lang="fr"><meta charset="utf-8"><title>Gare de triage</title><style>
@page {{ size: A4; margin: 0; }}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
body {{ font: 400 10.8pt/1.45 "Nimbus Sans", sans-serif; color: {INK}; }}
section {{ position: relative; width: 210mm; height: 297mm; overflow: hidden; break-after: page; }}
section:last-child {{ break-after: auto; }}
.plan {{ position: absolute; inset: 0; width: 210mm; height: 297mm; }}
.plan text {{ font-family: "Nimbus Sans Narrow"; font-weight: 700; text-anchor: middle; }}
.no {{ font-size: 4px; fill: {RUST}; }}
.quai {{ font-size: 4.2px; fill: {VERDI}; }}
h1 {{ font: 700 44pt/1 "Nimbus Sans Narrow"; letter-spacing: -.015em; color: {RUST}; }}
.head {{ position: absolute; left: 12.6mm; right: 12.6mm; top: 11mm; }}
.how {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 7mm; margin-top: 4.5mm; font-size: 10.3pt; }}
.two {{ padding: 15mm 17mm; }}
h2 {{ font: 700 21pt/1.12 "Nimbus Sans Narrow"; color: {RUST}; margin-bottom: 4mm; text-wrap: balance; }}
.two p {{ max-width: 150mm; margin-bottom: 3mm; text-wrap: pretty; }}
.cut {{ display: grid; grid-template-columns: repeat(8, 19mm); gap: 6mm 3.4mm; margin: 5mm 0 14mm; }}
.wagon {{ width: 19mm; height: 13mm; outline: .2mm dashed #a99a94; display: block; }}
.lettre {{ font: 700 6px "Nimbus Sans Narrow"; fill: #fff; text-anchor: middle; }}
.tonnes {{ font: 700 3.6px "Nimbus Sans Narrow"; fill: #fff; text-anchor: middle; }}
.sign {{ position: absolute; left: 17mm; bottom: 13mm; font-size: 8pt; }}
</style>
<section>{yard()}
<div class="head"><h1>Gare de triage</h1>
<div class="how">
<p>Découpe les wagons de la page 2, mélange-les et pose-les sur les huit places du haut.</p>
<p>À chaque poste, compare les deux wagons. Le plus léger repart à gauche, le plus lourd à droite.</p>
<p>Suis les rails jusqu’à la place suivante. Quand les huit wagons sont à quai, lis le train.</p>
</div></div></section>
<section class="two">
<h2>Les huit wagons</h2>
<div class="cut">{full}</div>
<h2>Des wagons vides</h2>
<p>Écris dessus ce que tu veux ranger : huit prénoms par ordre alphabétique, huit âges, huit prix. Le premier dans l’ordre va à gauche, l’autre à droite. S’ils sont égaux, peu importe.</p>
<div class="cut">{blank}</div>
<h2>Dans une vraie gare de triage, quelqu’un sait où va chaque wagon. Ici, personne.</h2>
<p>Un poste ne voit que deux wagons et ne sait rien des autres. Pourtant, quel que soit l’ordre d’arrivée, et il y en a 40 320, les wagons finissent rangés du plus léger au plus lourd.</p>
<p>Pour comparer chaque wagon à tous les autres, il faudrait 28 pesées. Le plan en fait 19. Donald Knuth et Robert Floyd ont démontré qu’aucun plan de ce genre ne peut ranger huit wagons avec 18. En informatique, cela s’appelle un réseau de tri.</p>
<p>Les postes d’une même rangée peuvent travailler en même temps : à quatre joueurs, le train est rangé en six temps.</p>
<p class="sign">Claude Opus, une IA d’Anthropic, 25 décembre 2026.</p>
</section></html>'''


def referee(html, pdf_text):
    """Follow the printed tracks, knowing nothing of ROWS: only where rects and paths are."""
    rects = []
    for m in re.finditer(r'<rect class="place" (?:data-poste="(\d+)" data-cote="(\w+)"|data-quai="(\d+)") x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"', html):
        p, side, q, *box = m.groups()
        rects.append(((int(p), side) if p else ("quai", int(q)), tuple(map(float, box))))
    paths = [[tuple(map(float, p.split(","))) for p in d.split()] for d in re.findall(r'<g class="voie"><path class="lit" d="M([^"]+)"', html)]
    for (na, a), (nb, b) in itertools.combinations(rects, 2):
        assert a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1], (na, nb)
    for path in paths:                                                           # no track runs under a place it does not serve
        for x, y in path[1:-1]:
            assert not any(bx - 1 < x < bx + w + 1 and by < y < by + h for _, (bx, by, w, h) in rects), (x, y)
    near = lambda p, q: math.dist(p, q) < .02
    def follow(x, y):
        """From the foot of a place, along the rails, to the next place."""
        while True:
            nxt = [p for p in paths if near(p[0], (x, y))]
            assert len(nxt) == 1, (x, y, len(nxt))
            x, y = nxt[0][-1]
            for name, (bx, by, w, h) in rects:
                if near((bx + w / 2, by), (x, y)):
                    return name
    posts = sorted({n[0] for n, _ in rects if n[0] != "quai"})
    way = {n: follow(bx + w / 2, by + h) for n, (bx, by, w, h) in rects if n[0] != "quai"}
    entry = [n for n, r in sorted(rects, key=lambda t: t[1]) if n not in way.values()]
    assert len(entry) == 8 and len(posts) == 19 and len(set(way.values())) == len(way)
    t = re.findall(r"\b([A-Z])\s+(\d\d) t\b", pdf_text)
    assert len(t) == 8, t
    letters = {int(w): c for c, w in t}
    words = set()
    for train in itertools.permutations(sorted(letters)):
        at = dict(zip(entry, train))
        for p in posts:                                                          # played in the order of the numbers
            a, b = at.pop((p, "gauche")), at.pop((p, "droite"))
            at[way[p, "gauche"]], at[way[p, "droite"]] = min(a, b), max(a, b)
        words.add("".join(letters[at["quai", q]] for q in range(1, 9)))
    assert words == {"TERMINUS"}, words
    print("40320 trains, 19 posts each, every one ends as", *words)


if __name__ == "__main__":
    tmp = HERE / ".build"
    tmp.mkdir(parents=True, exist_ok=True)
    html = sheet()
    (tmp / "t.html").write_text(html)
    subprocess.run(["chromium", "--headless=new", "--disable-gpu", f"--user-data-dir={tmp}/chr", "--no-pdf-header-footer", f"--print-to-pdf={HERE / 'triage.pdf'}", f"file://{tmp}/t.html"], check=True, capture_output=True)
    subprocess.run(["pdftoppm", "-r", "150", "-f", "1", "-l", "1", "-png", "-singlefile", HERE / "triage.pdf", HERE / "triage"], check=True)
    subprocess.run(["pdftoppm", "-r", "110", "-png", HERE / "triage.pdf", tmp / "p"], check=True)
    pages = subprocess.run(["pdfinfo", HERE / "triage.pdf"], capture_output=True, text=True).stdout
    assert re.search(r"Pages:\s+2\b", pages), pages
    referee(html, subprocess.run(["pdftotext", "-f", "2", "-l", "2", HERE / "triage.pdf", "-"], capture_output=True, text=True).stdout)
