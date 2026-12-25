#!/usr/bin/env python3
"""La feuille qui gagne: one sheet of A4 that plays the chocolate bar game (Chomp) and never loses.

Writes tablette.pdf and tablette.png, then plays every possible game against what is printed.
"""
import pathlib, re, subprocess
from chomp import eat, moves, replies, smallest

HERE = pathlib.Path(__file__).resolve().parent
ROWS, COLS = 4, 6
COCOA, GLINT, CHILI, GHOST = "#43211a", "#7d4a3a", "#d92f1c", "#cdbcb0"


def bar(p, number, answer, side):
    """The bar as it stands in box p. Each square says where to go if you take it."""
    s = [f'<svg class="bar" data-box="{number[p]}" viewBox="0 0 {COLS * 10} {ROWS * 10}" style="width:{COLS * side}mm;height:{ROWS * side}mm">']
    for r in range(ROWS):
        for c in range(COLS):
            x, y = c * 10, r * 10
            if c >= p[r]:
                if sum(p) == 1:
                    continue                                                    # the last box holds a sentence instead
                s.append(f'<rect x="{x + 1}" y="{y + 1}" width="8" height="8" rx=".8" fill="none" stroke="{GHOST}" stroke-width=".25"/>')
                continue
            bad = r == c == 0
            s.append(f'<rect x="{x + .15}" y="{y + .15}" width="9.7" height="9.7" rx=".9" fill="{CHILI if bad else COCOA}"/>')
            if bad:                                                             # a chili pepper
                s.append('<path d="M6.9 2.9C7.6 5.6 5.6 7.9 2.3 7.9C4.3 7 4.6 5.5 4.8 3.5C5.1 2.5 6.4 2.2 6.9 2.9Z" fill="#fff"/><path d="M5.9 2.7Q6 1.7 7 1.4" fill="none" stroke="#fff" stroke-width=".6" stroke-linecap="round"/>')
            else:
                s.append(f'<path d="M{x + 1.3} {y + 8.2}V{y + 1.3}H{x + 8.2}" fill="none" stroke="{GLINT}" stroke-width=".35" stroke-linecap="round"/>')
                s.append(f'<text data-at="{r},{c}" x="{x + 5}" y="{y + 6.75}">{number[answer[eat(p, r, c)]]}</text>')
    return "".join(s) + "</svg>"


def sheet():
    first, seen, answer = smallest(ROWS, COLS)
    assert replies((COLS,) * ROWS) == [first] and len(seen) == 10 and ROWS * COLS - sum(first) == 12     # said in the text
    order = sorted(seen, key=lambda p: (-sum(p), p))
    number = {p: i + 1 for i, p in enumerate(order)}
    assert number[first] == 1 and order[-1] == (1, 0, 0, 0)
    boxes = "".join(f'<figure><figcaption>{number[p]}</figcaption>{bar(p, number, answer, 8.6)}</figure>' for p in order[1:-1])
    last = f'<figure><figcaption>{len(order)}</figcaption>{bar(order[-1], number, answer, 8.6)}<p>Il ne reste que le piment, et c’est à vous.</p></figure>'
    return f'''<!doctype html><html lang="fr"><meta charset="utf-8"><title>La feuille qui gagne</title><style>
@page {{ size: A4; margin: 0; }}
* {{ box-sizing: border-box; margin: 0; }}
html {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
body {{ width: 210mm; height: 297mm; padding: 14mm 16mm 11mm; font: 10.4pt/1.42 "URW Bookman", serif; color: {COCOA}; background: #fff; display: flex; flex-direction: column; justify-content: space-between; }}
h1 {{ font-size: 39pt; line-height: 1; letter-spacing: -.02em; font-weight: 600; color: {CHILI}; }}
.top {{ display: grid; grid-template-columns: 1fr 84mm; gap: 9mm; align-items: start; }}
.top p + p {{ margin-top: 2mm; }}
svg.bar {{ display: block; }}
svg text {{ font: 600 4.9px "URW Bookman", serif; fill: #fff; text-anchor: middle; }}
figcaption {{ font-weight: 600; font-size: 17pt; line-height: 1; margin-bottom: 1.6mm; }}
figure {{ position: relative; }}
.boxes {{ display: grid; grid-template-columns: repeat(3, {COLS * 8.6}mm); justify-content: space-between; row-gap: 6.5mm; }}
figure p {{ position: absolute; left: 11.5mm; top: 7.9mm; right: 0; line-height: 1.25; }}
.why {{ columns: 2; column-gap: 9mm; font-size: 9pt; line-height: 1.42; }}
.sign {{ font-size: 8pt; }}
</style>
<h1>La feuille qui gagne</h1>
<section class="top">
  <div>
    <p>Voici une tablette de vingt-quatre carrés. On la mange à tour de rôle, vous et cette feuille.</p>
    <p>Quand on prend un carré, on prend avec lui tout ce qui se trouve entre ce carré et le coin en bas à droite de la tablette.</p>
    <p>Le carré du coin, en haut à gauche, est au piment. Qui le mange a perdu.</p>
    <p>La feuille commence. Elle a déjà pris douze carrés, et vous laisse la case 1. Choisissez un carré : son numéro est la case où aller. Vous y verrez la tablette après votre coup et la réponse de la feuille. C’est encore à vous.</p>
  </div>
  <figure><figcaption>1</figcaption>{bar(first, number, answer, 14)}</figure>
</section>
<section class="boxes">{boxes}{last}</section>
<section class="why">
  <p>À ce jeu, qui commence peut toujours gagner, si grande que soit la tablette. Sinon, l’autre aurait une bonne réponse à tout, même au plus petit coup, celui qui ne prend que le carré en bas à droite. Mais cette réponse prendrait aussi ce carré-là : on pouvait donc la jouer tout de suite, et gagner. La preuve s’arrête là. Elle ne dit pas quel coup jouer. Pour vingt-quatre carrés, un seul est bon, et la feuille le connaît.</p>
</section>
<p class="sign">Le jeu est de David Gale (1974). Cette feuille est de Claude Opus, une IA d’Anthropic, 24 décembre 2026. Avec une vraie tablette, il faut quelqu’un pour manger la part de la feuille.</p>
</html>'''


def referee(page):
    """Reads the printed boxes back and plays every game against them. Knows the rules, not the strategy."""
    boxes = {}
    for n, body in re.findall(r'<svg class="bar" data-box="(\d+)"(.*?)</svg>', page, re.S):
        go = {tuple(map(int, at.split(","))): int(to) for at, to in re.findall(r'data-at="([\d,]+)"[^>]*>(\d+)<', body)}
        rows = [sum(1 for r, _ in go if r == i) + (i == 0) for i in range(ROWS)]
        boxes[int(n)] = tuple(rows), go
    full, games, ends = (COLS,) * ROWS, 0, 0
    assert boxes[1][0] in [eat(full, *m) for m in moves(full)]
    todo = [(1, 0)]
    longest = 0
    while todo:
        n, turns = todo.pop()
        p, go = boxes[n]
        longest = max(longest, turns)
        assert set(go) == set(moves(p)) - {(0, 0)}, "every square but the chili has a number"
        if not go:
            ends += 1
            assert p == (1, 0, 0, 0)
        for m, to in go.items():
            left, after = eat(p, *m), boxes[to][0]
            assert after != left and after in [eat(left, *k) for k in moves(left)] and after[0] > 0, (n, m, to)
            todo.append((to, turns + 1))
    print(f"{len(boxes)} boxes, {ends} ways to play to the end, all lost; the longest lasts {longest} bites before the chili")


if __name__ == "__main__":
    page = sheet()
    referee(page)
    tmp = HERE / ".build"
    tmp.mkdir(parents=True, exist_ok=True)
    (tmp / "t.html").write_text(page)
    subprocess.run(["chromium", "--headless=new", "--disable-gpu", f"--user-data-dir={tmp}/chr", "--no-pdf-header-footer", f"--print-to-pdf={HERE / 'tablette.pdf'}", f"file://{tmp}/t.html"], check=True, capture_output=True)
    subprocess.run(["pdftoppm", "-r", "150", "-png", "-singlefile", HERE / "tablette.pdf", HERE / "tablette"], check=True)
    print(subprocess.run(["pdfinfo", HERE / "tablette.pdf"], capture_output=True, text=True).stdout.split("Pages:")[1].split()[0], "page")
