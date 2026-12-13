"""No camera, dataset, training or external model required."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace
import numpy as np

from core.landmarks import features, mirror, UNKNOWN, observe
from core.recognition import Recognizer, SealDwell, decide, probabilities
from tools.landmarks.extract import read_label


class Geometry(unittest.TestCase):
    def setUp(self):
        self.points = np.random.default_rng(42).normal(size=(2, 21, 3)).astype(np.float32)
        self.points[1, :, 0] += 2

    def test_one_shared_origin_scale_and_deterministic_order(self):
        a = features(self.points)
        self.assertEqual(len(a), 215)
        b = features(self.points[::-1] * 2.1 + [2, -4, 0])
        np.testing.assert_allclose(a, b, atol=2e-6)
        displaced = self.points.copy()
        displaced[0, :, 0] -= 1.0
        self.assertFalse(np.allclose(a, features(displaced)))

    def test_mirror_decision(self):
        model = Mock()
        model.predict_proba.side_effect = lambda x: np.column_stack((x[:, 0], x[:, 1]))
        p = probabilities(model, [self.points, mirror(self.points)])
        np.testing.assert_allclose(p[0], p[1])

    def test_no_hand_partial_and_nan_never_invoke_model(self):
        classifier = Recognizer.__new__(Recognizer)
        classifier.model = Mock()
        for points in (self.points[:0], self.points[:1], np.full_like(self.points, np.nan)):
            self.assertEqual(classifier.predict(points), (None, 0.0))
            with self.assertRaises(ValueError):
                features(points)
        classifier.model.predict_proba.assert_not_called()

    def test_reject_ambiguous_low_and_negative(self):
        prob = np.array(
            [[0.01, 0.52, 0.47], [0.2, 0.45, 0.35], [0.98, 0.01, 0.01], [0.03, 0.03, 0.94]]
        )
        preds, _ = decide(prob, [-1, 0, 12], 0.5)
        self.assertEqual(list(preds), [-1, -1, -1, 12])

    def test_crop_projects_landmarks_back_into_camera_space(self):
        def result(*hands):
            points = [
                [SimpleNamespace(x=x + i * 0.004, y=y + i * 0.004, z=0.02) for i in range(21)]
                for x, y in hands
            ]
            labels = [[SimpleNamespace(category_name="Left")] for _ in hands]
            return SimpleNamespace(hand_landmarks=points, handedness=labels)

        fake = Mock()
        fake.Image.side_effect = lambda **kw: kw["data"]
        detector = Mock()
        detector.detect.side_effect = [
            result((0.45, 0.45)),
            result(),
            result((0.25, 0.25), (0.75, 0.75)),
        ]
        with patch.dict("sys.modules", mediapipe=fake):
            r = observe(detector, np.zeros((400, 400, 3), dtype=np.uint8))
        self.assertEqual(len(r.xyz), 2)
        self.assertTrue(r.retry)
        np.testing.assert_allclose(r.xyz[:, 0, 0], [0.43, 0.55], atol=0.005)
        np.testing.assert_allclose(r.xyz[:, 0, 2], [0.0048, 0.0048], atol=0.0001)

    def test_annotation_is_authoritative(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "label.txt"
            path.write_text("12 .5 .5 .4 .4")
            self.assertEqual(read_label(path), 12)
            path.write_text("")
            self.assertEqual(read_label(path), UNKNOWN)
            for label in ("13 .5 .5 .2 .2", "0 .5 .5", "1 .5 nan .1 .2"):
                path.write_text(label)
                with self.assertRaises(ValueError):
                    read_label(path)


class Timing(unittest.TestCase):
    def test_pause_on_single_miss_no_event_during_unknown(self):
        s = SealDwell()
        events = [s.update(label, i * 0.1) for i, label in enumerate([2, 2, 2, None, 2, 2, 2])]
        self.assertEqual(events, [None] * 5 + [2, None])

    def test_interruption_and_repeat(self):
        s = SealDwell()
        values = [9] * 4 + [None] * 3 + [9] * 10 + [None] * 6 + [9] * 5
        events = [i for i, label in enumerate(values) if s.update(label, i * 0.1) is not None]
        self.assertEqual(events, [11, 27])

    def test_sparse_stale_samples_never_confirm(self):
        s = SealDwell()
        for t in [0, 0.15, 0.1, 0.9, 1.5, 1.55]:
            self.assertIsNone(s.update(8, t))


if __name__ == "__main__":
    unittest.main()
