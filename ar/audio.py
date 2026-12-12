"""Synthesized taiko, plucked strings and effect layers. No streamed audio."""

import os
from time import monotonic

import numpy as np
import pygame as pg

from ar.casting import ARTS, Spell, LAUNCH, IMPACT, WINK_HOLD
from ar.audio_pack import AudioPack, ROOT, JAPANESE, RATE, HANDS

TAU = 2 * np.pi


def times(seconds):
    return np.arange(round(RATE * seconds)) / RATE


def noise(rng, t, hz):
    return np.interp(
        t * hz, np.arange(int(t[-1] * hz) + 2), rng.standard_normal(int(t[-1] * hz) + 2)
    )


def score():
    rng = np.random.default_rng(332)
    beat = 60 / 144
    mix = np.zeros(round(beat * 64 * RATE))

    def add(start, sound):
        pos = round(start * beat * RATE) % len(mix)
        end = min(len(mix), pos + len(sound))
        mix[pos:end] += sound[: end - pos]
        if end < pos + len(sound):
            mix[: pos + len(sound) - end] += sound[end - pos :]

    t = times(0.65)
    drum = (np.sin(TAU * (63 * t - 2.4 * np.exp(-48 * t))) + 0.46 * np.sin(TAU * 92 * t)) * np.exp(
        -8 * t
    ) + 0.55 * noise(rng, t, 5400) * np.exp(-65 * t)
    rim = (0.65 * np.sin(TAU * 267 * t) + 0.4 * noise(rng, t, 8500)) * np.exp(-23 * t)
    scale = np.array([146.83, 164.81, 174.61, 220, 261.63, 293.66, 329.63, 349.23, 440])
    motifs = [
        [0, 3, 2, 0, 5, 3, 2, 1],
        [0, 3, 5, 7, 6, 5, 3, 2],
        [4, 5, 7, 8, 7, 5, 4, 3],
        [2, 3, 5, 2, 1, 3, 1, 0],
    ]
    for bar in range(16):
        b = bar * 4
        for hit in (0, 1.5, 2, 3.5) if bar % 4 != 3 else (0, 1, 2, 2.5, 3, 3.5, 3.75):
            add(b + hit, drum * (0.58 if hit == 0 else 0.33))
        for hit in (1, 3):
            add(b + hit, 0.38 * rim)
        root = scale[[0, 0, 4, 2][bar % 4]] / 2
        u = times(4 * beat)
        add(b, 0.18 * np.sin(TAU * root * u) * np.minimum(1, 24 * u) * np.exp(-1.6 * u))
        for i, n in enumerate(motifs[bar % 4]):
            f = scale[n] * (2 if bar % 8 >= 4 else 1)
            phase = TAU * (f * t - 0.04 * np.exp(-80 * t))
            pluck = sum(np.sin(phase * k) * np.exp(-(7 + 3 * k) * t) / k for k in range(1, 8))
            add(b + i * 0.5, 0.24 * pluck)
            add(b + i * 0.5 + 0.75, 0.06 * pluck)
        if bar >= 4:
            for j, n in enumerate(([5, 7], [8, 7], [5, 3], [2, 1])[bar % 4]):
                u = times(beat * 2)
                env = np.sin(np.pi * u / (2 * beat)) ** 0.65
                phase = TAU * (2 * scale[n] * u + 0.09 * np.sin(34 * u))
                add(
                    b + 2 * j,
                    0.112
                    * env
                    * (np.sin(phase) + 0.2 * np.sin(phase * 2) + 0.1 * noise(rng, u, 3500)),
                )
    return np.tanh(mix)


def effect(key):
    rng = np.random.default_rng(18 + key)
    t = times({0: 0.18, 8: 0.55, 9: 1.6, 5: 3.25, 6: 4.4, 7: 2, 3: 2}.get(key, 1.35))
    s = np.zeros_like(t)
    grit = noise(rng, t, 9800)
    wind = noise(rng, t, 430)
    if key in (3, 7):
        if key == 3:
            s = grit * (0.08 + np.maximum(0, noise(rng, t, 30)) ** 3 * 0.09) + 0.18 * np.sin(
                TAU * (1700 * t + 65 * np.sin(t * 19))
            )
        else:
            s = 0.26 * wind + sum(
                0.1 * np.sin(TAU * (f * t + 0.65 * np.sin(38 * t))) for f in (115, 173, 230, 460)
            )
    elif key in (5, 6):
        multi = key == 6
        for i in range(7 if multi else 1):
            u = t - 0.55 - i * 0.275
            dt = u - (1.04 if multi else 1.48)
            s += np.where(u > 0, (0.4 * wind + 0.12 * grit) * np.exp(-np.maximum(0, u) * 2.3), 0)
            s += np.where(
                dt > 0,
                (wind + 0.19 * grit + np.sin(TAU * (57 * dt - 1.7 * np.exp(-32 * abs(dt)))))
                * np.exp(-np.maximum(0, dt) * 4.3),
                0,
            )
    elif key == 0:
        s = (np.sin(TAU * 805 * t) + grit) * np.exp(-36 * t)
    elif key == 9:
        s = (0.35 * wind + 0.28 * np.sin(TAU * (92 * t + 72 * t * t))) * t
    else:
        s = (0.65 * wind + 0.16 * grit + np.sin(TAU * (51 * t - 3 * np.exp(-24 * t)))) * np.exp(
            -4 * t
        )
        if key == 4:
            s += 0.38 * np.sin(TAU * 590 * t) * np.exp(-1.6 * t)
        if key == 8:
            s += 0.5 * grit * np.exp(-9 * t)
        if key == 2:
            s += 0.26 * np.sin(TAU * (320 * t + 300 * t * t)) * np.exp(-3 * t)
    fade = np.minimum(1, np.minimum(t, t[-1] - t) * 65)
    return np.tanh(s) * fade


def cinematic(key):
    """Charge, lunar strike and a rushing projectile with a timed sub-bass impact."""
    rng = np.random.default_rng(key)
    t = times({10: WINK_HOLD, 11: 3.4, 12: 2.0}[key])
    wind = noise(rng, t, 580)
    if key == 10:
        progress = t / WINK_HOLD
        ambient = 0.17 * wind + 0.35 * np.sin(TAU * (52 * t + 6 * t * t))
        bell = 0.16 * np.sin(TAU * (335 * t + 13 * t * t)) * (0.5 + 0.5 * np.sin(9 * t))
        sound = (ambient + bell) * (0.14 + 0.86 * progress**1.4)
    elif key == 11:
        body = np.sin(TAU * (42 * t - 4 * np.exp(-25 * t))) * np.exp(-2.5 * t)
        chime = sum(
            0.11 * np.sin(TAU * f * t) * np.exp(-t * (0.8 + f / 1800)) for f in (213, 319, 434, 863)
        )
        sound = 0.55 * body + 0.39 * wind * np.exp(-2 * t) + chime
    else:
        d = t - (IMPACT - LAUNCH)
        whoosh = (0.28 * wind + 0.11 * np.sin(TAU * (308 * t + 95 * t * t))) * np.exp(-abs(d) * 2.4)
        boom = (
            np.sin(TAU * (48 * d - 2.7 * np.exp(-31 * abs(d))))
            + 0.57 * wind
            + 0.22 * noise(rng, t, 4700)
        )
        sound = whoosh + np.where(d >= 0, boom * np.exp(-3.4 * np.maximum(d, 0)), 0.0)
    return np.tanh(sound) * np.minimum(1.0, np.minimum(t, t[-1] - t) * 36)


class Audio:
    """One channel per voice, transition, sustained sound and music bed."""

    def __init__(self, muted=False, *, preview=False, root=ROOT, japanese=JAPANESE):
        self.muted = muted
        self.level = 70
        self.active = self.started = None
        self.problem = ""
        self.channels = []
        self.preview_start = None
        self.last_update = None
        self.duck = 1.0
        self.pack = None
        try:
            pg.mixer.init(RATE, -16, 2, 512, allowedchanges=0)
            pg.mixer.set_num_channels(8)
            self.channels = [pg.mixer.Channel(i) for i in range(8)]
            self.music, self.voice, self.loop, self.outro, self.click, *self.shots = self.channels
            self.effects = [make_sound(effect(i)) for i in range(10)]
            beat = times(0.23)
            self.stamps = [
                make_sound(
                    (0.56 * np.sin(TAU * beat * f) + 0.12 * np.sin(TAU * beat * f * 2.01))
                    * np.exp(-22 * beat)
                    + 0.52
                    * np.sin(TAU * (103 * beat - 1.4 * np.exp(-74 * beat)))
                    * np.exp(-39 * beat)
                )
                for f in (440, 494, 587, 659, 740, 880)
            ]
            self.effects.extend(make_sound(cinematic(i)) for i in (10, 11, 12))
            self.pack = AudioPack(self.effects, root, japanese)
            if not preview:
                self.music.play(make_sound(score()), -1)
            self.volume()
        except (pg.error, ValueError) as exc:
            self.channels = []
            self.problem = "音訊裝置無法使用"
            print(self.problem, exc)
            return
        if self.pack.errors or self.pack.warnings:
            self.problem = "部分音軌無法載入，請檢查音訊管理器"
            for line in self.pack.report():
                print(line)

    def volume(self, delta=0):
        self.level = max(0, min(100, self.level + delta))
        if delta:
            self.muted = False
        if not self.channels:
            return
        master = 0 if self.muted else self.level * 0.01
        weights = (0.32 * self.duck, 1.0, 0.46, 0.60, 0.52, 0.54, 0.47, 0.47)
        for channel, weight in zip(self.channels, weights):
            channel.set_volume(master * weight)

    def select(self):
        if self.channels:
            self.click.play(self.effects[0])
            self.volume()

    def stamp(self, step):
        if self.channels:
            self.click.play(self.stamps[step - 1])

    def intro(self, spell):
        # Align the last syllable with the smoke burst or projectile launch.
        # Keep hands responsive and leave combined clips on their original timeline.
        if (
            not self.channels
            or spell in HANDS
            or spell == Spell.MOON
            or self.pack.get(spell, "mix")
        ):
            return 0.0
        call = self.pack.get(spell, "voice")
        if not call:
            return 0.0
        offset = 0.55 if spell in (Spell.FIRE, Spell.PHOENIX) else 0.0
        return max(0.0, min(2.6, call.get_length() - offset - 0.06))

    def _begin(self, spell, started, intro):
        self.lead = intro
        self.outro.stop()
        self.active, self.started = spell, started
        self.looped = False
        self.shot_index = -1
        self.launched = False
        if spell == Spell.MOON:
            self.shots[0].play(self.pack.get(spell, "charge"))
            self.volume()
            return
        combined = self.pack.get(spell, "mix")
        self.mix_duration = combined.get_length() if combined else 0.0
        voice = combined or self.pack.get(spell, "voice")
        if voice:
            self.voice.play(voice)
        # The generated fire effects already contain the launch and impact timeline.
        # An imported fire clip represents a single projectile, cued below.
        self.fire_clip = (
            not combined
            and spell in (Spell.FIRE, Spell.PHOENIX)
            and (spell, "effect") in self.pack.custom
        )
        self.play_effect = not combined and not self.fire_clip
        self.volume()

    def _advance(self, elapsed):
        if elapsed < self.lead:
            return
        age = elapsed - self.lead
        spell = self.active
        if spell == Spell.MOON:
            if age >= WINK_HOLD and not self.launched:
                self.launched = True
                self.shots[0].stop()
                mixed = self.pack.get(spell, "mix")
                voice = mixed or self.pack.get(spell, "voice")
                if voice:
                    self.voice.play(voice)
                if not mixed:
                    self.shots[0].play(self.pack.get(spell, "effect"))
                self.volume()
            return
        if spell == Spell.SPHERE and age >= LAUNCH:
            if not self.launched:
                self.launched = True
                self.loop.stop()
                self.shots[0].stop()
                self.shots[1].play(self.pack.get(spell, "launch"))
                self.outro.play(self.pack.get(spell, "release"))
                self.volume()
            return
        if self.play_effect:
            self.shots[0].play(self.pack.get(spell, "effect"))
            self.play_effect = False
            self.volume()
        if self.fire_clip and age >= 0.55:
            index = min(6, int((age - 0.55 + 1e-6) / 0.275)) if spell == Spell.PHOENIX else 0
            if index > self.shot_index:
                self.shot_index = index
                self.shots[index % len(self.shots)].play(self.pack.get(spell, "effect"))
                self.volume()
        if spell in HANDS and not self.looped:
            delay = 2.0 if spell == Spell.SPHERE else 0.0
            if spell == Spell.LIGHTNING and (spell, "voice") in self.pack.custom:
                delay = min(0.67, self.pack.get(spell, "voice").get_length() * 0.8)
            if age >= max(delay, self.mix_duration):
                self.loop.play(self.pack.get(spell, "loop"), -1, fade_ms=65)
                self.looped = True
                self.volume()

    def _finish(self, release=True):
        spell = self.active
        self.active = self.started = None
        for channel in (self.voice, self.loop, *self.shots):
            channel.stop()
        if spell == Spell.SPHERE and self.launched:
            self.outro.stop()
            return
        if spell == Spell.MOON and not self.launched:
            return
        if release and spell:
            self.outro.play(self.pack.get(spell, "release"))
            self.volume()

    def _sync(self, spell, started, now, intro=0.0, effect_age=None):
        if not self.channels:
            return
        if (spell, started) != (self.active, self.started):
            if self.active:
                self._finish(release=not spell)
            if spell:
                self._begin(spell, started, intro)
        if self.active:
            self._advance(max(0.0, now - self.started) if effect_age is None else effect_age)
        # Time-based ramp also works with slow or irregular camera frame rates.
        dt = max(0.0, now - self.last_update) if self.last_update is not None else 1.0
        self.last_update = now
        duck = max(0.26, self.duck - dt * 9.0) if spell else min(1.0, self.duck + dt * 2.1)
        if duck != self.duck:
            self.duck = duck
            self.volume()

    def update(self, state, now):
        self._sync(
            state.spell if state.started is not None else None,
            state.started,
            now,
            state.intro,
            state.age(now) if state.spell == Spell.MOON else None,
        )

    def stop_preview(self):
        self.preview_start = None
        self.active = self.started = None
        for channel in self.channels[1:]:
            channel.stop()

    def audition(self, spell, role):
        self.stop_preview()
        sound = self.pack.get(spell, role)
        if not sound:
            return False
        self.voice.play(sound)
        self.volume()
        return True

    def preview_cast(self, spell):
        self.stop_preview()
        self.preview_start = monotonic()
        intro = self.intro(spell)
        self.preview_duration = (
            ARTS[spell].duration or (7.0 if spell == Spell.MOON else 5.0)
        ) + intro
        self._sync(spell, self.preview_start, self.preview_start, intro)

    def preview_tick(self):
        if self.preview_start is not None:
            now = monotonic()
            if now - self.preview_start < self.preview_duration:
                self._sync(self.active, self.preview_start, now)
                return True
            self._sync(None, None, now)
            self.preview_start = None
        return any(ch.get_busy() for ch in self.channels[1:])


def make_sound(samples):
    mono = np.clip(samples * 27000, -32767, 32767).astype(np.int16)
    return pg.sndarray.make_sound(np.stack((mono, mono), axis=1))


def audit():
    """Check every asset using SDL's dummy driver, without camera or speakers."""
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    try:
        audio = Audio(preview=True)
        if not audio.channels:
            return 1
        for line in audio.pack.report():
            print(line)
        return int(bool(audio.pack.errors or audio.pack.warnings))
    finally:
        pg.mixer.quit()
