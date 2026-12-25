#!/usr/bin/env python3
"""The tide at Veillée, from the real moon and sun.

Harmonic prediction. The constants are close to those of Brest, written from memory, so the hours are those of
a Breton coast. The heights are scaled so that the lowest tide of nineteen years is 0 and the highest reaches
the coastline of the chart (5 m).

  height(t)    metres above chart datum, t in Unix seconds (number or array)
  extremes(a, b)   [(t, height, "PM" or "BM")] between two instants
  openings(level, a, b)   [(start, end, lowest height)] while the sea is below a level
"""
import numpy as np

HIGH = 5.0
FORD = 0.99          # the ford to the Île aux Fougères, measured in terrain.npz by ford.py
# name: Doodson numbers (T, s, h, p, N', p1), constant in degrees, amplitude (m), Greenwich phase lag
WAVES = {
    "M2":  ((2, -2, 2, 0, 0, 0), 0, 2.05, 109), "S2": ((2, 0, 0, 0, 0, 0), 0, 0.75, 148),
    "N2":  ((2, -3, 2, 1, 0, 0), 0, 0.415, 90), "K2": ((2, 0, 2, 0, 0, 0), 0, 0.21, 146),
    "2N2": ((2, -4, 2, 2, 0, 0), 0, 0.055, 72), "nu2": ((2, -3, 4, -1, 0, 0), 0, 0.08, 86),
    "L2":  ((2, -1, 2, -1, 0, 0), 180, 0.07, 100), "T2": ((2, 0, -1, 0, 0, 1), 0, 0.044, 140),
    "K1":  ((1, 0, 1, 0, 0, 0), 90, 0.064, 75), "O1": ((1, -2, 1, 0, 0, 0), -90, 0.068, 324),
    "P1":  ((1, 0, -1, 0, 0, 0), -90, 0.022, 66), "Q1": ((1, -3, 1, 1, 0, 0), -90, 0.02, 280),
}


def astro(t):
    """Mean longitudes in degrees: T (hour angle of the mean sun), s, h, p, N, p1."""
    d = np.asarray(t, float) / 86400 - 10957.5          # days from J2000
    c = d / 36525
    return (360 * ((d + 0.5) % 1), 218.3165 + 481267.8813 * c, 280.4665 + 36000.7698 * c,
            83.3532 + 4069.0137 * c, 125.0445 - 1934.1363 * c, 282.9373 + 1.7195 * c)


def raw(t):
    T, s, h, p, N, p1 = astro(t)
    n = np.radians(N)
    cos, sin = np.cos(n), np.sin(n)
    lunar = (1 - 0.037 * cos, -2.1 * sin)
    node = {"M2": lunar, "N2": lunar, "2N2": lunar, "nu2": lunar, "L2": lunar,
            "K2": (1.024 + 0.286 * cos, -17.7 * sin), "K1": (1.006 + 0.115 * cos, -8.9 * sin),
            "O1": (1.009 + 0.187 * cos, 10.8 * sin), "Q1": (1.009 + 0.187 * cos, 10.8 * sin)}
    y = 0
    for name, (k, c, amp, g) in WAVES.items():
        f, u = node.get(name, (1, 0))
        # T counts from midnight, so the hour angle of the sun is T + 180; for two cycles a day that is a full turn.
        v = k[0] * (T + 180) + k[1] * s + k[2] * h + k[3] * p - k[4] * N + k[5] * p1 + c
        if k[0] == 1:
            v = v - 180
        y = y + f * amp * np.cos(np.radians(v + u - g))
    return y


def _scale():
    t = np.arange(1735689600, 1735689600 + 19 * 31557600, 600.0)       # 2025 to 2043
    y = raw(t)
    return y.min(), y.max()


LOW_RAW, HIGH_RAW = _scale()


def height(t):
    return (raw(t) - LOW_RAW) * HIGH / (HIGH_RAW - LOW_RAW)


def extremes(a, b):
    t = np.arange(a - 600, b + 660, 60.0)
    y = height(t)
    out = []
    for i in np.where((y[1:-1] - y[:-2]) * (y[2:] - y[1:-1]) <= 0)[0] + 1:
        if a <= t[i] < b:
            out.append((float(t[i]), float(y[i]), "PM" if y[i] > y[i - 1] or y[i] > y[i + 1] else "BM"))
    return out


def openings(level, a, b):
    t = np.arange(a, b, 60.0)
    y = height(t)
    m = np.concatenate([[False], y < level, [False]])
    i = np.where(m[1:] != m[:-1])[0]
    return [(float(t[s]), float(t[e - 1]), float(y[s:e].min())) for s, e in zip(i[::2], i[1::2])]
