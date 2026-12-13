"""Camera-independent timing, arbitration and gesture checks."""

from math import cos, sin, pi
from types import SimpleNamespace
import unittest
from unittest.mock import Mock
from dataclasses import replace

from ar.practice import Practice, Mode, SEQUENCES
from ar.casting import Spell, Target
from ar.tracking import hand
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
        self.assertEqual(self.s.tracker, "seals")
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
            self.s.idle_sample([face], [Target(0.42, 0.52, 0.11)], i * 0.1)
        self.assertEqual(self.s.spell, Spell.MOON)
        self.assertFalse(self.s.accepts_seals)


class PalmTests(unittest.TestCase):
    def setUp(self):
        self.s = Practice()
        self.palm = Target(0.5, 0.51, 0.15, side="Right")

    @staticmethod
    def open_hand(side, angle):
        # Rotate four extended fingers about the wrist. No world-space
        # landmarks or orientation score should be needed to cast.
        points = [SimpleNamespace(x=0.5, y=0.65, z=0.0) for _ in range(21)]
        for index in (5, 9, 13, 17):
            for joint in range(4):
                offset = 0.1 + 0.035 * joint
                points[index + joint] = SimpleNamespace(
                    x=0.5 + (0.005 if side == "Right" else -0.005) * (index - 11),
                    y=0.65 - offset * cos(angle),
                    z=offset * sin(angle),
                )
        return hand(points, side, 16 / 9)

    def test_either_hand_can_rotate_during_free_and_guided_charge(self):
        for mode in (Mode.FREE, Mode.GUIDE):
            for side in ("Left", "Right"):
                with self.subTest(mode=mode, side=side):
                    s = Practice(mode)
                    if mode == Mode.GUIDE:
                        s.choose(Spell.SPHERE, 0.0, Mock())
                    for i in range(30):
                        t = i / 10
                        p = self.open_hand(side, pi * i / 20)
                        self.assertTrue(p.opened)
                        if s.busy:
                            s.track([p], t)
                        else:
                            s.idle_sample([], [p], t)
                        s.tick(t)
                    self.assertEqual(s.started, 0.0)
                    self.assertEqual(s.anchor.side, side)
                    self.assertEqual(s.last_seen, 2.9)
                    s.tick(3.0)
                    self.assertEqual(s.spell, Spell.SPHERE)
                    self.assertFalse(s.need_sample(3.0))

    def test_fist_two_hands_and_alternating_hands_do_not_start_free_cast(self):
        left = replace(self.palm, side="Left")
        fist = replace(self.palm, closed=True, opened=False)
        for i in range(10):
            self.s.idle_sample([], [fist], i / 10)
        for i in range(10):
            self.s.idle_sample([], [self.palm, left], 1 + i / 10)
        for i in range(10):
            self.s.idle_sample([], [left if i % 2 else self.palm], 2 + i / 10)
        self.assertFalse(self.s.busy)

    def test_snake_seal_wins_even_when_hands_overlap(self):
        audio = Mock()
        for i in range(11):
            t = i * 0.05
            self.s.seal(5, 0.9, t, t, audio)
            self.s.idle_sample([], [self.palm], t)
        self.assertEqual(self.s.goal, Spell.FIRE)
        self.assertEqual(self.s.progress, 1)
        self.assertFalse(self.s.busy)

    def test_stale_seal_does_not_block_an_open_palm(self):
        self.s.seal(5, 0.95, 0.0, 0.0, Mock())
        for i in range(5):
            self.s.idle_sample([], [self.palm], 0.4 + i * 0.1)
        self.assertEqual(self.s.spell, Spell.SPHERE)

    def test_guided_charge_follows_original_hand_when_other_hand_enters(self):
        self.s.switch(Mode.GUIDE, 0.0)
        self.s.choose(Spell.SPHERE, 0.0, Mock())
        other = replace(self.palm, side="Left", x=0.25, size=0.08)
        for i in range(5):
            self.s.idle_sample([], [other, self.palm], i * 0.1)
        for i in range(1, 7):
            t = 0.4 + i * 0.1
            self.s.track([other, replace(self.palm, x=0.5 + 0.02 * i)], t)
            self.s.tick(t)
        self.assertEqual(self.s.anchor.side, "Right")
        self.assertGreater(self.s.anchor.x, 0.55)

    def test_closing_the_casting_hand_cancels(self):
        for i in range(5):
            self.s.idle_sample([], [self.palm], i * 0.1)
        self.assertTrue(self.s.auto_sphere)
        fist = replace(self.palm, opened=False, closed=True)
        for i in range(5):
            self.s.track([fist], 0.5 + i * 0.1)
        self.assertFalse(self.s.busy)

    def test_three_seconds_total_and_no_repeat(self):
        for i in range(30):
            t = i * 0.1
            if self.s.busy:
                self.s.track([self.palm], t)
            else:
                self.s.idle_sample([], [self.palm], t)
            self.s.tick(t)
        self.assertEqual(self.s.spell, Spell.SPHERE)
        self.assertEqual(self.s.started, 0.0)
        self.assertTrue(self.s.need_sample(2.99))
        self.s.tick(3.0)
        self.assertFalse(self.s.need_sample(3.0))
        self.s.tick(5.0)
        for i in range(10):
            self.s.idle_sample([], [self.palm], 5.1 + i * 0.1)
        self.assertFalse(self.s.busy)
        for i in range(6):
            self.s.idle_sample([], [], 6.2 + i * 0.1)
        for i in range(6):
            self.s.idle_sample([], [self.palm], 7.0 + i * 0.1)
        self.assertTrue(self.s.busy)

    def test_lost_palm_cancels_charge(self):
        for i in range(5):
            self.s.idle_sample([], [self.palm], i * 0.1)
        self.assertTrue(self.s.busy)
        self.s.track([], 0.6)
        self.s.tick(0.75)
        self.assertFalse(self.s.busy)
