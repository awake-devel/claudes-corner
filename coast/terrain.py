#!/usr/bin/env python3
"""Makes the coast: hills, then rivers that cut them for a long time, then the sea comes up.

Writes terrain.npz: `h`, heights in metres above chart datum (the lowest tide), and `area`, how much
land drains through each cell.
"""
import heapq, pathlib
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
W, H, SEED = 640, 440, 1843
LOW = -38  # where the sea stood while the rivers were cutting
STEPS, K, CREEP = 12, 0.20, 0.18


def fbm(rng, beta, lo=0):
    """Noise with a power-law spectrum. beta: how much the big shapes dominate."""
    fy, fx = np.fft.fftfreq(2 * H)[:, None] * 2 * H, np.fft.rfftfreq(2 * W)[None] * 2 * W
    f = np.hypot(fy, fx * H / W)
    f[0, 0] = 1
    spec = (rng.normal(size=f.shape) + 1j * rng.normal(size=f.shape)) * f ** (-beta / 2) * (f > lo)
    a = np.fft.irfft2(spec, (2 * H, 2 * W))[:H, :W]
    return (a - a.mean()) / a.std()


def drain(z):
    """Priority flood from the sea and the border: visiting order, and the cell each cell drains into."""
    flat = z.ravel().tolist()
    n = W * H
    recv, seen, order, heap = list(range(n)), bytearray(n), [], []
    sea = z < LOW
    shore = np.ones_like(sea)
    shore[1:-1, 1:-1] = sea[1:-1, 1:-1] & ~(sea[:-2, 1:-1] & sea[2:, 1:-1] & sea[1:-1, :-2] & sea[1:-1, 2:])
    for i in np.flatnonzero(sea & ~shore).tolist():
        seen[i] = 1  # open water: nothing to do
    for i in np.flatnonzero(shore).tolist():
        seen[i] = 1
        heap.append((flat[i], i))
    heapq.heapify(heap)
    nb = (-1, 1, -W, W, -W - 1, -W + 1, W - 1, W + 1)
    while heap:
        lvl, i = heapq.heappop(heap)
        order.append(i)
        x = i % W
        for d in nb:
            j = i + d
            if 0 <= j < n and not seen[j] and abs(j % W - x) <= 1:
                seen[j] = 1
                recv[j] = i
                heapq.heappush(heap, (flat[j] if flat[j] > lvl else lvl + 1e-5, j))
    return order, recv


def erode(z, steps, k):
    """Stream-power erosion: big rivers cut deep, and slopes follow them down."""
    for _ in range(steps):
        order, recv = drain(z)
        flat, area = z.ravel().tolist(), [1.0] * (W * H)
        for i in reversed(order):
            if recv[i] != i:
                area[recv[i]] += area[i]
        for i in order:
            r = recv[i]
            if r != i:
                f = k * area[i] ** 0.45
                flat[i] = (flat[i] + f * flat[r]) / (1 + f) if flat[i] > flat[r] else flat[r] + 1e-4
        z = np.array(flat).reshape(H, W)
        for _ in range(2):  # soil creeps downhill
            p = np.pad(z, 1, mode="edge")
            z = z + CREEP * (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:] - 4 * z)
    return z, np.array(area).reshape(H, W)


def main():
    rng = np.random.default_rng(SEED)
    x, y = np.meshgrid(np.linspace(0, 1, W), np.linspace(0, 1, H))
    # Land to the north-east, open sea to the south-west.
    slope = (0.78 * x - 0.95 * y + 0.24) * 125 - 24
    z = slope + 34 * fbm(rng, 3.4, 1) + 7 * fbm(rng, 2.4, 6)
    z, area = erode(z, STEPS, K)
    z += 1.3 * fbm(rng, 2.9, 20) * np.interp(z, [-60, -25, 5, 15], [1, 2.4, 1.6, 0])  # shoals and rocks
    np.savez_compressed(HERE / "terrain.npz", h=z.astype(np.float32), area=area.astype(np.float32))


if __name__ == "__main__":
    main()
