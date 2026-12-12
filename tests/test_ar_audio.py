"""Audio-only integration checks use SDL's dummy driver and isolated overrides."""

import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import wave

from ar.casting import Spell, Session, Target

try:
    import pygame as pg
except ModuleNotFoundError:
    pg = None
else:
    from ar.audio import Audio
    from ar.audio_pack import AudioPack, JAPANESE, RATE, roles_for


@unittest.skipIf(pg is None, "音訊測試使用 .ar-venv")
class AudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env = patch.dict(os.environ, {"SDL_AUDIODRIVER": "dummy"})
        cls.env.start()
        cls.addClassCleanup(cls.env.stop)
        cls.addClassCleanup(pg.mixer.quit)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.audio = Audio(root=Path(cls.tmp.name))
        assert cls.audio.channels and not cls.audio.problem
        cls.call = JAPANESE / "clone.wav"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.a = self.audio
        self.a.stop_preview()
        self.a.muted = False
        self.a.level = 70
        self.a.last_update = None
        self.a.duck = 1.0
        self.a.volume()
        self.pack = AudioPack(self.a.effects, self.folder)
        self.a.pack = self.pack

    def test_six_cues_use_dedicated_channel(self):
        for step in range(1, 7):
            self.a.stamp(step)
            self.assertIs(self.a.click.get_sound(), self.a.stamps[step - 1])
            self.assertFalse(self.a.voice.get_busy())
        self.a.muted = True
        self.a.volume()
        self.a.stamp(5)
        self.assertEqual(self.a.click.get_volume(), 0)

    def test_complete_default_library(self):
        for s in Spell:
            self.assertEqual(self.pack.label(s, "voice"), "日語合成")
            for role in roles_for(s):
                clip = self.pack.get(s, role)
                if role == "mix":
                    self.assertIsNone(clip)
                else:
                    self.assertGreater(clip.get_length(), 0.1)
        self.assertEqual(len(list(self.pack.report())), len(Spell))

    def test_wait_duck_mute_restore(self):
        state = Session()
        state.select(Spell.SPHERE, 0)
        self.a.update(state, 0.0)
        normal = self.a.music.get_volume()
        self.assertFalse(self.a.voice.get_busy())
        state.track([Target(0.5, 0.5, 0.12)], 0.2)
        self.a.update(state, 0.2)
        self.assertLess(self.a.music.get_volume(), normal * 0.35)
        self.assertTrue(self.a.voice.get_busy())
        self.assertFalse(self.a.loop.get_busy())
        self.a.update(state, 2.19)
        self.assertFalse(self.a.loop.get_busy())
        self.a.update(state, 2.2)
        self.assertTrue(self.a.loop.get_busy())
        self.a.muted = True
        self.a.volume()
        state.stop()
        self.a.update(state, 2.3)
        self.assertFalse(self.a.loop.get_busy())
        self.assertFalse(self.a.voice.get_busy())
        self.assertTrue(self.a.outro.get_busy())
        self.a.update(state, 3.0)
        self.assertTrue(all(ch.get_volume() == 0 for ch in self.a.channels))
        self.a.muted = False
        self.a.volume()
        self.assertAlmostEqual(self.a.music.get_volume(), normal)

    def test_mixed_intro_supersedes_both_tracks_then_loop(self):
        s = Spell.LIGHTNING
        self.pack.install(s, "mix", self.call)
        state = SimpleNamespace(spell=s, started=1.0, intro=0.0)
        self.a.update(state, 1.0)
        self.assertIs(self.a.voice.get_sound(), self.pack.get(s, "mix"))
        self.assertFalse(self.a.shots[0].get_busy())
        self.assertFalse(self.a.loop.get_busy())
        self.a.update(state, 2.4)
        self.assertTrue(self.a.loop.get_busy())
        # Recasting the same spell resets its loop even within one rendered frame.
        state.started = 2.41
        self.a.update(state, 2.41)
        self.assertFalse(self.a.loop.get_busy())

    def test_file_import_preserves_source_and_rolls_back(self):
        s = Spell.SUMMON
        original = self.call.read_bytes()
        self.pack.install(s, "voice", self.call)
        dest = self.pack.path(s, "voice")
        with wave.open(str(dest)) as f:
            self.assertEqual((f.getnchannels(), f.getframerate(), f.getsampwidth()), (2, RATE, 2))
        good = dest.read_bytes()
        broken = self.folder / "壞檔.wav"
        broken.write_bytes(b"bad")
        with self.assertRaises(ValueError):
            self.pack.install(s, "voice", broken)
        self.assertEqual(dest.read_bytes(), good)
        self.assertEqual(self.call.read_bytes(), original)
        self.pack.install(s, "voice", JAPANESE / "fire.wav")
        other = AudioPack(self.a.effects, self.folder)
        self.assertEqual(other.label(s, "voice"), "已匯入")
        self.assertEqual(other.label(Spell.CHANGE, "voice"), "日語合成")
        other.restore(s, "voice")
        self.assertFalse(dest.exists())
        self.assertEqual(other.label(s, "voice"), "日語合成")
        backups = list((self.folder / "backups").rglob("*.wav"))
        self.assertEqual(len(backups), 2)
        self.assertIn(good, [p.read_bytes() for p in backups])

    def test_corrupt_fallback_and_empty_slot(self):
        s = Spell.CLONE
        for role in ("mix", "voice"):
            path = self.pack.path(s, role)
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b"bad")
        other = AudioPack(self.a.effects, self.folder)
        self.assertEqual(len(other.errors), 2)
        self.assertIsNone(other.get(s, "mix"))
        self.assertIsNotNone(other.get(s, "voice"))
        self.assertFalse(self.a.audition(s, "mix"))
        self.assertTrue(self.a.audition(s, "voice"))
        self.a.stop_preview()
        self.assertFalse(self.a.preview_tick())

    def test_files_from_pygame_examples(self):
        data = Path(pg.__file__).parent / "examples/data"
        if not (data / "house_lo.mp3").exists() or not (data / "house_lo.ogg").exists():
            self.skipTest("SDL example clips not included in this build")
        for ext in ("mp3", "ogg"):
            self.pack.install(Spell.LIGHTNING, "loop", data / f"house_lo.{ext}")
            self.assertGreater(self.pack.get(Spell.LIGHTNING, "loop").get_length(), 1)

    def test_fire_cues(self):
        for spell, count in [(Spell.PHOENIX, 7), (Spell.FIRE, 1)]:
            self.a.stop_preview()
            self.pack.install(spell, "effect", self.call)
            state = SimpleNamespace(spell=spell, started=0.0, intro=0.0)
            self.a.update(state, 0.54)
            self.assertFalse(self.a.shots[0].get_busy())
            for i in range(count):
                self.a.update(state, 0.55 + i * 0.275)
                self.assertEqual(self.a.shot_index, i)
                self.assertIs(self.a.shots[i % 3].get_sound(), self.pack.get(spell, "effect"))
            self.a.update(state, 2.9)
            self.assertEqual(self.a.shot_index, count - 1)

    def test_intro_keeps_anchor_and_preserves_effect_duration(self):
        s = Session()
        delay = self.a.intro(Spell.SUMMON)
        self.assertGreater(delay, 0)
        s.select(Spell.SUMMON, 10.0, delay)
        self.a.update(s, 10.0)
        self.assertTrue(self.a.voice.get_busy())
        self.assertFalse(self.a.shots[0].get_busy())
        self.assertEqual(s.age(10.2), 0.0)
        self.a.update(s, 10.0 + delay + 0.01)
        self.assertTrue(self.a.shots[0].get_busy())
        s.tick(20.0)
        self.assertTrue(s.busy)
        s.tick(20.0 + delay + 0.01)
        self.assertFalse(s.busy)

    def test_face_and_fire_use_same_clock_after_voice(self):
        self.pack.install(Spell.FIRE, "effect", self.call)
        s = Session()
        delay = self.a.intro(Spell.FIRE)
        s.select(Spell.FIRE, 0.0, delay)
        s.track([Target(0.5, 0.4, 0.2)], 0.0)
        self.a.update(s, 0.0)
        self.assertTrue(s.need_sample(delay + 0.54))
        self.a.update(s, delay + 0.54)
        self.assertFalse(self.a.shots[0].get_busy())
        self.a.update(s, delay + 0.56)
        self.assertFalse(s.need_sample(delay + 0.56))
        self.assertTrue(self.a.shots[0].get_busy())
        s.stop()
        self.a.update(s, delay + 0.57)
        self.assertFalse(self.a.shots[0].get_busy())

    def test_cancel_during_intro_cannot_play_late_effect(self):
        s = Session()
        delay = self.a.intro(Spell.CLONE)
        s.select(Spell.CLONE, 1.0, delay)
        s.track([Target(0.5, 0.5, 0.5)], 1.0)
        self.a.update(s, 1.0)
        s.stop()
        self.a.update(s, 1.01)
        self.a.update(s, 1.0 + delay + 0.1)
        self.assertFalse(self.a.voice.get_busy())
        self.assertFalse(self.a.shots[0].get_busy())

    def test_preview_follows_cast(self):
        with patch("ar.audio.monotonic", side_effect=[10.0, 12.25, 15.1]):
            self.a.preview_cast(Spell.SPHERE)
            self.assertTrue(self.a.preview_tick())
            self.assertTrue(self.a.loop.get_busy())
            self.a.preview_tick()
            self.assertIsNone(self.a.active)
            self.assertFalse(self.a.loop.get_busy())

    def test_lunar_call_needs_live_confirmation(self):
        s = Session()
        s.spell = Spell.MOON
        s.started = 0.0
        self.a.update(s, 0.2)
        self.assertIs(self.a.shots[0].get_sound(), self.pack.get(Spell.MOON, "charge"))
        self.a.update(s, 3.01)
        self.assertFalse(self.a.voice.get_busy())
        s.moon_since = 3.03
        self.a.update(s, 3.03)
        self.assertIs(self.a.voice.get_sound(), self.pack.get(Spell.MOON, "voice"))
        self.assertIs(self.a.shots[0].get_sound(), self.pack.get(Spell.MOON, "effect"))
        self.a.voice.stop()
        self.a.update(s, 5.0)
        self.assertFalse(self.a.voice.get_busy())
        s.stop()
        self.a.update(s, 6.0)
        self.assertTrue(self.a.outro.get_busy())

    def test_lunar_cancel_stops_charge_without_call(self):
        s = Session()
        s.spell = Spell.MOON
        s.started = 0.0
        self.a.update(s, 0.25)
        s.stop()
        self.a.update(s, 0.34)
        self.a.update(s, 3.1)
        self.assertFalse(any(c.get_busy() for c in (self.a.voice, self.a.outro, *self.a.shots)))

    def test_sphere_launch_stops_loop_and_plays_impact_once(self):
        s = Session()
        s.select(Spell.SPHERE, 0.0)
        s.track([Target(0.5, 0.5, 0.1)], 0.0)
        self.a.update(s, 2.95)
        self.assertTrue(self.a.loop.get_busy())
        self.a.update(s, 3.0)
        self.assertFalse(self.a.loop.get_busy())
        self.assertIs(self.a.shots[1].get_sound(), self.pack.get(Spell.SPHERE, "launch"))
        self.assertIs(self.a.outro.get_sound(), self.pack.get(Spell.SPHERE, "release"))
        self.a.shots[1].stop()
        self.a.update(s, 3.85)
        self.assertFalse(self.a.shots[1].get_busy())
        s.stop()
        self.a.update(s, 5.0)
        self.assertFalse(self.a.outro.get_busy())

    def test_invalid_import_leaves_library_unchanged(self):
        invalid = self.folder / "silent.wav"
        with wave.open(str(invalid), "wb") as f:
            f.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            f.writeframes(bytes(RATE))
        with self.assertRaises(ValueError):
            self.pack.install(Spell.LIGHTNING, "loop", invalid)
        self.assertFalse(self.pack.is_custom(Spell.LIGHTNING, "loop"))
        with self.assertRaises(ValueError):
            self.pack.install(Spell.FIRE, "loop", self.call)
