"""State shared by live and offscreen effects. No graphics context required."""

from collections import deque
from dataclasses import dataclass

from ar.casting import LAUNCH, Spell

TIERS = {"low": (0.50, 192), "medium": (0.75, 512), "high": (1.0, 1024)}


class Quality:
    """Reduce only the effects budget after sustained load during an active cast."""

    def __init__(self, level="medium"):
        self.set(level)

    def set(self, level):
        self.scale, self.limit = TIERS[level]
        self.level = level
        self.elapsed = self.frames = 0

    def sample(self, dt, active):
        if not active or dt <= 0 or dt > 0.5:
            self.elapsed = self.frames = 0
            return
        self.elapsed += dt
        self.frames += 1
        if self.elapsed >= 1.25:
            if self.frames / self.elapsed < 27 and self.level != "low":
                self.set("low" if self.level == "medium" else "medium")
            self.elapsed = self.frames = 0

    def size(self, size):
        return tuple(max(1, round(n * self.scale)) for n in size)


@dataclass
class Look:
    particles: float = 1.0
    glow: float = 1.0
    brightness: float = 1.0
    size: float = 1.0


class Trail:
    def __init__(self):
        self.samples = deque(maxlen=48)

    def update(self, now, point):
        q = self.samples
        if q and (now < q[-1][0] or now - q[-1][0] > 0.22):
            q.clear()
        if not q or now > q[-1][0]:
            q.append((now, point))
        while now - q[0][0] > 0.155:
            q.popleft()
        return tuple(
            min(q, key=lambda sample: abs(now - delay - sample[0]))[1]
            for delay in (0.04, 0.09, 0.145)
        )


def contraction(state, now):
    if state.spell not in (Spell.SPHERE, Spell.LIGHTNING) or state.fist is None:
        return 1.0
    if state.spell == Spell.SPHERE and state.age(now) >= LAUNCH:
        return 1.0
    u = min(1.0, max(0.0, (now - state.fist) / 0.32))
    return 1.0 - u * u * (3.0 - 2.0 * u)
