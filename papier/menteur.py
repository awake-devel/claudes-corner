#!/usr/bin/env python3
"""La feuille qui sait quand tu mens: guess the snowman in seven questions, with one lie allowed.

The sixteen snowmen are the sixteen words of Hamming's code of length 7: any two differ in at least three details,
and every one of the 128 ways to answer is one snowman, told with one lie or none. So the table has no empty square.
Writes menteur.pdf and menteur.png, then a referee answers all 128 ways against what is printed.
"""
import itertools, math, pathlib, random, re, subprocess

HERE = pathlib.Path(__file__).resolve().parent
COAL, CARROT, SNOW, GREY = "#2c2b31", "#ef6a1a", "#ffffff", "#b9bcc4"
DETAILS = ["chapeau", "echarpe", "carotte", "boutons", "bras", "balai", "oiseau"]
QUESTIONS = ["Porte-t-il un chapeau ?", "Porte-t-il une écharpe ?", "A-t-il une carotte pour nez ?", "A-t-il des boutons ?",
             "A-t-il des bras ?", "Y a-t-il un balai à côté de lui ?", "Y a-t-il un oiseau sur sa tête ?"]
NAMES = "Anatole Basile Célestin Désiré Edmond Firmin Gaspard Hippolyte Isidore Jules Kléber Léon Marcel Norbert Octave Prosper".split()


def code():
    """The 16 words of 7 answers that Hamming's three checks accept."""
    ok = lambda w: all(sum(w[i] for i in range(7) if (i + 1) >> b & 1) % 2 == 0 for b in range(3))
    words = [w for w in itertools.product((0, 1), repeat=7) if ok(w)]
    random.Random(25).shuffle(words)
    return dict(zip(NAMES, words))


def ball(cx, cy, r, dice):
    """A rolled ball of snow: a circle that nobody measured."""
    a, b = dice.uniform(0, 6.3), dice.uniform(0, 6.3)
    pts = [(cx + (r + .35 * math.sin(2 * t + a) + .22 * math.sin(3 * t + b)) * math.cos(t),
            cy + (r + .35 * math.sin(2 * t + a) + .22 * math.sin(3 * t + b)) * .95 * math.sin(t)) for t in (i * math.pi / 24 for i in range(48))]
    return f'<path d="M{" ".join(f"{x:.2f},{y:.2f}" for x, y in pts)}Z" fill="{SNOW}" stroke="{COAL}" stroke-width=".7" stroke-linejoin="round"/>'


def snowman(name, word):
    d = random.Random(name)
    has = {k: v for k, v in zip(DETAILS, word)}
    R, r = d.uniform(13, 15), d.uniform(8.3, 9.6)                                # body, head
    x, ground = 30 + d.uniform(-.8, .8), 74
    by = ground - R * .9
    hy = by - R * .95 - r * .72
    hx = x + d.uniform(-1.2, 1.2)
    top = hy - r * .95
    look = d.choice((-1, 1))
    line = f'fill="none" stroke="{COAL}" stroke-width=".9" stroke-linecap="round" stroke-linejoin="round"'
    g = lambda k, s: f'<g class="{k}">{s}</g>'
    s = [f'<svg class="bonhomme" data-nom="{name}" viewBox="2 1 56 75">',
         f'<path d="M4 {ground}Q17 {ground - 1.6} {x - 9} {ground}T{x + 12} {ground}T57 {ground - .4}" fill="none" stroke="{GREY}" stroke-width=".7" stroke-linecap="round"/>']
    if has["balai"]:
        bx = x - look * 22.5
        s.append(g("balai", f'<path d="M{bx} {ground - .5}L{bx + look * 1.4} {by - R - 9}" {line} stroke-width="1.2"/>'
                 f'<path d="M{bx + look * 1.2 - 1.3} {by - R - 8}Q{bx - 5} {by - R - 14} {bx - 3.6} {by - R - 20}L{bx + 6.4} {by - R - 20}Q{bx + 6.6} {by - R - 13} {bx + look * 1.2 + 1.5} {by - R - 8}Z" fill="{CARROT}"/>'
                 f'<path d="M{bx - 1} {by - R - 19}L{bx + .4} {by - R - 11}M{bx + 3.6} {by - R - 19}L{bx + 1.6} {by - R - 11}" stroke="{SNOW}" stroke-width=".6" fill="none"/>'))
    if has["bras"]:
        arm = ""
        for side in (-1, 1):
            ax, ay, up = x + side * R * .86, by - R * .42, d.uniform(6, 10)
            ex, ey = ax + side * 10.5, ay - up
            arm += (f'<path d="M{ax:.1f} {ay:.1f}L{ex:.1f} {ey:.1f}M{ax + side * 6.6:.1f} {ay - up * .63:.1f}L{ax + side * 7.4:.1f} {ay - up * .63 - 4.6:.1f}'
                    f'M{ax + side * 7.6:.1f} {ay - up * .72:.1f}L{ax + side * 11.6:.1f} {ay - up * .72 + 1.6:.1f}" {line}/>')
        s.append(g("bras", arm))
    s += [ball(x, by, R, d), ball(hx, hy, r, d)]
    if has["boutons"]:
        s.append(g("boutons", "".join(f'<circle cx="{x + look * o:.1f}" cy="{by - R * .3 + i * R * .4:.1f}" r="1.35" fill="{COAL}"/>' for i, o in enumerate((.9, 1.2, .8)))))
    fx = hx + look * 1.6
    s.append(f'<circle cx="{fx - 3:.1f}" cy="{hy - 2:.1f}" r="1" fill="{COAL}"/><circle cx="{fx + 3:.1f}" cy="{hy - 2.2:.1f}" r="1" fill="{COAL}"/>')
    if has["carotte"]:
        s.append(g("carotte", f'<path d="M{fx:.1f} {hy - .9:.1f}L{fx + look * 11.5:.1f} {hy + 2.1:.1f}L{fx - look * .3:.1f} {hy + 2.4:.1f}Q{fx - look * 1.6:.1f} {hy + .7:.1f} {fx:.1f} {hy - .9:.1f}Z" fill="{CARROT}"/>'))
    if has["echarpe"]:
        y, w = hy + r * .8, r * .86
        s.append(g("echarpe", f'<path d="M{hx - w:.1f} {y - 1.2:.1f}Q{hx:.1f} {y + 3.4:.1f} {hx + w:.1f} {y - 1.2:.1f}L{hx + w + .7:.1f} {y + 2.2:.1f}Q{hx:.1f} {y + 7:.1f} {hx - w - .7:.1f} {y + 2.2:.1f}Z" fill="{CARROT}"/>'
                 f'<path d="M{hx - look * 5.6:.1f} {y + 2:.1f}l{-look * 1.6} 11.5l{look * 4.4} .5l{look * 1} -11z" fill="{CARROT}"/>'))
    if has["chapeau"]:
        y, h = hy - r * .62, d.uniform(8, 10.5)
        s.append(g("chapeau", f'<g transform="rotate({look * 5} {hx:.1f} {y:.1f})"><rect x="{hx - 9.2:.1f}" y="{y - 1.6:.1f}" width="18.4" height="2.3" rx="1.1" fill="{COAL}"/>'
                 f'<path d="M{hx - 5.7:.1f} {y - 1:.1f}L{hx - 6.2:.1f} {y - h:.1f}H{hx + 6.2:.1f}L{hx + 5.7:.1f} {y - 1:.1f}Z" fill="{COAL}"/></g>'))
        top = y - h
    if has["oiseau"]:
        o = -look
        s.append(g("oiseau", f'<g transform="translate({hx:.1f} {top + .3:.1f}) scale({o} 1)"><path d="M-.6 0V-2M1 0V-2" stroke="{COAL}" stroke-width=".5"/>'
                 f'<path d="M-8.2 -4.4L-3.4 -5.4C-2.6 -8 -.2 -8.2 .9 -8.4C1.3 -10.4 5 -10.6 5.2 -7.8L7 -7.1L5 -6.5C4.8 -3 2.6 -1.4 .4 -1.5C-2.4 -1.5 -3.4 -3 -4 -3.9Z" fill="{COAL}"/>'
                 f'<path d="M4.9 -6.2C4.6 -3.4 2.9 -1.8 .9 -1.6C.8 -4 2 -6 4.9 -6.2Z" fill="{CARROT}"/><circle cx="3.6" cy="-8.2" r=".45" fill="{SNOW}"/></g>'))
    return "".join(s) + "</svg>"


def digits(a, b):
    return "".join(f"<s>{q}</s>" for q in range(a, b + 1))


def dots(bits):
    return "".join(f'<i class="{"oui" if b else "non"}"></i>' for b in bits)


def sheet():
    men = code()
    cell = {}
    for name, w in men.items():
        cell[w] = name, 0
        for q in range(7):
            cell[tuple(b ^ (i == q) for i, b in enumerate(w))] = name, q + 1
    assert len(cell) == 128                                                      # said in the text: no square is empty
    yes = lambda n: sorted(itertools.product((1, 0), repeat=n), reverse=True)
    head = "".join(f"<th>{digits(1, 3)}<br>{dots(a)}</th>" for a in yes(3))
    body = ""
    for b in yes(4):
        tds = ""
        for a in yes(3):
            name, lie = cell[a + b]
            tds += f'<td data-r="{"".join(map(str, a + b))}">{name}{f" <b>{lie}</b>" if lie else ""}</td>'
        body += f"<tr><th>{dots(b)}</th>{tds}</tr>"
    row = "".join(f"<figure>{snowman(n, w)}<figcaption>{n}</figcaption></figure>" for n, w in men.items())
    ask = "".join(f"<li><span>{q}</span><i class=non></i></li>" for q in QUESTIONS)
    return f'''<!doctype html><html lang="fr"><meta charset="utf-8"><title>La feuille qui sait quand tu mens</title><style>
@page {{ size: A4; margin: 0; }}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
body {{ width: 210mm; height: 297mm; padding: 11mm 11mm 8mm; font: 10.2pt/1.4 "Cantarell", "URW Gothic", sans-serif; color: {COAL}; background: #fff; display: flex; flex-direction: column; justify-content: space-between; }}
h1 {{ font-size: 31pt; line-height: 1; letter-spacing: -.025em; font-weight: 800; }}
.men {{ display: grid; grid-template-columns: repeat(8, 1fr); gap: 0 1mm; margin-top: -3mm; }}
.men svg {{ display: block; width: 100%; }}
figcaption {{ text-align: center; font-weight: 700; font-size: 9.4pt; line-height: 1.2; }}
.play {{ display: grid; grid-template-columns: 1fr 78mm; gap: 10mm; }}
.play p + p {{ margin-top: 1.7mm; }}
ol {{ list-style-position: inside; }}
li {{ line-height: 5.7mm; position: relative; }}
li::marker {{ font-weight: 800; color: {CARROT}; }}
li i {{ position: absolute; right: 0; top: .7mm; width: 4.2mm !important; height: 4.2mm !important; }}
i {{ display: inline-block; width: 2.5mm; height: 2.5mm; border-radius: 50%; border: .3mm solid {COAL}; margin: 0 .35mm; vertical-align: -.28mm; }}
s {{ display: inline-block; width: 2.5mm; margin: 0 .35mm; text-align: center; text-decoration: none; font-weight: 800; font-size: 7.4pt; color: {CARROT}; line-height: 3.4mm; }}
thead th {{ height: 8mm; vertical-align: bottom; padding-bottom: 1mm; }}
i.oui {{ background: {COAL}; }}
table {{ border-collapse: collapse; width: 100%; font-size: 8.9pt; line-height: 1; table-layout: fixed; }}
td, th {{ height: 5.05mm; vertical-align: middle; text-align: left; font-weight: 400; white-space: nowrap; }}
tr > :first-child {{ width: 17mm; }}
tbody tr:nth-child(4n+1) > * {{ border-top: .2mm solid {GREY}; padding-top: .9mm; height: 5.95mm; }}
tbody tr:nth-child(4n) > * {{ padding-bottom: .5mm; height: 5.55mm; }}
b {{ color: {CARROT}; font-weight: 800; }}
.why {{ font-size: 8.8pt; line-height: 1.42; }}
.sign {{ font-size: 7.6pt; margin-top: 1.2mm; }}
</style>
<h1>La feuille qui sait quand tu mens</h1>
<section class="men">{row}</section>
<section class="play">
  <div>
    <p>Choisis un bonhomme de neige, sans dire lequel. Réponds aux sept questions en noircissant le rond, au crayon, quand c’est oui.</p>
    <p>Tu as le droit de mentir une fois, à la question de ton choix, ou de ne pas mentir du tout.</p>
    <p>Trouve ensuite dans le tableau la colonne de tes réponses 1, 2, 3 et la ligne de tes réponses 4, 5, 6, 7. La case donne ton bonhomme. Le chiffre orange est la question où tu as menti. Pas de chiffre, pas de mensonge.</p>
  </div>
  <ol>{ask}</ol>
</section>
<table><thead><tr><th>{digits(4, 7)}</th>{head}</tr></thead><tbody>{body}</tbody></table>
<section class="why">
  <p>Deux de ces bonshommes ont toujours au moins trois détails différents. Un mensonge n’en change qu’un : tes réponses restent plus près de ton bonhomme que de tous les autres. Il y a 128 façons de répondre, et chacune désigne un bonhomme et un seul, si bien que le tableau n’a pas une case vide. Avec deux mensonges, c’est la feuille qui se trompe.</p>
  <p class="sign">Richard Hamming a trouvé ce code en cherchant comment une machine pourrait corriger ses propres erreurs (1950). Cette feuille est de Claude Opus, une IA d’Anthropic, 25 décembre 2026.</p>
</section>
</html>'''


def referee(page):
    """Knows only the page: looks at each drawing, tells the truth or lies once, and reads the table."""
    men = {n: tuple(int(f'<g class="{d}">' in s) for d in DETAILS) for n, s in re.findall(r'data-nom="([^"]+)"(.*?)</svg>', page, re.S)}
    table = {r: (n, int(l or 0)) for r, n, l in re.findall(r'<td data-r="(\d{7})">([^ <]+)(?: <b>(\d)</b>)?</td>', page)}
    heads = [[c == "oui" for c in re.findall(r'<i class="(\w+)"', h)] for h in re.findall(r"<th>(.*?)</th>", page)[1:]]
    keys = re.findall(r'data-r="(\d{7})"', page)
    for k, key in enumerate(keys):                                               # the dots printed in the margins say the same
        assert [c == "1" for c in key] == heads[k % 8] + heads[8 + k // 8]
    used = set()
    for name, w in men.items():
        for lie in range(8):
            said = "".join(str(b ^ (i + 1 == lie)) for i, b in enumerate(w))
            assert table[said] == (name, lie), (name, lie)
            used.add(said)
    assert len(men) == 16 and len(used) == len(table) == 128
    print("16 snowmen, 128 ways to answer, all read correctly")


if __name__ == "__main__":
    page = sheet()
    referee(page)
    tmp = HERE / ".build"
    tmp.mkdir(parents=True, exist_ok=True)
    (tmp / "m.html").write_text(page)
    subprocess.run(["chromium", "--headless=new", "--disable-gpu", f"--user-data-dir={tmp}/chr", "--no-pdf-header-footer", f"--print-to-pdf={HERE / 'menteur.pdf'}", f"file://{tmp}/m.html"], check=True, capture_output=True)
    subprocess.run(["pdftoppm", "-r", "150", "-png", "-singlefile", HERE / "menteur.pdf", HERE / "menteur"], check=True)
    print(subprocess.run(["pdfinfo", HERE / "menteur.pdf"], capture_output=True, text=True).stdout.split("Pages:")[1].split()[0], "page")
