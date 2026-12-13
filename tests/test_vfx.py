"""Frame-independent effects logic, no window or camera required."""

import unittest

import numpy as np
from ar.casting import Session, Spell, Target, follow
from ar.vfx import Quality, Trail, contraction
from ar.vfx.lightning import WRIST, discharge, patterns


class VFXTests(unittest.TestCase):
    def test_lightning_tiers_keep_the_main_path_and_all_five_contacts(self):
        for rows, (low, medium, high) in patterns():
            self.assertEqual(rows.shape, (high, 12))
            self.assertTrue(0 < low < medium < high)
            self.assertTrue(np.isfinite(rows).all())
            self.assertTrue(np.all(rows[:, 4] < rows[:, 5]))
            self.assertTrue(np.all(rows[:, 6:8] > 0))
            base = rows[:low]
            tips = base[(base[:, 2] == 1) & (base[:, 3] == 0)]
            self.assertEqual(set(tips[:, 8]), set(range(WRIST)))
            self.assertIn(WRIST, base[:, 8])

    def test_lightning_forks_start_at_parent_arrival_and_replay_exactly(self):
        rows, counts = discharge(7)
        self.assertTrue(np.array_equal(rows, patterns()[7][0]))
        self.assertFalse(np.array_equal(rows, discharge(8)[0]))
        for count in counts:
            reached = set()
            for x, y, x1, y1, start, end, _, _, anchor, delay, _, _ in rows[:count]:
                if start > 0:
                    self.assertIn((x, y, start, anchor, delay), reached)
                reached.add((x1, y1, end, anchor, delay))

    def test_budget_waits_for_sustained_active_load(self):
        q = Quality("high")
        for i in range(100):
            q.sample(0.06, False)
        for i in range(32):
            q.sample(0.04, True)
        self.assertEqual(q.level, "medium")
        self.assertEqual(q.size((1280, 720)), (960, 540))
        self.assertEqual(q.limit, 512)
        for i in range(90):
            q.sample(0.033, True)
        self.assertEqual(q.level, "medium")
        for i in range(80):
            q.sample(0.06, True)
        self.assertEqual((q.level, q.limit), ("low", 192))

    def test_filter_is_time_aware(self):
        self.assertAlmostEqual(1 - follow(0.03, 0.06), (1 - follow(0.03, 0.02)) ** 3)
        self.assertGreater(follow(0.2, 0.03), follow(0.002, 0.03))

    def test_bounded_motion_and_rewind(self):
        trail = Trail()
        for n in range(200):
            result = trail.update(n / 1000, (n, 0))
        self.assertLessEqual(len(trail.samples), 48)
        self.assertLess(result[-1][0], 199)
        self.assertEqual(trail.update(0, (3, 5)), ((3, 5),) * 3)
        self.assertEqual(trail.update(0.23, (7, 9)), ((7, 9),) * 3)

    def test_contraction_before_release(self):
        for spell in (Spell.SPHERE, Spell.LIGHTNING):
            s = Session()
            s.select(spell, 0)
            s.track([Target(0.6, 0.62, 0.16)], 0)
            closed = Target(0.6, 0.62, 0.16, closed=True)
            for t in (0.01, 0.17, 0.32):
                s.track([closed], t)
            self.assertLess(contraction(s, 0.32), 0.01)
            self.assertTrue(s.busy)
            s.track([closed], 0.34)
            self.assertFalse(s.busy)
