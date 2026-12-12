"""Camera-independent timing, arbitration and gesture checks."""

from types import SimpleNamespace
import unittest
from unittest.mock import Mock
from dataclasses import replace

from ar.practice import Practice, Mode, SEQUENCES
from ar.casting import Spell, Target
from ar.tracking import palm_up
from ar.face import Face, Eye


class SealTests(unittest.TestCase):
    def setUp(self):
        self.audio = Mock()
        self.audio.intro.return_value = 0.7
        self.s = Practice()
        self.now = 0.0

    def hold(self, label, count=6):
        for _ in range(count):
            self.s.seal(label, 0.84, self.now, self.now, self.audio)
            self.s.tick(self.now)
            self.now += 0.1

    def test_all_routes_and_cues(self):
        for mode in (Mode.FREE, Mode.GUIDE):
            for spell, seq in SEQUENCES.items():
                with self.subTest(mode=mode, spell=spell):
                    self.s = Practice(mode)
                    self.audio.reset_mock()
                    self.s.background = object()
                    if mode == Mode.GUIDE:
                        self.s.choose(spell, self.now, self.audio)
                    for index, label in enumerate(seq):
                        self.assertTrue(self.s.accepts_seals)
                        self.hold(label)
                        self.assertEqual(self.audio.stamp.call_count, index + 1)
                        self.audio.stamp.assert_called_with(index + 1)
                    self.assertEqual(self.s.spell, spell)
                    self.assertFalse(self.s.accepts_seals)
                    self.assertEqual(self.s.progress, 0)
                    self.hold(12)
                    self.assertEqual(self.s.spell, spell)

    def test_timeout_precedes_late_matching_result(self):
        self.hold(5)
        deadline = self.s.advanced + 10.0
        for t in (deadline - 0.4, deadline - 0.2, deadline):
            self.s.seal(7, 0.9, t, t, self.audio)
        self.assertIsNone(self.s.goal)
        self.assertEqual(self.s.progress, 0)

    def test_locked_path_does_not_switch_on_wrong_seal(self):
        self.hold(0)
        self.hold(12)
        self.hold(1)
        self.hold(3)
        self.hold(8)
        self.assertEqual(self.s.goal, Spell.PHOENIX)
        self.assertEqual(self.s.progress, 1)
        self.assertFalse(self.s.special(Spell.MOON))
        self.assertFalse(self.s.special(Spell.SPHERE))
        self.assertEqual(self.s.tracker, "")
        self.hold(2)
        self.assertEqual(self.s.progress, 2)

    def test_stale_samples_and_time_gaps(self):
        self.hold(1, 4)
        self.assertEqual(self.s.progress, 0)
        self.s.seal(1, 0.99, 0.4, 0.95, self.audio)
        self.s.seal(1, 0.99, 0.9, 0.91, self.audio)
        self.s.seal(1, 0.99, 0.88, 0.92, self.audio)
        self.assertEqual(self.s.progress, 0)
        self.assertEqual(self.s.sampled, 0.9)

    def test_timeout_from_last_correct_seal_and_explicit_reset(self):
        self.hold(5)
        stamp = self.s.advanced
        self.hold(5, 12)
        self.hold(2)
        self.assertEqual(self.s.progress, 1)
        self.s.tick(stamp + 10.01)
        self.assertIsNone(self.s.goal)
        self.hold(1)
        self.assertEqual(self.s.goal, Spell.LIGHTNING)
        self.s.reset()
        self.assertEqual(self.s.progress, 0)
        self.assertTrue(self.s.special(Spell.SPHERE))

    def test_clone_requires_release_or_different_stable_pose_before_repeat(self):
        self.hold(12)
        self.assertEqual(self.s.spell, Spell.CLONE)
        self.s.stop()
        self.hold(12, 10)
        self.hold(None, 2)
        self.hold(12)
        self.assertFalse(self.s.busy)
        self.hold(None)
        self.hold(12)
        self.assertEqual(self.s.spell, Spell.CLONE)

    def test_guidance_and_direct_cast_are_separate(self):
        self.s.choose(Spell.SUMMON, 0.0, self.audio)
        self.assertFalse(self.s.busy)
        self.s.switch(Mode.GUIDE, 0.0)
        self.s.choose(Spell.SUMMON, 0.0, self.audio)
        self.hold(12)
        self.assertFalse(self.s.busy)
        self.hold(11)
        self.assertEqual(self.s.progress, 1)
        self.s.switch(Mode.DEMO, 2.0)
        self.assertEqual(self.s.progress, 0)
        self.assertFalse(self.s.accepts_seals)
        self.s.choose(Spell.SUMMON, 2.0, self.audio)
        self.assertEqual(self.s.spell, Spell.SUMMON)
        self.s.switch(Mode.FREE, 3.0)
        self.assertEqual(self.s.mode, Mode.DEMO)

    def test_change_needs_empty_background_and_countdown_blocks_seals(self):
        self.hold(10)
        self.assertIsNone(self.s.goal)
        self.assertIn("B", self.s.note)
        self.s.capture(0.8)
        self.hold(12)
        self.assertFalse(self.s.accepts_seals)
        self.assertIsNone(self.s.spell)
        self.s.reset()
        self.assertTrue(self.s.accepts_seals)

    def test_guided_specials_only_accept_the_selected_gesture(self):
        self.s.switch(Mode.GUIDE, 0.0)
        self.s.choose(Spell.MOON, 0.0, self.audio)
        self.assertFalse(self.s.accepts_seals)
        self.assertEqual(self.s.tracker, "eyes")
        self.s.choose(Spell.SPHERE, 1.0, self.audio)
        self.assertFalse(self.s.special(Spell.MOON))
        self.assertEqual(self.s.tracker, "palm")
        self.assertFalse(self.s.accepts_seals)

    def test_wink_has_priority_while_idle(self):
        eye = Eye((0.4, 0.5), 0.015, (0.4, 0.5), 0.1, 0.03, 0.0, 0.1)
        face = Face(
            (eye, replace(eye, height=0.005, blink=0.95)), ((0.42, 0.6), (0.59, 0.6)), 0.35, 0.0
        )
        for i in range(4):
            self.s.idle_sample([face], [Target(0.42, 0.52, 0.11, up=True)], i * 0.1)
        self.assertEqual(self.s.spell, Spell.MOON)
        self.assertFalse(self.s.accepts_seals)


class PalmTests(unittest.TestCase):
    def setUp(self):
        self.s = Practice()
        self.up = Target(0.5, 0.51, 0.15, side="Right", up=True)

    def test_gravity_and_handedness(self):
        points = [SimpleNamespace(x=0.0, y=0.0, z=0.0) for _ in range(21)]
        points[5].x = 0.035
        points[17].x = -0.035
        points[5].z = points[17].z = -0.08
        self.assertTrue(palm_up(points, "Right"))
        self.assertFalse(palm_up(points, "Left"))
        points[5], points[17] = points[17], points[5]
        self.assertTrue(palm_up(points, "Left"))
        points[5].y = points[17].y = -0.08
        points[5].z = points[17].z = 0.0
        self.assertFalse(palm_up(points, "Left"))
        self.assertFalse(palm_up([], "Right"))

    def test_vertical_hand_two_hands_and_alternating_hands_do_not_start(self):
        left = replace(self.up, side="Left")
        for i in range(20):
            self.s.idle_sample([], [replace(self.up, up=False)], i * 0.1)
            self.s.idle_sample([], [self.up, left], i * 0.1 + 0.01)
            self.s.idle_sample([], [left if i % 2 else self.up], i * 0.1 + 0.02)
        self.assertFalse(self.s.busy)

    def test_three_seconds_total_and_no_repeat(self):
        for i in range(30):
            t = i * 0.1
            if self.s.busy:
                self.s.track([self.up], t)
            else:
                self.s.idle_sample([], [self.up], t)
            self.s.tick(t)
        self.assertEqual(self.s.spell, Spell.SPHERE)
        self.assertEqual(self.s.started, 0.0)
        self.assertTrue(self.s.need_sample(2.99))
        self.s.tick(3.0)
        self.assertFalse(self.s.need_sample(3.0))
        self.s.tick(5.0)
        for i in range(10):
            self.s.idle_sample([], [self.up], 5.1 + i * 0.1)
        self.assertFalse(self.s.busy)
        for i in range(6):
            self.s.idle_sample([], [], 6.2 + i * 0.1)
        for i in range(6):
            self.s.idle_sample([], [self.up], 7.0 + i * 0.1)
        self.assertTrue(self.s.busy)

    def test_lowering_palm_cancels_charge(self):
        for i in range(5):
            self.s.idle_sample([], [self.up], i * 0.1)
        self.assertTrue(self.s.busy)
        self.s.track([replace(self.up, up=False)], 0.6)
        self.s.tick(0.75)
        self.assertFalse(self.s.busy)
