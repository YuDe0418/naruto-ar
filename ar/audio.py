"""Synthesized taiko, plucked strings and effect layers. No streamed audio."""

import os
from time import monotonic

import numpy as np
import pygame as pg

from ar.casting import ARTS, Spell, LAUNCH, IMPACT, WINK_HOLD
from ar.audio_pack import AudioPack, RATE, HANDS, _loop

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
    drum = (
        np.sin(TAU * (63 * t - 2.4 * np.exp(-48 * t))) + 0.46 * np.sin(TAU * 92 * t)
    ) * np.exp(-8 * t) + 0.55 * noise(rng, t, 5400) * np.exp(-65 * t)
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


FIRE_DELAY = 0.55
SHOT_INTERVAL = 0.275


def envelope(t, onset, decay, attack=0.006):
    age = np.maximum(0, t - onset)
    return np.minimum(1, age / attack) * np.exp(-decay * age)


def pan(signal, position):
    """Equal-power panning, with positions from -1 (left) to +1 (right)."""
    angle = (position + 1) * np.pi / 4
    return signal[:, None] * np.array([np.cos(angle), np.sin(angle)])


def fire_track(spell):
    """One PCM timeline keeps the seven launches aligned even between camera frames."""
    multi = spell == Spell.PHOENIX
    positions = (-0.68, 0.66, -0.28, 0.28, -0.66, 0.62, 0.0) if multi else (0.0,)
    travel = 1.04 if multi else 1.48
    rng = np.random.default_rng(200 + spell)
    mix = np.zeros((round((ARTS[spell].duration - FIRE_DELAY) * RATE), 2))
    t = times(travel + 1.14)
    hit = t - travel
    for i, position in enumerate(positions):
        wind = noise(rng, t, 520)
        crackle = noise(rng, t, 7600) * np.maximum(0, noise(rng, t, 41))
        pitch = 85 + i * 7 if multi else 58
        rush = np.sin(TAU * (pitch * t - 2.1 * np.exp(-62 * t)))
        attack = (0.65 * wind + 0.45 * rush + 0.16 * crackle) * envelope(t, 0, 9 if multi else 5)
        flame = (0.47 * wind + 0.14 * crackle) * np.exp(-abs(hit) * (4 if multi else 1.7))
        bass = np.sin(TAU * (pitch * 0.8 * hit - 2.4 * np.exp(-35 * abs(hit))))
        blast = (bass + 0.74 * wind + 0.29 * crackle) * envelope(t, travel, 7 if multi else 4.8)
        start = round(i * SHOT_INTERVAL * RATE)
        tail = mix[start : start + len(t)]
        sound = pan(attack, position * 0.2) + pan(flame + blast, position)
        sound *= np.minimum(1, np.minimum(t, t[-1] - t) * 85)[:, None]
        tail += sound[: len(tail)]
    return np.tanh(mix * (0.83 if multi else 1.25))


def hand_loop(spell):
    rng = np.random.default_rng(18 + spell)
    t = times(2.4)
    if spell == Spell.LIGHTNING:
        # A narrow whine and irregular short discharges above a quieter hum.
        grit = noise(rng, t, 10600)
        arcs = np.maximum(0, noise(rng, t, 38)) ** 2
        current = np.sin(TAU * (1550 * t + 3.8 * np.sin(103 * t) + 0.17 * np.sin(631 * t)))
        sound = (0.085 + 0.19 * arcs) * grit + 0.12 * current + 0.09 * np.sin(TAU * 119 * t)
    else:
        # Three rotating air bands drift in and out of phase.
        swirl = 0.24 * noise(rng, t, 570) * (1 + 0.48 * np.sin(37 * t))
        sound = swirl + sum(
            0.105 * np.sin(TAU * (f * t + 0.45 * np.sin(rate * t)))
            for f, rate in ((109, 21), (165, 30), (327, 43))
        )
    return np.tanh(sound)


def effect(spell):
    if spell in (Spell.FIRE, Spell.PHOENIX):
        return fire_track(spell)
    if spell == Spell.MOON:
        return cinematic(11)
    rng = np.random.default_rng(61 + spell)
    length = {Spell.SUMMON: 2.65, Spell.SPHERE: 2.08, Spell.LIGHTNING: 0.77}
    t = times(length.get(spell, 1.35))
    wind = noise(rng, t, 580)
    grit = noise(rng, t, 8100)
    thud = np.sin(TAU * (62 * t - 2.4 * np.exp(-34 * t)))
    if spell == Spell.CLONE:
        clouds = np.zeros((len(t), 2))
        for i, side in enumerate((-0.38, 0.38, -0.81, 0.81)):
            puff = noise(rng, t, 710) + 0.26 * grit + 0.61 * thud
            clouds += pan(puff * envelope(t, 0.035 + i * 0.059, 8), side)
        return np.tanh(clouds * 0.66)
    if spell == Spell.CHANGE:
        puff = 0.76 * wind + 0.22 * grit + 0.36 * np.sin(TAU * (261 * t + 312 * t * t))
        sound = puff * envelope(t, 0.04, 4.4) + (thud + 0.26 * wind) * envelope(t, 0.83, 14)
    elif spell == Spell.SUMMON:
        sound = (0.83 * wind + 0.21 * grit + thud) * envelope(t, 0.04, 3.8)
        for i, f in enumerate((293.66, 440, 587.33, 881.7)):
            sound += 0.19 * np.sin(TAU * f * t) * envelope(t, 0.12 * i, 1.63)
        sound += (0.4 * wind + 0.17 * grit) * envelope(t, 1.05, 2.8, 0.14)
    elif spell == Spell.LIGHTNING:
        sweep = np.sin(TAU * (530 * t + 1120 * t * t + 0.23 * np.sin(379 * t)))
        sound = (0.66 * grit + 0.4 * thud) * envelope(t, 0, 11)
        sound += (0.27 * sweep + 0.26 * grit) * envelope(t, 0.09, 2.8)
    else:  # Palm vortex rising into the sustained third second.
        rise = np.sin(TAU * (87 * t + 53 * t * t + 0.37 * np.sin(32 * t)))
        sound = (0.31 * wind + 0.21 * rise) * (0.22 + t * 0.42)
    return np.tanh(sound) * np.minimum(1, np.minimum(t, t[-1] - t) * 45)


def release_sound(spell):
    t = times(0.56)
    rng = np.random.default_rng(100 + spell)
    hz = {Spell.LIGHTNING: 7600, Spell.SPHERE: 710, Spell.MOON: 260}.get(spell, 1250)
    pitch = 48 + spell * 9
    sweep = np.sin(TAU * (pitch * t - 2 * np.exp(-28 * t)))
    air = noise(rng, t, hz)
    return np.tanh((0.43 * air + 0.42 * sweep) * envelope(t, 0, 9))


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
            0.11 * np.sin(TAU * f * t) * np.exp(-t * (0.8 + f / 1800))
            for f in (213, 319, 434, 863)
        )
        sound = 0.55 * body + 0.39 * wind * np.exp(-2 * t) + chime
    else:
        d = t - (IMPACT - LAUNCH)
        whoosh = (0.28 * wind + 0.11 * np.sin(TAU * (308 * t + 95 * t * t))) * np.exp(
            -abs(d) * 2.4
        )
        boom = (
            np.sin(TAU * (48 * d - 2.7 * np.exp(-31 * abs(d))))
            + 0.57 * wind
            + 0.22 * noise(rng, t, 4700)
        )
        sound = whoosh + np.where(d >= 0, boom * np.exp(-3.4 * np.maximum(d, 0)), 0.0)
    return np.tanh(sound) * np.minimum(1.0, np.minimum(t, t[-1] - t) * 36)


class Audio:
    """One channel per voice, transition, sustained sound and music bed."""

    def __init__(self, muted=False, *, preview=False):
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
            tap = times(0.18)
            grit = noise(np.random.default_rng(18), tap, 9800)
            self.tap = make_sound(np.tanh((np.sin(TAU * 805 * tap) + grit) * np.exp(-36 * tap)))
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
            tracks = {}
            for spell in Spell:
                tracks[spell, "effect"] = make_sound(effect(spell))
                tracks[spell, "release"] = make_sound(release_sound(spell))
                if spell in HANDS:
                    tracks[spell, "loop"] = _loop(make_sound(hand_loop(spell)))
            tracks[Spell.MOON, "charge"] = make_sound(cinematic(10))
            tracks[Spell.SPHERE, "launch"] = make_sound(cinematic(12))
            self.pack = AudioPack(tracks)
            if not preview:
                self.music.play(make_sound(score()), -1)
            self.volume()
        except (pg.error, ValueError) as exc:
            self.channels = []
            self.problem = "音訊裝置無法使用"
            print(self.problem, exc)
            return
        if self.pack.errors:
            self.problem = "部分合成語音無法載入，請檢查 ar/assets/ja"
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
            self.click.play(self.tap)
            self.volume()

    def stamp(self, step):
        if self.channels:
            self.click.play(self.stamps[step - 1])

    def intro(self, spell):
        # Align the last syllable with the smoke burst or projectile launch.
        if not self.channels or spell in HANDS or spell == Spell.MOON:
            return 0.0
        call = self.pack.get(spell, "voice")
        if not call:
            return 0.0
        offset = FIRE_DELAY if spell in (Spell.FIRE, Spell.PHOENIX) else 0.0
        return max(0.0, min(2.6, call.get_length() - offset - 0.06))

    def _begin(self, spell, started, intro):
        self.lead = intro
        self.outro.stop()
        self.active, self.started = spell, started
        self.looped = False
        self.play_effect = True
        self.launched = False
        if spell == Spell.MOON:
            self.shots[0].play(self.pack.get(spell, "charge"))
            self.volume()
            return
        voice = self.pack.get(spell, "voice")
        if voice:
            self.voice.play(voice)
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
                voice = self.pack.get(spell, "voice")
                if voice:
                    self.voice.play(voice)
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
        # Fire clips include every shot and impact from the first flash onward.
        if spell in (Spell.FIRE, Spell.PHOENIX) and age < FIRE_DELAY:
            return
        if self.play_effect:
            self.shots[0].play(self.pack.get(spell, "effect"))
            self.play_effect = False
            self.volume()
        if spell in HANDS and not self.looped:
            delay = 2.0 if spell == Spell.SPHERE else 0.0
            if spell == Spell.LIGHTNING:
                voice = self.pack.get(spell, "voice")
                delay = min(0.67, voice.get_length() * 0.8) if voice else 0.0
            if age >= delay:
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
    pcm = np.clip(samples * 27000, -32767, 32767).astype(np.int16)
    stereo = np.stack((pcm, pcm), axis=1) if pcm.ndim == 1 else pcm
    return pg.sndarray.make_sound(stereo)


def audit():
    """Check every asset using SDL's dummy driver, without camera or speakers."""
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    try:
        audio = Audio()
        if not audio.channels:
            return 1
        print(f"配樂、選單提示、{len(audio.stamps)} 段結印提示（程式合成）")
        for line in audio.pack.report():
            print(line)
        return int(bool(audio.pack.errors))
    finally:
        pg.mixer.quit()
