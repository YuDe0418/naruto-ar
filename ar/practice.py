"""Live input arbitration for free, guided and direct-cast modes."""

from enum import Enum

from core import ZH
from core.detector import Stabilizer
from ar.casting import Session, Spell, LAUNCH


class Mode(Enum):
    FREE = "自由"
    GUIDE = "引導"
    DEMO = "展示"


SIGNS = (*ZH[:12], "十字")
SEQUENCES = {
    Spell.CLONE: (12,),
    Spell.CHANGE: (10, 11, 7),
    Spell.LIGHTNING: (1, 3, 8),
    Spell.SUMMON: (11, 10, 9, 8, 7),
    Spell.FIRE: (5, 7, 8, 11, 6, 2),
    Spell.PHOENIX: (0, 2, 10, 1, 3, 2),
}
FIRST_SIGN = {pattern[0]: spell for spell, pattern in SEQUENCES.items()}
# Each current sequence has a distinct first seal. Lock that route so an
# incorrect intermediate seal cannot cast a different technique.
assert len(FIRST_SIGN) == len(SEQUENCES)
TIMEOUT = 10.0
SAMPLE_GAP = 0.30


class Practice(Session):
    def __init__(self, mode=Mode.FREE, model="11n"):
        self.mode = mode
        self.guide = Spell.CLONE
        self.model = model
        self.status = "載入中"
        self.model_error = False
        self.stable = Stabilizer()
        self.stamp = None
        self.stamped_at = -100.0
        self.palm_armed = True
        self.palms_enabled = True
        self.lowered = None
        self.auto_sphere = False
        self.clear()
        super().__init__()

    def clear(self, release=False):
        self.route = None
        self.progress = 0
        self.advanced = None
        self.detected = None
        self.confidence = 0.0
        self.sampled = None
        self.palm_at = self.palm_seen = self.palm_side = None
        if release:
            self.stable = Stabilizer()
        else:
            # Keep the latch across a cast. A held last sign cannot recast.
            self.stable.label = None
            self.stable.elapsed = 0.0

    def stop(self):
        self.auto_sphere = False
        self.clear()
        super().stop()

    def reset(self):
        self.stop()
        self.stamp = None
        self.until = 0.0

    def switch(self, mode, now):
        if self.busy:
            return
        self.reset()
        self.clear(release=True)
        self.mode = mode
        self.info(mode.value + "模式", now, 1.2)

    def choose(self, spell, now, audio):
        if self.busy or self.mode == Mode.FREE:
            return
        audio.select()
        if self.mode == Mode.GUIDE:
            self.reset()
            self.clear(release=True)
            self.guide = spell
            if spell == Spell.CHANGE and self.background is None:
                self.info("請先按 B 拍空景", now)
        else:
            self.select(spell, now, audio.intro(spell))

    def capture(self, now):
        if not self.busy:
            self.reset()
            super().capture(now)

    @property
    def goal(self):
        return self.guide if self.mode == Mode.GUIDE else self.route

    @property
    def accepts_seals(self):
        return not self.busy and (
            self.mode == Mode.FREE or (self.mode == Mode.GUIDE and self.guide in SEQUENCES)
        )

    def special(self, spell):
        if self.busy or self.progress:
            return False
        if self.mode == Mode.GUIDE:
            return self.guide == spell
        return self.mode == Mode.FREE or spell == Spell.MOON

    @property
    def tracker(self):
        if self.busy:
            return super().tracker
        eyes = self.eyes_enabled and self.special(Spell.MOON)
        if self.palms_enabled and self.special(Spell.SPHERE):
            return "idle" if eyes else "palm"
        return "eyes" if eyes else ""

    def expire(self, now):
        if self.advanced is not None and now - self.advanced >= TIMEOUT:
            self.reset()
            self.info("10 秒未進展，已重置結印", now, 1.6)
            return True
        return False

    def seal(self, label, score, stamp, now, audio):
        if not self.accepts_seals or self.expire(now) or now - stamp > SAMPLE_GAP:
            return
        if self.sampled is not None and stamp <= self.sampled:
            return
        if self.sampled is None or stamp - self.sampled > SAMPLE_GAP:
            self.stable.label = None
            self.stable.since = stamp
        self.detected, self.confidence, self.sampled = label, score, stamp
        event = self.stable.update(label, stamp)
        if event is None:
            return
        goal = self.goal or FIRST_SIGN.get(event)
        if goal not in SEQUENCES or event != SEQUENCES[goal][self.progress]:
            return
        if goal == Spell.CHANGE and self.background is None:
            self.info("變身前請按 B 拍空景", now, 4)
            return
        self.route = goal
        self.progress += 1
        self.wink_since = self.lit_eye = self.palm_at = None
        self.stamp, self.stamped_at = event, now
        self.advanced = now
        self.until = 0.0
        audio.stamp(self.progress)
        if self.progress == len(SEQUENCES[goal]):
            self.clear()
            self.select(goal, now, audio.intro(goal))

    def idle_sample(self, faces, hands, stamp):
        if self.special(Spell.MOON) and self.eyes_enabled:
            self.observe(faces[0] if faces else None, stamp)
        if not self.special(Spell.SPHERE) or self.wink_since is not None:
            self.palm_at = None
            return
        # Overlapping hands (especially Snake) can look like one open hand.
        # Let a recent first seal finish its 0.4 s dwell before arming a sphere.
        if self.mode == Mode.FREE and (
            len(hands) > 1
            or (self.detected in FIRST_SIGN and abs(stamp - self.sampled) <= SAMPLE_GAP)
        ):
            self.palm_at = None
            return
        palm = max(
            (p for p in hands if p.opened and not p.closed),
            key=lambda p: (self.palm_at is not None and p.side == self.palm_side, p.size),
            default=None,
        )
        if palm is None:
            self.palm_at = None
            if self.lowered is None:
                self.lowered = stamp
            elif stamp - self.lowered >= 0.35:
                self.palm_armed = True
            return
        self.lowered = None
        if not self.palm_armed:
            return
        if (
            self.palm_at is None
            or self.palm_side != palm.side
            or stamp - self.palm_seen > SAMPLE_GAP
        ):
            self.palm_at = stamp
            self.palm_side = palm.side
        self.palm_seen = stamp
        if stamp - self.palm_at >= 0.35:
            start = self.palm_at
            self.clear()
            self.select(Spell.SPHERE, start)
            self.auto_sphere = True
            self.palm_armed = False
            super().track([palm], stamp)
            self.started = start

    def track(self, targets, now):
        if self.auto_sphere and self.age(now) < LAUNCH:
            targets = [p for p in targets if p.opened or p.closed]
        super().track(targets, now)

    def tick(self, now, frame=None):
        self.expire(now)
        if self.auto_sphere and self.age(now) < LAUNCH and now - self.last_seen > SAMPLE_GAP:
            self.stop()
            self.info("請重新張開手掌，讓手腕入鏡", now, 2)
        super().tick(now, frame)
