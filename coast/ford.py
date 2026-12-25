#!/usr/bin/env python3
"""Finds the best way on foot from the mainland to the Île aux Fougères: the path whose lowest point is highest.

path(h) returns the cells from the last one on the mainland to the first one on the island. Takes a few seconds.
"""
import heapq
import pathlib
import numpy as np

ISLAND = (421, 574)         # a cell of the island, row then column
SHORE = 5.0


def path(h):
    H, W = h.shape
    land = h >= SHORE

    def flood(start):
        seen, todo = {start}, [start]
        while todo:
            y, x = todo.pop()
            for v in range(max(0, y - 1), min(H, y + 2)):
                for u in range(max(0, x - 1), min(W, x + 2)):
                    if land[v, u] and (v, u) not in seen:
                        seen.add((v, u))
                        todo.append((v, u))
        return seen

    main, island = flood((250, 510)), flood(ISLAND)
    assert ISLAND not in main and land[ISLAND]
    best, came = {c: (99.0, 0.0) for c in main}, {}
    heap = [(-99.0, 0.0, *c) for c in main]
    heapq.heapify(heap)
    while heap:                                         # highest low point first, then the shortest
        low, d, y, x = heapq.heappop(heap)
        if (-low, -d) != best[y, x]:
            continue
        if (y, x) in island:
            out = [(y, x)]
            while out[-1] not in main:
                out.append(came[out[-1]])
            return out[::-1]
        for v in range(max(0, y - 1), min(H, y + 2)):
            for u in range(max(0, x - 1), min(W, x + 2)):
                new = (min(-low, float(h[v, u])), -(d + float(np.hypot(v - y, u - x))))
                if (v, u) not in main and new > best.get((v, u), (-1e9, 0)):
                    best[v, u], came[v, u] = new, (y, x)
                    heapq.heappush(heap, (-new[0], -new[1], v, u))


if __name__ == "__main__":
    h = np.load(pathlib.Path(__file__).with_name("terrain.npz"))["h"]
    p = path(h)
    d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(np.array(p), axis=0).T))]) * 75
    for c, m in zip(p, d):
        print(c, f"{m:5.0f} m  {h[c]:.2f}")
    print(f"lowest point {min(h[c] for c in p):.3f} m")
