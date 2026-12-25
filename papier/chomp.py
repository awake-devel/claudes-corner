"""Chomp on a bar of chocolate: which positions are lost for the one who must eat, and how few of them a sheet needs.

A position is the number of squares left in each row, longest first. Row 0, column 0 is the bad square.
Eating the square (r, c) takes everything below it and to its right as well.
"""
import functools, random


def eat(p, r, c):
    return tuple(n if i < r else min(n, c) for i, n in enumerate(p))


def moves(p):
    return [(r, c) for r, n in enumerate(p) for c in range(n)]


@functools.lru_cache(None)
def lost(p):
    """True if the player to move will lose against someone who never slips. Nothing left: the other one just ate the bad square."""
    if not sum(p):
        return False
    return not any(lost(eat(p, *m)) for m in moves(p))


def replies(p):
    """The positions the paper may leave after p, all lost for whoever plays next."""
    return sorted({q for q in (eat(p, *m) for m in moves(p)) if sum(q) and lost(q)})


def closure(first, pick):
    """Every position the reader can meet, and the paper's answer to each thing they can leave."""
    answer, seen, todo = {}, {first}, [first]
    while todo:
        p = todo.pop()
        for m in moves(p):
            left = eat(p, *m)
            if sum(left) and left not in answer:
                q = answer[left] = pick(left, seen)
                if q not in seen:
                    seen.add(q)
                    todo.append(q)
    return seen, answer


def smallest(rows, cols, tries=4000, seed=1843):
    """The fewest boxes found, by many random strategies that prefer boxes already on the sheet."""
    rng, best = random.Random(seed), None
    for first in replies((cols,) * rows):
        for _ in range(tries):
            weight = {}
            def pick(left, seen):
                r = replies(left)
                old = [q for q in r if q in seen]
                return min(old or r, key=lambda q: weight.setdefault(q, rng.random() * (1 + sum(q))))
            seen, answer = closure(first, pick)
            if best is None or len(seen) < len(best[1]):
                best = first, seen, answer
    return best


if __name__ == "__main__":
    for rows, cols in ((3, 4), (3, 5), (4, 5), (4, 6), (5, 6), (3, 8)):
        first, seen, answer = smallest(rows, cols, 300)
        print(rows, cols, "positions", len({tuple(p) for p in answer}), "boxes", len(seen), "first", first, "choices", replies((cols,) * rows))
