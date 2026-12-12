"""Deterministic camera observations for the three interactive spells."""

from dataclasses import replace
from unittest import TestCase

from ar.casting import Session, Spell, Target
from ar.face import Eye, Face, extract_face


def portrait(left=True, right=True):
    def eye(x, opened):
        return Eye(
            (x, 0.35),
            0.012,
            (x, 0.35),
            0.06,
            0.018 if opened else 0.004,
            0.0,
            0.05 if opened else 0.92,
        )

    return Face((eye(0.45, left), eye(0.55, right)), ((0.44, 0.42), (0.56, 0.42)), 0.32, 0.0)


class LunarTests(TestCase):
    def setUp(self):
        self.s = Session()
        self.wink = portrait(False, True)

    def feed(self, face, start=0, count=31):
        for i in range(count):
            when = start + i / 10
            self.s.track([face], when)
            self.s.tick(when)

    def test_click_is_instructions_only(self):
        self.assertFalse(self.s.select(Spell.MOON, 0.0))
        self.assertFalse(self.s.busy)
        self.assertTrue(self.s.need_sample(0.1))
        self.assertTrue(self.s.note)
        self.s.eyes_enabled = False
        self.assertFalse(self.s.need_sample(0.2))

    def test_either_eye_can_trigger_opposite_iris(self):
        for i, face in enumerate((portrait(True, False), self.wink)):
            with self.subTest(open_eye=i):
                self.s = Session()
                self.feed(face, count=30)
                self.assertEqual((self.s.spell, self.s.lit_eye), (Spell.MOON, i))
                self.assertIsNone(self.s.moon_since)
                # Drawing past the deadline cannot complete the spell on its own.
                self.s.tick(3.01)
                self.assertLess(self.s.age(3.01), 3.0)
                self.assertEqual(self.s.tracker, "eyes")
                self.s.track([face], 3.04)
                self.assertEqual(self.s.moon_since, 3.04)
                self.assertEqual(self.s.tracker, "eclipse")
                self.assertAlmostEqual(self.s.age(3.04), 3.0)

    def test_brief_wink_blink_squint_and_profile_do_not_start(self):
        self.feed(self.wink, count=2)
        self.assertFalse(self.s.busy)
        self.feed(portrait(), 0.2, 2)
        self.feed(portrait(False, False), 0.4)
        self.feed(replace(self.wink, frontal=False), 4.0)
        self.assertFalse(self.s.busy)
        self.assertIsNone(self.s.wink_since)
        self.assertIsNone(extract_face([], {}, 1.0))

    def test_open_switch_or_jump_breaks_the_hold(self):
        for face in (
            portrait(),
            portrait(True, False),
            portrait(False, False),
            replace(self.wink, width=0.12),
            replace(self.wink, cheeks=((0.11, 0.42), (0.23, 0.42))),
        ):
            with self.subTest(face=face):
                self.s = Session()
                self.feed(self.wink, count=30)
                self.s.track([face], 3.0)
                self.assertFalse(self.s.busy)
                self.assertIsNone(self.s.moon_since)
                self.assertIsNone(self.s.wink_since)

    def test_missing_frame_cannot_confirm_a_wink(self):
        self.feed(self.wink, count=30)
        self.s.track([], 3.0)
        self.assertIsNone(self.s.moon_since)
        self.s.tick(3.18)
        self.assertFalse(self.s.busy)
        self.s.track([self.wink], 3.19)
        self.assertIsNone(self.s.moon_since)
        self.s.track([portrait()], 3.20)
        self.feed(self.wink, 3.25)
        self.assertEqual(self.s.tracker, "eclipse")

    def test_stays_until_stop_and_requires_both_eyes_to_rearm(self):
        self.feed(self.wink)
        self.s.track([portrait()], 3.2)
        self.s.track([], 12.0)
        self.s.tick(100.0)
        self.assertTrue(self.s.busy)
        self.assertEqual(self.s.tracker, "eclipse")
        self.assertFalse(self.s.select(Spell.CLONE, 101.0))
        self.s.stop()
        self.feed(self.wink, 102.0)
        self.assertFalse(self.s.busy)
        self.s.track([portrait()], 106.0)
        self.feed(self.wink, 107.0)
        self.assertEqual(self.s.tracker, "eclipse")

    def test_background_and_other_spells_have_priority(self):
        self.s.capture(0)
        self.assertFalse(self.s.need_sample(0.5))
        self.feed(self.wink)
        self.assertIsNone(self.s.spell)
        self.s.stop()
        self.s.select(Spell.SUMMON, 4)
        self.feed(self.wink, 4.1)
        self.assertEqual(self.s.spell, Spell.SUMMON)
        self.assertIsNone(self.s.wink_since)


class MotionTests(TestCase):
    def test_summon_waits_for_face_then_follows_until_end(self):
        for variant in (0, 1):
            s = Session()
            s.select(Spell.SUMMON, 0.0, intro=0.6)
            s.variant = variant
            s.track([portrait()], 1.0)
            s.track([], 2.0)
            self.assertIsNone(s.leap_at)
            s.track([portrait()], 2.2)
            self.assertAlmostEqual(s.leap_at, 1.6)
            expected_heading = -1.0 if variant == 0 else 1.0
            self.assertEqual(s.heading, expected_heading)
            cheeks = ((0.52, 0.46), (0.67, 0.44)) if variant == 0 else ((0.31, 0.46), (0.46, 0.44))
            moved = replace(portrait(), cheeks=cheeks, width=0.40, roll=0.14)
            s.track([moved], 2.8)
            self.assertEqual(s.heading, expected_heading)
            s.track([moved], 4.0)
            self.assertEqual(s.pose, moved)
            self.assertAlmostEqual(s.leap_at, 1.6)
            s.track([], 5.0)
            s.tick(10.0)
            self.assertTrue(s.busy)
            s.tick(10.61)
            self.assertFalse(s.busy)
            self.assertIsNone(s.leap_at)

    def test_projectile_detaches_at_three_seconds_and_expires(self):
        s = Session()
        s.select(Spell.SPHERE, 0.0)
        s.track([Target(0.2, 0.5, 0.13)], 1.0)
        for i in range(1, 30):
            s.track([Target(0.2 + i / 100, 0.5, 0.13)], 1.0 + i / 10)
        locked = s.anchor
        self.assertGreater(locked.x, 0.4)
        s.tick(4.0)
        s.track([Target(0.6, 0.6, 0.08, True)], 4.1)
        s.track([], 4.8)
        s.tick(5.99)
        self.assertEqual(s.anchor, locked)
        s.tick(6.0)
        self.assertFalse(s.busy)

    def test_losing_a_closed_hand_just_before_launch_does_not_fire(self):
        s = Session()
        s.select(Spell.SPHERE, 0.0)
        s.track([Target(0.3, 0.5, 0.13)], 0.0)
        s.track([Target(0.3, 0.5, 0.13, True)], 2.88)
        s.track([], 2.97)
        s.tick(3.0)
        self.assertFalse(s.busy)

    def test_closed_or_missing_palm_cancels_before_launch(self):
        for closed in (True, False):
            s = Session()
            s.select(Spell.SPHERE, 0.0)
            s.track([Target(0.3, 0.5, 0.13)], 0.0)
            s.track([Target(0.3, 0.5, 0.13)], 2.5)
            for t in (2.6, 2.7, 2.8, 2.95):
                s.track([Target(0.3, 0.5, 0.13, True)] if closed else [], t)
            s.tick(3.0)
            self.assertFalse(s.busy)
