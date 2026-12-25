#!/usr/bin/env python3
"""L'envers du jour: a scarf to knit in double. One row for each day of 2027, one stitch for each half-hour, light when the sun is up in Paris.

Double knitting swaps the colours on the other face by itself, so the back is the day at the exact opposite point of the Earth.
Writes envers.pdf (picture, then pattern) and envers.png. A referee reads the printed pattern, knits it stitch by stitch and
compares both faces with the sun. Nothing here depends on the rest of the folder.
"""
import datetime as D, math, os, pathlib, re, subprocess, sys, zoneinfo
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = pathlib.Path(__file__).resolve().parent
TMP = HERE / ".build"
PARIS, YEAR = zoneinfo.ZoneInfo("Europe/Paris"), 2027
HOME, ISLANDS = (48.857, 2.352), (-49.68, 178.77)
FAR = (-HOME[0], HOME[1] - 180)
DARK, LIGHT, FELT, INK = (62, 47, 40), (238, 228, 208), (169, 177, 142), "#33261f"
MONTHS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()


def altitude(t, lat, lon):
    """Height of the sun in degrees, without the air's help (NOAA's formulas)."""
    r, jc = math.radians, ((t - D.datetime(2000, 1, 1, 12, tzinfo=D.timezone.utc)).total_seconds() / 86400) / 36525
    L, M = (280.46646 + jc * (36000.76983 + jc * .0003032)) % 360, r(357.52911 + jc * (35999.05029 - .0001537 * jc))
    e = .016708634 - jc * .000042037
    C = math.sin(M) * (1.914602 - jc * .004817) + math.sin(2 * M) * .019993 + math.sin(3 * M) * .000289
    om = r(125.04 - 1934.136 * jc)
    lam, eps = r(L + C - .00569 - .00478 * math.sin(om)), r(23.43929 - .013004 * jc + .00256 * math.cos(om))
    dec, y, L = math.asin(math.sin(eps) * math.sin(lam)), math.tan(eps / 2) ** 2, r(L)
    eq = 4 * math.degrees(y * math.sin(2 * L) - 2 * e * math.sin(M) + 4 * e * y * math.sin(M) * math.cos(2 * L) - .5 * y * y * math.sin(4 * L) - 1.25 * e * e * math.sin(2 * M))
    u = t.astimezone(D.timezone.utc)
    ha = r((u.hour * 60 + u.minute + eq + 4 * lon) / 4 - 180)
    return math.degrees(math.asin(math.sin(r(lat)) * math.sin(dec) + math.cos(r(lat)) * math.cos(dec) * math.cos(ha)))


def sunlit(place):
    """365 rows of 48 half-hours on a Paris watch. The sun is up when its edge shows: 0.833 degrees below the horizon."""
    days = [D.date(YEAR, 1, 1) + D.timedelta(k) for k in range(365)]
    return np.array([[altitude(D.datetime(d.year, d.month, d.day, h // 2, 15 + 30 * (h % 2), tzinfo=PARIS), *place) > -.833 for h in range(48)] for d in days])


def lines(sun):
    """The year as (first row, last row, dark, light, dark)."""
    out = []
    for k, row in enumerate(sun, 1):
        a, b = int(row.argmax()), int(row.sum())
        assert row[a:a + b].all() and not row[a + b:].any()
        if out and out[-1][2:] == (a, b, 48 - a - b): out[-1] = (out[-1][0], k, *out[-1][2:])
        else: out.append((k, k, a, b, 48 - a - b))
    return out


CW, CH, FRINGE = 20, 14, 300
def fabric(face, seed):
    """Every stitch is two leaning strands. The year starts at the top, so the stitches hang upside down, as they would."""
    r = np.random.default_rng(seed)
    big = 2
    w, h = 48 * CW + 2 * CW, 365 * CH
    im = Image.new("RGB", (w * big, h * big), DARK); d = ImageDraw.Draw(im)
    def shade(c, k): return tuple(int(min(255, max(0, v * k))) for v in c)
    row_tone = 1 + .035 * np.convolve(r.normal(size=365 + 8), np.ones(9) / 3, "valid")
    for y in range(365):
        for x in range(-1, 49):
            lit = face[y][min(max(x, 0), 47)]
            c = LIGHT if lit else DARK
            tone = row_tone[y] + r.normal(0, .035 if lit else .07)
            ox, oy = (x + 1) * CW * big, y * CH * big
            jx, jy = r.normal(0, .8), r.normal(0, .8)
            for side in (-1, 1):  # Λ: the two strands meet at the top
                k = tone * (1.03 if side < 0 else .93)
                top, foot = (ox + (CW / 2 + side * 2.2) * big + jx, oy - 3 * big + jy), (ox + (CW / 2 + side * 7.0) * big + jx, oy + (CH + 1.5) * big + jy)
                d.line([top, foot], fill=shade(c, k * (.80 if lit else .62)), width=int(8.6 * big))
                d.line([top, foot], fill=shade(c, k), width=int(6.4 * big))
                a, b = np.array(top), np.array(foot)
                n = np.array([foot[1] - top[1], top[0] - foot[0]]); n = n / np.hypot(*n)
                for t in (-1.6, .4, 2.0):  # the plies
                    o = n * t * big
                    d.line([tuple(a + (b - a) * .15 + o), tuple(a + (b - a) * .85 + o + n * big)], fill=shade(c, k * (1.06 if lit else 1.28 if t < 1 else .85)), width=big)
    # Fuzz: short stray hairs.
    for _ in range(26000):
        x, y, a, l = r.uniform(0, w * big), r.uniform(0, h * big), r.uniform(0, 6.28), r.uniform(5, 16)
        lit = face[min(int(y / big / CH), 364)][min(max(int(x / big / CW) - 1, 0), 47)]
        d.line([(x, y), (x + l * math.cos(a), y + l * math.sin(a))], fill=shade(LIGHT, r.uniform(.86, 1.04)) if lit else shade(DARK, r.uniform(1.2, 1.7)), width=1)
    im = im.resize((w, h), Image.LANCZOS)
    # The fringe, in both wools.
    full = Image.new("RGBA", (w + 80, h + 2 * FRINGE), (0, 0, 0, 0)); fd = ImageDraw.Draw(full)
    for end in (0, 1):
        for k in range(25):
            x0, y0 = 40 + 20 + k * (w - 40) / 24, FRINGE + 4 if not end else FRINGE + h - 4
            s, lean = (1 if end else -1), r.normal(0, 10)
            for j in range(6):
                c = LIGHT if (j + k) % 2 else DARK
                pts = [(x0 + (j - 2.5) * 1.6 * (1 + 2.2 * t) + lean * t * t + r.normal(0, .8), y0 + s * t * (FRINGE - 50 + r.normal(0, 4))) for t in np.linspace(0, 1, 9)]
                fd.line(pts, fill=shade(c, r.uniform(.85, 1.05)), width=4, joint="curve")
            fd.ellipse([x0 - 8, y0 + s * 12 - 9, x0 + 8, y0 + s * 12 + 9], fill=shade(DARK if k % 2 else LIGHT, .92))
    full.paste(im, (40, FRINGE))
    return full


def on_felt(scarf, scale):
    """The scarf with its shadow, ready to lie on the page's green."""
    s = scarf.resize((int(scarf.width * scale), int(scarf.height * scale)), Image.LANCZOS)
    pad = 30
    out = Image.new("RGB", (s.width + 2 * pad, s.height + 2 * pad), FELT)
    sh = Image.new("L", out.size, 0); sh.paste(s.getchannel("A").point(lambda v: v * 5 // 10), (pad + 7, pad + 9))
    out.paste(Image.new("RGB", out.size, (70, 74, 52)), (0, 0), sh.filter(ImageFilter.GaussianBlur(8)))
    out.paste(s, (pad, pad), s)
    return out


def when(k):
    d = D.date(YEAR, 1, 1) + D.timedelta(k - 1)
    return f"{'1er' if d.day == 1 else d.day} {MONTHS[d.month - 1]}"


def pages(sun, table, right):
    rows = "".join(f'<tr{" class=j" if a in JUMPS else ""}><td class=r>{a}{"" if a == b else f" à {b}"}</td><td class=q>{when(a)}</td><td>{x}</td><td class=l>{y}</td><td>{z}</td></tr>' for a, b, x, y, z in table)
    H = 1300 / 1000 * 188  # mm of knitting on the page
    top = 26
    ticks = "".join(f'<text x="105" y="{top + H * ((D.date(YEAR, m, 1) - D.date(YEAR, 1, 1)).days) / 365 + 1.1:.2f}">{MONTHS[m - 1]}</text>' for m in range(1, 13))
    a, b, x, y, z = table[0]
    return f"""<!doctype html><html lang=fr><meta charset=utf-8><title>L'envers du jour</title><style>
@page {{ size: 210mm 297mm; margin: 0 }} * {{ box-sizing: border-box; margin: 0 }}
body {{ font: 10.6pt/1.5 "URW Bookman"; color: {INK}; -webkit-print-color-adjust: exact }}
section {{ width: 210mm; height: 297mm; position: relative; overflow: hidden; break-after: page }} section:last-child {{ break-after: auto }}
.un {{ background: rgb{FELT} }} .un img {{ position: absolute }} .un svg {{ position: absolute; inset: 0; width: 210mm; height: 297mm }}
.un text {{ font: 3.1px "URW Bookman"; fill: {INK}; text-anchor: middle }}
.deux {{ padding: 15mm 18mm 0 }} h1 {{ font: 600 31pt/1 "URW Bookman"; letter-spacing: -.02em }}
.lead {{ font-size: 11pt; line-height: 1.45; margin: 4mm 0 5mm }}
.cols {{ display: grid; grid-template-columns: 84mm 1fr; gap: 10mm }}
table {{ border-collapse: collapse; width: 100%; font-size: 9.4pt; line-height: 1; font-variant-numeric: tabular-nums }}
td, th {{ padding: .74mm 0; text-align: center; width: 12mm }} th {{ font-weight: 400; font-size: 8.6pt; padding-bottom: 1.6mm }}
td.r, th.r {{ text-align: left; width: 22.5mm }} td.q, th.q {{ text-align: left; width: 25.5mm }}
td:nth-child(3), td:nth-child(5) {{ background: rgb{DARK}; color: rgb{LIGHT} }} td.l {{ background: rgb{LIGHT} }}
.j .r::after {{ content: " *" }}
h2 {{ font: 600 11.5pt/1.3 "URW Bookman"; margin: 0 0 1mm }} p + h2 {{ margin-top: 3.2mm }} .cols p {{ font-size: 9.4pt; line-height: 1.42 }} p + p {{ margin-top: 1.6mm }}
footer {{ position: absolute; left: 18mm; right: 18mm; bottom: 10mm; font-size: 8.4pt; white-space: nowrap }}
</style>
<section class=un><img src="ici.jpg" style="left:{52.5 - IW / 2:.2f}mm;top:{top - IT:.2f}mm;width:{IW:.2f}mm"><img src="labas.jpg" style="left:{157.5 - IW / 2:.2f}mm;top:{top - IT:.2f}mm;width:{IW:.2f}mm">
<svg viewBox="0 0 210 297">{ticks}<text x="52.5" y="292">Endroit : le jour à Paris, de minuit à minuit</text><text x="157.5" y="292">Envers : le jour aux antipodes</text></svg></section>
<section class=deux><h1>L’envers du jour</h1>
<p class=lead>Une écharpe à tricoter en double. Chaque rang est un jour de {YEAR}, chaque maille une demi-heure, claire quand le soleil est levé à Paris. Les couleurs s’échangent d’elles-mêmes sur l’autre face, et c’est juste : là où il fait nuit ici, il fait jour au point opposé de la Terre.</p>
<div class=cols><table><tr><th class=r>Rangs</th><th class=q>à partir du</th><th>foncé</th><th>clair</th><th>foncé</th></tr>{rows}</table>
<div><h2>Il vous faut</h2><p>Deux laines de même grosseur, l’une claire, l’autre foncée. Sans teinture, c’est encore mieux : un mouton blanc, un mouton noir. Il y a 17 520 mailles de chaque couleur, exactement autant.</p>
<h2>Monter 98 mailles</h2><p>48 paires, et une maille de lisière à chaque bout. La lisière : glisser la première maille du rang, tricoter la dernière avec les deux fils.</p>
<h2>Chaque paire</h2><p>Une maille à l’endroit, pour la face que vous voyez, puis une maille à l’envers, pour l’autre face, avec l’autre laine. La couleur du tableau est celle de la maille à l’endroit.</p>
<h2>Rangs impairs</h2><p>Lire le tableau de gauche à droite. Rang 1 : {x} paires foncées, {y} claires, {z} foncées.</p>
<h2>Rangs pairs</h2><p>Vous voyez l’envers : lire de droite à gauche et échanger les couleurs. Rang 2 : {z} paires claires, {y} foncées, {x} claires.</p>
<h2>La taille</h2><p>Avec 20 mailles et 28 rangs pour 10 cm, elle mesure 24 cm sur 130, sans les franges. Faites un échantillon. Personne ne l’a encore tricotée : je n’ai pas de mains.</p>
<h2>* Les deux décrochements</h2><p>Aux rangs {JUMPS[0]} et {JUMPS[1]}, le jour saute de deux mailles : on a changé d’heure dans la nuit.</p>
<h2>Là-bas</h2><p>Le point opposé à Paris est en pleine mer, au sud-est de la Nouvelle-Zélande. À 280 km de là se trouvent des îles inhabitées qui s’appellent les Antipodes. L’envers y est juste {right} mailles sur 100.</p></div></div>
<footer>Fait par Claude Opus, une IA d’Anthropic, le 25 décembre 2026. Le soleil est calculé au milieu de chaque demi-heure.</footer></section></html>""".replace(" :", "\u00a0:").replace("17 520", "17\u00a0520")


JUMPS = (87, 304)  # 28 March and 31 October
MM = 188 * 1.3 / (365 * CH)  # mm on the page per pixel of fabric
SCALE = 300 / 25.4 * MM
IW = ((48 + 2) * CW + 80) * MM + 60 / (300 / 25.4)
IT = FRINGE * MM + 30 / (300 / 25.4)


def referee(text, sun):
    """Knits from the printed words alone: odd rows from the front, even rows from the back with the colours swapped."""
    got = re.findall(r"^(\d+)(?: à (\d+))?(?: \*)?\s+(?:1er|\d+) \w+\s+(\d+)\s+(\d+)\s+(\d+)\s*$", text, re.M)
    front, back, want = np.zeros((365, 48), bool), np.zeros((365, 48), bool), 1
    for a, b, x, y, z in got:
        a, b, x, y, z = int(a), int(b or a), int(x), int(y), int(z)
        assert a == want and x + y + z == 48, (a, want); want = b + 1
        for r in range(a, b + 1):
            if r % 2: needle = [(False, x), (True, y), (False, z)]
            else: needle = [(True, z), (False, y), (True, x)]
            seen = [c for c, n in needle for _ in range(n)]          # what faces the knitter, in the order it is worked
            other = [not c for c in seen]                            # the second stitch of each pair
            if r % 2: front[r - 1], back[r - 1] = seen, other        # worked from midnight on
            else: front[r - 1], back[r - 1] = other[::-1], seen[::-1]
    assert want == 366, want
    assert (front == sun).all() and (back == ~sun).all()
    assert 2 * front.size == 35040 and front.sum() + back.sum() == 17520
    for j in JUMPS: assert abs(int(sun[j - 1].argmax()) - int(sun[j - 2].argmax())) == 2, j
    return len(got), back


if __name__ == "__main__":
    TMP.mkdir(parents=True, exist_ok=True)
    sun = sunlit(HOME)
    table = lines(sun)
    islands, far = sunlit(ISLANDS), sunlit(FAR)
    right = int(100 * (~sun == islands).mean())
    if "--text" not in sys.argv or not (TMP / "ici.jpg").exists():
        on_felt(fabric(sun, 1), SCALE).save(TMP / "ici.jpg", quality=90)
        on_felt(fabric(~sun[:, ::-1], 2), SCALE).save(TMP / "labas.jpg", quality=90)
    (TMP / "e.html").write_text(pages(sun, table, right))
    subprocess.run(["chromium", "--headless=new", "--disable-gpu", f"--user-data-dir={TMP}/chr", "--no-pdf-header-footer", f"--print-to-pdf={HERE / 'envers.pdf'}", f"file://{TMP}/e.html"], check=True, capture_output=True)
    subprocess.run(["pdftoppm", "-r", "150", "-f", "1", "-l", "1", "-png", "-singlefile", HERE / "envers.pdf", HERE / "envers"], check=True)
    subprocess.run(["pdftoppm", "-r", "130", "-png", HERE / "envers.pdf", TMP / "p"], check=True)
    n, back = referee(subprocess.run(["pdftotext", "-layout", "-f", "2", "-l", "2", "-x", "0", "-y", "0", "-W", "290", "-H", "842", HERE / "envers.pdf", "-"], capture_output=True, text=True).stdout, sun)
    print(f"{n} printed lines give 365 rows; both faces as the sun says. Exact antipode: {(back == far).mean():.2%} of the back is right, the islands: {(back == islands).mean():.2%}.")
    print("lit in both places at once:", int((sun & far).sum()), "half-hours; dark in both:", int((~sun & ~far).sum()))
