"""Standalone CPU landmark detector v0.1.0. Same mirrored frames and rules as AR."""

import argparse
from time import perf_counter
from pathlib import Path

import cv2
import numpy as np

from core import NAMES
from core.landmarks import observe
from core.recognition import MODELS, Recognizer, SealDwell
from ar.tracking import Tracker
from tools.detector.main import Camera, enable_dpi


def frames(index, video):
    if video is None:
        camera = Camera(index)
        try:
            while True:
                frame, t, _ = camera.read()
                yield frame, t
        finally:
            camera.close()
    else:
        cap = cv2.VideoCapture(str(video))
        try:
            fps = cap.get(cv2.CAP_PROP_FPS)
            if not cap.isOpened() or not fps > 0:
                raise ValueError("無法讀取影片或 FPS")
            i = 0
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                yield frame, i / fps
                i += 1
        finally:
            cap.release()


def run(args):
    model = Recognizer(args.model)
    stable = SealDwell()
    tracker = Tracker()
    stream = frames(args.camera, args.video)
    lat = []
    events = []
    count = 0
    enable_dpi()
    try:
        hands = tracker.model("hand")
        if not args.headless:
            cv2.namedWindow("NarutoAR Landmark Detector", cv2.WINDOW_NORMAL)
            cv2.resizeWindow("NarutoAR Landmark Detector", 1280, 720)
        for raw, t in stream:
            start = perf_counter()
            frame = cv2.flip(raw, 1)
            result = observe(hands, frame)
            label, score = model.predict(result.xyz)
            ms = (perf_counter() - start) * 1000
            if len(lat) < 10000:
                lat.append(ms)
            count += 1
            event = stable.update(label, t)
            if event is not None:
                events.append((round(t, 2), NAMES[event]))
                print("Confirmed", NAMES[event], round(t, 2), flush=True)
            if args.headless:
                continue
            for p in result.xyz:
                for x, y, _ in p:
                    cv2.circle(
                        frame, (round(x * len(frame)), round(y * len(frame))), 4, (80, 250, 240), -1
                    )
            name = "Unknown" if label is None else NAMES[label]
            line = f"{model.name.upper()}   {name} {score:.2f}    hands {len(result.xyz)}/2   {ms:.0f} ms"
            line2 = f"Hold {min(stable.elapsed, stable.hold):.2f} / {stable.hold:.1f}s     Last: {events[-1][1] if events else '-'}    Q: exit"
            cv2.rectangle(frame, (0, 0), (min(frame.shape[1], 700), 94), (27, 24, 23), -1)
            for i, text in enumerate([line, line2]):
                cv2.putText(
                    frame,
                    text,
                    (14, 36 + 40 * i),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (210, 240, 255),
                    2,
                    cv2.LINE_AA,
                )
            cv2.imshow("NarutoAR Landmark Detector", frame)
            if cv2.waitKey(1) & 255 in (27, ord("q")):
                break
        if not count:
            raise ValueError("沒有可讀取的影格")
        print("frames", count, "events", len(events), "ms p50/p95", np.percentile(lat, [50, 95]))
    finally:
        stream.close()
        tracker.close()
        if not args.headless:
            cv2.destroyAllWindows()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=("auto", *MODELS), default="auto")
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--video", type=Path)
    parser.add_argument("--headless", action="store_true")
    options = parser.parse_args()
    if options.headless and options.video is None:
        parser.error("--headless requires --video")
    run(options)
