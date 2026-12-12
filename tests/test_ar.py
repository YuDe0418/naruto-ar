"""No model downloads, display, audio device, webcam, dataset or YOLO weights."""

from types import SimpleNamespace
import unittest

import numpy as np

from ar.casting import ARTS, Session, Spell, Target
from ar.tracking import hand, silhouette
from ar.ui import FIRST, ROW, MENU, locate, zoom


class CastTests(unittest.TestCase):
    def setUp(self):
        self.s = Session()
        self.palm = Target(0.3, 0.45, 0.12, side="Left")
        self.fist = Target(0.3, 0.45, 0.13, closed=True, side="Left")

    def test_menu_pointer_rects(self):
        self.assertEqual(len(ARTS), 8)
        for screen in [(1920, 1080), (1024, 768), (1440, 810), (2560, 1440)]:
            sc = zoom(screen)
            for i, spell in enumerate(Spell):
                y = (screen[1] - MENU[3] * sc) / 2 + (FIRST + (i + 0.5) * ROW) * sc
                self.assertEqual(locate(screen, (100 * sc, y)), spell)
            self.assertIsNone(locate(screen, (0, 0)))
            self.assertEqual(locate(screen, (screen[0] - 70 * sc, 48 * sc)), "quit")

    def test_wait_for_open_hand(self):
        self.s.select(Spell.SPHERE, 0)
        self.s.track([self.fist], 0.5)
        self.assertIsNone(self.s.started)
        self.s.track([self.palm], 1)
        self.assertEqual(self.s.started, 1)
        self.assertTrue(self.s.need_sample(3.99))
        self.assertFalse(self.s.need_sample(4.0))

    def test_debounce_and_loss(self):
        self.s.select(Spell.LIGHTNING, 0)
        self.s.track([self.palm], 0.2)
        for t in (0.3, 0.4, 0.5):
            self.s.track([self.fist], t)
        self.assertTrue(self.s.busy)
        self.s.track([], 0.55)
        self.s.track([self.fist], 0.6)
        self.assertTrue(self.s.busy)
        for t in (0.7, 0.8, 0.95):
            self.s.track([self.fist], t)
        self.assertFalse(self.s.busy)

    def test_other_hand_cannot_release_even_when_hands_cross(self):
        self.s.select(Spell.SPHERE, 0)
        self.s.track([self.palm], 0)
        for i in range(1, 6):
            other_x = 0.85 if i == 1 else 0.32
            self.s.track([Target(other_x, 0.45, 0.16, True, side="Right")], i / 10)
        self.assertEqual(self.s.anchor, self.palm)
        self.s.tick(1.26)
        self.assertFalse(self.s.busy)

    def test_cancel_invalidates_results_and_forbids_overlap(self):
        self.s.select(Spell.CLONE, 0)
        previous = self.s.generation
        self.assertFalse(self.s.select(Spell.FIRE, 0.5))
        self.s.capture(1)
        self.assertIsNone(self.s.capture_at)
        self.s.stop()
        self.s.select(Spell.SUMMON, 2)
        self.assertNotEqual(self.s.generation, previous)
        self.assertEqual(self.s.started, 2)

    def test_deadlines(self):
        for spell in (Spell.CLONE, Spell.SUMMON, Spell.CHANGE):
            with self.subTest(spell=spell):
                self.s.background = np.zeros((8, 8, 3), np.uint8)
                self.s.select(spell, 0)
                targets = [] if spell == Spell.SUMMON else [self.palm]
                self.s.track(targets, 0)
                self.s.track(targets, 9.8)
                self.s.tick(9.99)
                self.assertTrue(self.s.busy)
                self.s.tick(10.0)
                self.assertFalse(self.s.busy)

    def test_acquisition_timeout(self):
        self.s.select(Spell.FIRE, 0)
        self.s.tick(11)
        self.assertFalse(self.s.busy)

    def test_empty_background_countdown_and_cancel(self):
        self.assertFalse(self.s.select(Spell.CHANGE, 0))
        self.s.capture(1)
        image = np.ones((10, 10, 3), np.uint8)
        self.s.tick(5, image)
        self.assertIsNone(self.s.background)
        self.s.tick(6, None)
        self.assertTrue(self.s.busy)
        self.s.tick(6.2, image)
        image[:] = 0
        self.assertTrue(self.s.background.all())
        self.s.capture(7)
        self.s.stop()
        self.s.tick(13, image)
        self.assertTrue(self.s.background.all())
        self.assertTrue(self.s.select(Spell.CHANGE, 15))
        self.s.track([self.palm], 15.2)
        self.assertFalse(self.s.need_sample(15.3))

    def test_fire_detaches(self):
        for k in (Spell.FIRE, Spell.PHOENIX):
            self.s.select(k, 0)
            self.s.track([self.palm], 0.1)
            self.assertTrue(self.s.need_sample(0.5))
            self.s.track([Target(0.8, 0.3, 0.13)], 0.8)
            self.assertEqual(self.s.anchor, self.palm)
            self.s.tick(2.0)
            self.assertTrue(self.s.busy)
            self.s.tick(ARTS[k].duration + 0.11)
            self.assertFalse(self.s.busy)

    def test_mask_is_aligned(self):
        mask = np.zeros((20, 40), np.float32)
        frame = np.full((20, 40, 3), (21, 27, 75), np.uint8)
        self.assertEqual(silhouette(frame, mask), ([], None))
        mask[5:18, 15:25] = 1.0
        targets, image = silhouette(frame, mask)
        self.assertAlmostEqual(targets[0].x, 0.5, delta=0.03)
        self.assertTupleEqual(tuple(image[10, 20]), (75, 27, 21, 255))
        self.assertEqual(image[3, 3, 3], 0)

    def test_finger_fold(self):
        points = [SimpleNamespace(x=0.5, y=0.65, z=0.0) for _ in range(21)]
        for idx in (5, 9, 13, 17):
            for j in range(4):
                points[idx + j] = SimpleNamespace(
                    x=0.47 + 0.005 * (idx - 5), y=0.55 - 0.036 * j, z=0.0
                )
        open_hand = hand(points, "Left", 16 / 9)
        self.assertTrue(open_hand.opened)
        self.assertFalse(open_hand.closed)
        for idx in (8, 12, 16, 20):
            points[idx].y = 0.59
        self.assertTrue(hand(points, "Left", 16 / 9).closed)


if __name__ == "__main__":
    unittest.main()
