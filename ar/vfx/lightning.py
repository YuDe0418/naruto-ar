"""Deterministic, palm-local Chidori channels for the instanced HDR pass."""

from cmath import rect
from functools import lru_cache
from math import pi
from random import Random

import numpy as np

PERIOD = 0.24
WRIST = 5  # Anchors 0..4 are the five fingertips.


@lru_cache(maxsize=1)
def patterns():
    """Prepare more than one preview loop up front to keep refreshes off the CPU."""
    return tuple(discharge(i) for i in range(37))


def fracture(rng, start, end, steps, jitter):
    """Unequal midpoint displacement. Keep the ends and every branch junction exact."""
    points = [start, end]
    for _ in range(steps):
        split = [start]
        for a, b in zip(points, points[1:]):
            v = b - a
            normal = 1j * v / max(abs(v), 1e-6)
            bend = rng.choice((-1, 1)) * rng.uniform(0.32, 1.0) * jitter
            split.extend((a + v * rng.uniform(0.32, 0.68) + normal * bend, b))
        points = split
        jitter *= 0.56
    return points


def discharge(index):
    """One burst, ordered so dropping detail never changes the main silhouette.

    Each row stores endpoints, their leader arrival times and taper widths,
    then anchor, strike delay, local cooling offset and return-stroke strength.
    Lengths use palm spans for the wrist frame and tip distances for finger arcs.
    """
    rng = Random(7103 + index)
    tiers = ([], [], [])

    def channel(points, width, begin, end, delay, anchor=WRIST, tier=0):
        n = len(points) - 1
        echo = rng.uniform(0.57, 1.0)
        taper = 0.60 if anchor < WRIST and begin == 0 else 0.86
        w = width
        for i, (a, b) in enumerate(zip(points, points[1:])):
            if i % 3 == 0:
                cooling = rng.uniform(-0.034, 0.045)
            u, v = i / n, (i + 1) / n
            next_w = width * (1 - taper * v) * rng.uniform(0.74, 1.4)
            tiers[tier].append(
                (
                    a.real,
                    a.imag,
                    b.real,
                    b.imag,
                    begin + u * (end - begin),
                    begin + v * (end - begin),
                    w,
                    next_w,
                    anchor,
                    delay,
                    cooling,
                    echo,
                )
            )
            w = next_w

    def bolt(angle, length, width, delay, primary=False):
        steps = 6 if primary else 5
        path = fracture(rng, 0j, rect(length, angle), steps, length * 0.18)
        channel(path, width, 0, 0.066, delay)
        sides = rng.choice((-1, 1))
        for j, at in enumerate((14, 26, 36, 48) if primary else (10, 20)):
            u = at / (1 << steps)
            theta = angle + sides * (-1) ** j * rng.uniform(0.52, 1.32)
            extent = length * (1 - 0.65 * u) * rng.uniform(0.32, 0.58)
            start = path[at]
            fork = fracture(rng, start, start + rect(extent, theta), steps - 2, extent * 0.22)
            arrival = 0.066 * u
            channel(fork, width * (0.7 - u * 0.38), arrival, 0.083, delay, tier=int(j > 1))
            tip = fork[len(fork) // 2]
            twig = fracture(
                rng, tip, tip + rect(extent * 0.49, theta - sides * 0.96), 3, extent * 0.09
            )
            channel(
                twig, width * 0.31, (arrival + 0.083) / 2, 0.09, delay, tier=1 + int(j % 2 == 0)
            )

    # A long strike, a shorter counter-arc and a return path down the forearm.
    side = rng.choice((-1, 1))
    bolt(pi + side * rng.uniform(0.30, 1.58), rng.uniform(3.05, 3.8), 1.0, 0.0, True)
    bolt(pi - side * rng.uniform(0.85, 1.85), rng.uniform(1.55, 2.42), 0.61, 0.098)
    bolt(rng.uniform(-0.19, 0.19), rng.uniform(2.36, 3.1), 0.76, 0.048)

    # Finger conductors contact the live tips. Only two jump past them each burst.
    live = rng.sample(range(5), 2)
    for finger in range(5):
        path = fracture(rng, 0j, 1 + 0j, 3, 0.12)
        delay = rng.uniform(0.0, 0.083)
        width = 0.59 if finger in live else 0.35
        channel(path, width, 0, 0.031, delay, finger)
        if finger in live:
            jump = 1 + rect(rng.uniform(0.32, 0.68), rng.uniform(-1.15, 1.15))
            channel(fracture(rng, 1 + 0j, jump, 3, 0.11), 0.45, 0.031, 0.056, delay, finger)
            arc = 1 + (jump - 1) * complex(0.23, 0.54)
            channel(fracture(rng, 1 + 0j, arc, 3, 0.06), 0.29, 0.031, 0.047, delay, finger, 1)

    # Short, irregular filaments curl back into the charged air around the palm.
    for i in range(6):
        theta = rng.uniform(-pi, pi)
        bend = rect(rng.uniform(0.46, 1.01), theta)
        end = rect(rng.uniform(0.28, 0.72), theta + side * 0.95)
        path = fracture(rng, 0j, bend, 3, 0.14) + fracture(rng, bend, end, 3, 0.16)[1:]
        channel(path, rng.uniform(0.38, 0.68), 0, 0.049, i * 0.022, tier=i // 2)

    low, medium, high = map(len, tiers)
    counts = low, low + medium, low + medium + high
    return np.array(tiers[0] + tiers[1] + tiers[2], dtype="f4"), counts
