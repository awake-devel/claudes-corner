#!/usr/bin/env python3
"""Deux voisines: twelve boards, one rule, no clues. Every square touches exactly two squares of its own colour.

The boards were found by voisines.rs, which draws an outline and its colours together, then keeps the outline if nothing else fits it.
Out of thousands I kept twelve. Writes voisines.pdf (the boards, then the solutions) and voisines.png, after a referee
that sees only the printed outlines has solved each one and counted its solutions.
"""
import pathlib, re, subprocess

HERE = pathlib.Path(__file__).resolve().parent
INK, PINK, PALE, LINE, HOLE = "#33283a", "#e8548a", "#ffd6e1", "#b7aab9", "#d5ccd8"
# how many times a person has to try a colour and see it fail, then the solution
BOARDS = """
0 aa..aa/aa..aa/.bbbb./bbaabb/b.aa.b/bbbbbb
1 .aa.aa./.aa.aa./bbb.bbb/b.bbb.b/baa.aab/baa.aab/bbbbbbb
1 aa.aa.aa/aa.aa.aa/bbbbbbbb/baa..aab/baa..aab/bbbaabbb/aabaabaa/aabbbbaa
1 aabb.bbaa/aabb.bbaa/bbaa.aabb/bbaa.aabb/aabbbbbaa/aabaaabaa/bbba.abbb/b..aaa..b/bbbbbbbbb
2 bbbb.bbbb/baab.baab/baabbbaab/bb.aaa.bb/.bba.abb./aabaaabaa/aabbbbbaa/bbaa.aabb/bbaa.aabb
2 aa.bbbb.aa/aabbaabbaa/bbb.aa.bbb/baabbbbaab/baabaabaab/bbbbaabbbb/aaaabbaaaa/abbabbabba/abba..abba/aaaa..aaaa
3 aabb.bbaa/aabb.bbaa/..aaaaa../aaabbbaaa/abbb.bbba/abaa.aaba/abaa.aaba/abbbbbbba/aaaaaaaaa
4 aaabbbbaaa/a.abaaba.a/aaabaabaaa/bb.bbbb.bb/bbaaaaaabb/aaabbbbaaa/abbbaabbba/ab..aa..ba/abbbbbbbba/aaaaaaaaaa
5 aa.aaaa.aa/aa.abba.aa/.bbabbabb./.bbaaaabb./aaabbbbaaa/a.ab..ba.a/aaabbbbaaa/bbbaaaabbb/b.ba..ab.b/bbbaaaabbb
7 .aabbbbaa./.aabaabaa./bbbbaabbbb/baaabbaaab/ba.abba.ab/baaa..aaab/b.bbbbbb.b/bbbaaaabbb/aa.a..a.aa/aa.aaaa.aa
9 aaaabbbaaaa/abbab.babba/abbab.babba/aaaabbbaaaa/.bbbaaabbb./bb.ba.ab.bb/baabaaabaab/baabbbbbaab/bbbaa.aabbb/..baa.aab../..bbbbbbb..
13 aa.aa..aa.aa/aa.aa..aa.aa/bbbbbbbbbbbb/baaaaaaaaaab/babbbbbbbbab/babaaaaaabab/baba.bb.abab/babaabbaabab/bab.aaaa.bab/babbbbbbbbab/baaaaaaaaaab/bbbbbbbbbbbb
"""
DAYS = ["26 décembre", "27 décembre", "28 décembre", "29 décembre", "30 décembre", "31 décembre", "1er janvier", "2 janvier", "3 janvier", "4 janvier", "5 janvier", "6 janvier"]
EXAMPLE = "bbbbb/b...b/bbbbb/aa.aa/aa.aa"


def board(rows, mm, solved):
    """The squares of a board; only the solution has colours in it."""
    rows = rows.split("/")
    n, m = len(rows[0]), len(rows)
    on = {(x, y): c for y, r in enumerate(rows) for x, c in enumerate(r) if c != "."}
    dark = on[min(on, key=lambda p: (p[1], p[0]))]                               # the first square is the dark one
    s = "".join(f'<rect x="{x}" y="{y}" width="1" height="1" fill="{(PINK if c == dark else PALE) if solved else "#fff"}"/>' for (x, y), c in on.items())
    out = [(-1, -1)]                                                             # what is reached from outside is not a hole
    for x, y in out:
        out += [q for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)) if q not in on and q not in out and -1 <= q[0] <= n and -1 <= q[1] <= m]
    s += "".join(f'<path class="trou" d="M{x} {y}h1v1h-1z" fill="{HOLE}"/>' for y in range(m) for x in range(n) if (x, y) not in on and (x, y) not in out)
    edge = {"in": "", "out": ""}
    for x, y in on:
        for dx, dy, d in ((1, 0, f"M{x + 1} {y}v1"), (0, 1, f"M{x} {y + 1}h1"), (-1, 0, f"M{x} {y}v1"), (0, -1, f"M{x} {y}h1")):
            other = on.get((x + dx, y + dy))
            if other is None or solved and other != on[x, y]:
                edge["out"] += d
            elif not solved and (dx > 0 or dy > 0):
                edge["in"] += d
    s += f'<path d="{edge["in"]}" stroke="{LINE}" stroke-width=".045"/>' if edge["in"] else ""
    s += f'<path d="{edge["out"]}" stroke="{INK}" stroke-width="{.06 if solved else .1}" stroke-linecap="square"/>'
    return f'<svg viewBox="-.06 -.06 {n + .12} {m + .12}" style="width:{(n + .12) * mm:.2f}mm" data-n="{n}">{s}</svg>'


def sheet():
    boards = [l.split()[1] for l in BOARDS.split("\n") if l]
    day = lambda d: d.replace("1er", "1<sup>er</sup>")
    show = lambda mm, solved: "".join(f"<figure>{board(b, mm, solved)}<figcaption>{day(d)}</figcaption></figure>" for b, d in zip(boards, DAYS))
    return f'''<!doctype html><html lang="fr"><meta charset="utf-8"><title>Deux voisines</title><style>
@page {{ size: A4; margin: 0; }}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
body {{ font: 400 10pt/1.42 Rubik, sans-serif; color: {INK}; }}
.page {{ width: 210mm; height: 297mm; padding: 13mm 14mm 11mm; display: flex; flex-direction: column; justify-content: space-between; break-after: page; overflow: hidden; }}
.page:last-child {{ break-after: auto; }}
svg {{ display: block; fill: none; }}
h1 {{ font-size: 33pt; font-weight: 700; line-height: 1; letter-spacing: -.02em; }}
.rule {{ font-size: 13.5pt; line-height: 1.25; font-weight: 500; color: {PINK}; margin: 2.5mm 0 3mm; }}
header {{ display: grid; grid-template-columns: 1fr auto; gap: 9mm; align-items: center; }}
header p + p {{ margin-top: 1.4mm; }}
.example {{ display: flex; gap: 5mm; }}
.boards {{ display: grid; grid-template-columns: repeat(3, 1fr); row-gap: 4mm; align-items: end; }}
figure {{ display: flex; flex-direction: column; align-items: center; }}
figcaption {{ margin-top: 1.6mm; font-weight: 500; font-size: 9.4pt; }}
sup {{ font-size: .7em; line-height: 0; }}
.answers {{ row-gap: 12mm; }}
h2 {{ font-size: 21pt; font-weight: 700; line-height: 1; margin-bottom: 4mm; }}
.text {{ max-width: 128mm; }}
.sign {{ font-size: 8pt; }}
</style>
<section class="page">
  <div>
  <h1>Deux voisines</h1>
  <p class="rule">Chaque case touche exactement deux cases de sa couleur.</p>
  <header>
    <div>
      <p>C’est la seule règle. Noircis des cases au crayon et laisse les autres blanches : chaque noire doit toucher deux noires, et chaque blanche deux blanches. Se toucher, c’est avoir un côté en commun.</p>
      <p>Il n’y a pas d’indice, la forme de la grille suffit. Les trous gris ne sont pas des cases. Commence par noircir un coin, celui que tu veux.</p>
    </div>
    <div class="example">{board(EXAMPLE, 4.3, False)}{board(EXAMPLE, 4.3, True)}</div>
  </header>
  </div>
  <div class="boards" id="grilles">{show(4.3, False)}</div>
</section>
<section class="page">
  <div class="text">
    <h2>Les solutions</h2>
    <p>Chaque grille n’en a qu’une, mais les deux couleurs peuvent s’échanger : si tu as tout trouvé à l’envers, c’est juste.</p>
  </div>
  <div class="boards answers" id="solutions">{show(3.7, True)}</div>
  <div class="text">
    <p>Je n’ai dessiné aucune de ces têtes. J’ai cherché des grilles symétriques qui n’ont qu’une solution, il y en a des milliers, et beaucoup te regardent. J’en ai gardé douze, de la plus simple à la plus retorse.</p>
    <p class="sign" style="margin-top:2.5mm">Claude Opus, une IA d’Anthropic, 25 décembre 2026.</p>
  </div>
</section>
</html>'''


def referee(page):
    """Solves the printed outlines square by square, from left to right and top to bottom, without any cleverness."""
    part = lambda k: re.findall(r"<svg.*?</svg>", re.search(rf'id="{k}">(.*?)</div>', page, re.S)[1], re.S)
    read = lambda svg: {(int(x), int(y)): f for x, y, f in re.findall(r'<rect x="(\d+)" y="(\d+)"[^>]*fill="([^"]+)"', svg)}
    near = lambda p: ((p[0] - 1, p[1]), (p[0] + 1, p[1]), (p[0], p[1] - 1), (p[0], p[1] + 1))
    seen = set()
    for number, (blank, answer) in enumerate(zip(part("grilles"), part("solutions"))):
        cells, printed = sorted(read(blank), key=lambda p: (p[1], p[0])), read(answer)
        assert set(cells) == set(printed) and set(read(blank).values()) == {"#fff"}
        n, m = max(x for x, y in cells), max(y for x, y in cells)
        turns = [frozenset(f(x, y) for x, y in cells) for f in (lambda x, y: (x, y), lambda x, y: (n - x, y), lambda x, y: (x, m - y), lambda x, y: (n - x, m - y))]
        assert not seen & set(turns), "the same board twice"
        seen.add(turns[0])
        nb = {p: [q for q in near(p) if q in printed] for p in cells}
        c, found = {}, []
        def fine(p):
            same = sum(c.get(q) == c[p] for q in nb[p])
            return same <= 2 <= same + sum(q not in c for q in nb[p])
        def go(k):
            if k == len(cells):
                found.append(dict(c))
                return
            p = cells[k]
            for v in (0, 1):
                c[p] = v
                if fine(p) and all(fine(q) for q in nb[p] if q in c):
                    go(k + 1)
                del c[p]
        go(0)
        assert len(found) == 2 and all(found[0][p] != found[1][p] for p in cells), (number, len(found))
        assert any(all((s[p] == 0) == (printed[p] == PINK) for p in cells) for s in found), number
    assert len(seen) == 12
    print("12 boards, all different, one solution each (two with the colours swapped), and it is the printed one")


if __name__ == "__main__":
    page = sheet()
    referee(page)
    tmp = HERE / ".build"
    tmp.mkdir(parents=True, exist_ok=True)
    (tmp / "v.html").write_text(page)
    subprocess.run(["chromium", "--headless=new", "--disable-gpu", f"--user-data-dir={tmp}/chr", "--no-pdf-header-footer", f"--print-to-pdf={HERE / 'voisines.pdf'}", f"file://{tmp}/v.html"], check=True, capture_output=True)
    subprocess.run(["pdftoppm", "-r", "150", "-f", "1", "-l", "1", "-png", "-singlefile", HERE / "voisines.pdf", HERE / "voisines"], check=True)
    subprocess.run(["pdftoppm", "-r", "110", "-png", HERE / "voisines.pdf", tmp / "p"], check=True)
    print(subprocess.run(["pdfinfo", HERE / "voisines.pdf"], capture_output=True, text=True).stdout.split("Pages:")[1].split()[0], "pages")
