import csv
import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image

from core import NAMES, check_names
from core.detector import Stabilizer, Detection
from tools.collector.main import Dataset
from tools.detector import main as detector
from tools.detector.guided import Guide
from tools.detector.display import draw_camera, reference
from tools.trainer import main as server
from tools.trainer.dataset import audit, preview, snapshot, annotation
from tools.trainer.training import settings, curves


class DataTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Dataset(Path(temp.name) / "測試").root
        for s in ("train", "val"):
            Image.new("RGB", (80, 60), "green").save(self.root / f"images/{s}/sv_12_a.jpg")
            (self.root / f"labels/{s}/sv_12_a.txt").write_text("12 .5 .5 .4 .6")
        self.label = self.root / "labels/train/sv_12_a.txt"

    def test_negative_duplicate_preview_and_copy(self):
        Image.new("RGB", (80, 60)).save(self.root / "images/test/sv_13_a.jpg")
        (self.root / "labels/test/sv_13_a.txt").touch()
        report = audit(self.root)
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["counts"]["test"][13], 1)
        self.assertEqual(report["counts"]["train"][12], 1)
        self.assertTrue(any("跨組" in msg for msg in report["warnings"]))
        self.assertTrue(preview(report, 0).startswith(b"\xff\xd8"))
        dst = self.root.parent / "copy"
        snapshot(self.root, dst)
        self.assertFalse((dst / "images/test").exists())
        (dst / "labels/train/sv_12_a.txt").write_text("")
        self.assertEqual(annotation(self.label)[0], 12)

    def test_invalid_annotation(self):
        for text in (
            "",
            "13 .5 .5 .5 .5",
            "1 .5 .5 .5 .5",
            "12 nan .5 .5 .5",
            "12 .01 .5 .5 .5",
            "12 .5 .5 0 .5",
            "12 .5 .5 .3 .3\n12 .5 .5 .4 .4",
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                self.label.write_text(text)
                annotation(self.label)

    def test_corrupt_or_orphan(self):
        (self.root / "images/train/sv_12_a.jpg").write_bytes(b"broken")
        (self.root / "labels/test/orphan.txt").touch()
        (self.root / "images/test/missing.jpg").touch()
        errors = audit(self.root)["errors"]
        self.assertTrue(
            all(any(name in e for e in errors) for name in ("sv_12_a", "orphan", "missing"))
        )

    def test_contract(self):
        check_names(NAMES)
        with self.assertRaises(ValueError):
            check_names(NAMES[::-1])
        with self.assertRaises(ValueError):
            audit(self.root.parent / "empty")

    def test_training_settings_and_partial_csv(self):
        cfg = dict(
            model="yolo11s",
            device="0",
            epochs=100,
            batch=4,
            workers=2,
            imgsz=640,
            patience=20,
            seed=42,
            amp=True,
            pretrained=True,
        )
        self.assertEqual(settings(cfg, True), cfg)
        for key, value in [
            ("device", "1"),
            ("model", "untrusted.pt"),
            ("imgsz", 641),
            ("batch", -1),
        ]:
            with self.assertRaises(ValueError):
                settings(cfg | {key: value}, True)
        with self.assertRaises(ValueError):
            settings(cfg, False)
        from tools.trainer.training import METRICS

        (self.root / "results.csv").write_text(
            "epoch," + ",".join(METRICS) + "\n1,1,2,3,4,5,6,7\n2,2,"
        )
        self.assertEqual(curves(self.root), [[1, 1, 2, 3, 4, 5, 6, 7]])

    def test_local_api(self):
        with server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler) as web:
            with patch.object(server, "environment", return_value={"GPU": None}):
                web.jobs = server.Jobs()
            threading.Thread(target=web.serve_forever, daemon=True).start()
            try:
                conn = HTTPConnection("127.0.0.1", web.server_port)

                def request(path, data=None, key=""):
                    conn.request(
                        "GET" if data is None else "POST",
                        path,
                        json.dumps(data) if data is not None else None,
                        {"X-Session": key},
                    )
                    response = conn.getresponse()
                    return response.status, response.read()

                key = json.loads(request("/init")[1])["key"]
                for resource in ("/", "/style.css", "/app.js"):
                    self.assertEqual(request(resource)[0], 200)
                data = dict(root=str(self.root))
                self.assertEqual(request("/audit", data)[0], 403)
                self.assertEqual(request("/start", data, key)[0], 400)
                self.assertEqual(request("/audit", data, key)[0], 200)
                self.assertEqual(request("/preview", data | {"index": 0}, key)[0], 200)
                self.assertEqual(request("/detail", dict(id="../"), key)[0], 400)
                self.assertEqual(request("/stop", {}, key)[0], 400)
            finally:
                web.shutdown()


class RecognitionTests(unittest.TestCase):
    def test_dwell_and_rearm(self):
        f = Stabilizer()
        sequence = [
            (0, 0),
            (0, 0.399),
            (0, 0.4),
            (0, 1),
            (None, 1.1),
            (0, 1.2),
            (0, 1.6),
            (12, 2),
            (12, 2.4),
            (0, 3),
            (0, 3.4),
            (None, 4),
            (None, 4.5),
            (0, 5),
            (0, 5.4),
        ]
        self.assertEqual(
            [v for label, t in sequence if (v := f.update(label, t)) is not None], [0, 12, 0, 0]
        )

    def test_guide_and_export(self):
        guide = Guide(1, 2)
        for i in range(15):
            guide.begin(0)
            label = i if i < 13 else None
            guide.update(label, 0)
            guide.update(label, 0.4)
            guide.update(label, 2)
        self.assertTrue(guide.done)
        self.assertTrue(all(row["success"] for row in guide.rows))
        with tempfile.TemporaryDirectory() as temp:
            name = guide.export({}, Path(temp))
            with (Path(temp) / (name + "_trials.csv")).open(encoding="utf-8-sig") as f:
                self.assertEqual(len(list(csv.DictReader(f))), 15)
            self.assertTrue(
                json.loads((Path(temp) / (name + ".json")).read_text(encoding="utf8"))["complete"]
            )

    def test_false_trigger_wrong_and_timeout(self):
        g = Guide(1, 2)
        g.plan = [13, 0, 1]
        for label in (2, 2, None):
            g.begin(0)
            for t in (0, 0.5, 2):
                g.update(label, t)
        self.assertFalse(any(r["success"] for r in g.rows))

    def test_camera_resolution_fallback(self):
        cap = Mock()
        cap.get.side_effect = [640, 1280, 720]
        detector.configure_capture(cap)
        self.assertEqual([c.args[1] for c in cap.set.call_args_list], [1920, 1080, 1280, 720])
        cap.reset_mock()
        cap.get.side_effect = [1920, 1080]
        detector.configure_capture(cap)
        self.assertEqual(cap.set.call_count, 2)

    def test_camera_pixels_and_overlay(self):
        frame = np.zeros((180, 320, 3), np.uint8)
        frame[:, :80] = 255
        before = frame.copy()
        cfg = dict(mirror=True, boxes=True)
        out = np.zeros_like(frame)
        with patch("tools.detector.display.cv2.resize") as resize:
            draw_camera(out, frame, None, cfg, 1)
            resize.assert_not_called()
        np.testing.assert_array_equal(out, frame[:, ::-1])
        out = np.zeros((540, 640, 3), np.uint8)
        draw_camera(out, frame, Detection(0, 0.9, (40, 45, 100, 135)), cfg, 1)
        # Fit to 640 x 360, mirrored x=440..560, vertically centered at y=90.
        np.testing.assert_array_equal(out[240, 440], [176, 216, 115])
        np.testing.assert_array_equal(out[240, 560], [176, 216, 115])
        np.testing.assert_array_equal(frame, before)
        self.assertFalse(out[:90].any())
        self.assertFalse(out[450:].any())

    def test_guide_reference_resolution(self):
        seals = [reference(i, 260) for i in range(12)]
        self.assertEqual(len({im.tobytes() for im in seals}), 12)
        for im in seals:
            self.assertEqual(im.width, 260)
            self.assertLess(im.height, im.width)
            # The original sheet has a black frame around every cell.
            pixels = np.asarray(im)
            self.assertGreater(pixels[[0, -1]].mean(), 220)
        root = Path(__file__).resolve().parents[1]
        with Image.open(root / "tools/collector/ui/cross.png") as cross:
            expected = cross.convert("RGB").resize((260, 260), Image.Resampling.LANCZOS)
        self.assertEqual(reference(12, 260).tobytes(), expected.tobytes())

    def test_mock_window_keys(self):
        model = SimpleNamespace(
            path="demo.pt",
            device="cpu",
            predict=lambda *a: (
                Detection(0, 0.91, (5, 5, 35, 35)),
                dict(preprocess=1, inference=2, postprocess=3),
            ),
        )
        args = SimpleNamespace(camera=0, conf=0.6, iou=0.5, size=640, repeats=1, timeout=4)
        keys = [ord(k) for k in "+-[]ibmdgfrg"] + [0x7A0000, 27]
        with patch.object(detector, "Camera") as cam, patch.object(detector, "cv2") as cv:
            cam.return_value.read.return_value = (np.zeros((90, 160, 3), dtype=np.uint8), 0, 30)
            cv.getWindowImageRect.return_value = (0, 0, 1366, 768)
            cv.waitKeyEx.side_effect = keys
            cv.getWindowProperty.return_value = 1
            detector.run(args, model)
            self.assertEqual(cv.imshow.call_count, len(keys))
            self.assertEqual(cv.imshow.call_args.args[1].shape, (768, 1366, 3))
            self.assertEqual(
                [call.args[-1] for call in cv.setWindowProperty.call_args_list],
                [cv.WINDOW_FULLSCREEN, cv.WINDOW_NORMAL],
            )
            cam.return_value.close.assert_called_once()
