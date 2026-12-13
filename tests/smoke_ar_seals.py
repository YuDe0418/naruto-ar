"""Optional local integration test. Uses only validation images in RAM.
Hidden window, silent audio, shared landmark inference.
No camera, training or test-split access. No frame is saved.
"""

from pathlib import Path
from functools import lru_cache
import os
import sys
from time import monotonic
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["SDL_AUDIODRIVER"] = "dummy"
import cv2
import pygame as pg
import main
from ar.practice import Mode, SEQUENCES
from ar.models import ROOT
from ar.casting import Spell
from ar.ui import FIRST, ROW, menu_position, zoom
from smoke_ar_window import FakeCamera, hidden_mode


def integrated():
    paths = ROOT / "tools/collector/dataset/images/val"
    labels = {n for sequence in SEQUENCES.values() for n in sequence}
    samples = {n: sorted(paths.glob(f"sv_{n:02}_*.jpg")) for n in labels}
    assert all(samples.values())

    @lru_cache(6)
    def read(path):
        raw = cv2.imread(str(path))
        assert raw is not None
        return raw

    initial = main.Recognizer().name
    plan = list(SEQUENCES) + [Spell.PHOENIX]
    current = 0
    feed = 12
    start = monotonic()
    since = start
    frames = 0
    timings = {}
    arrivals = []
    sampled = None
    last_progress = -1
    draw = main.draw_ui
    selected = False
    transitioned = False
    complete = []
    changed = False

    class Replayed(FakeCamera):
        @FakeCamera.latest.getter
        def latest(self):
            if monotonic() - start > 75:
                raise TimeoutError((current, feed, last_progress))
            # Cycle validation images in capture order, including missed detections.
            paths = samples[feed]
            idx = int(max(0, monotonic() - since) * 6) % len(paths)
            return read(paths[idx]), monotonic(), 30.0

    def key(k):
        pg.event.post(pg.event.Event(pg.KEYDOWN, key=k))

    def click(x, y):
        pg.event.post(pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=(round(x), round(y))))

    def observe(renderer, state, now, hover, audio, hidden, debug, entered):
        nonlocal current, feed, frames, since, last_progress, selected, transitioned, changed
        nonlocal sampled
        if state.sampled is not None and state.sampled != sampled:
            sampled = state.sampled
            arrivals.append((now - sampled) * 1000)
        draw(renderer, state, now, hover, audio, hidden, debug, entered)
        assert renderer.ctx.error == "GL_NO_ERROR"
        assert not state.model_error
        frames += 1
        if current == len(plan):
            if state.mode == Mode.DEMO:
                key(pg.K_ESCAPE)
            elif not state.busy and state.model == initial:
                key(pg.K_l)
            elif state.model != initial and state.sampled is not None:
                changed = True
                key(pg.K_3)
            return
        goal = plan[current]
        if state.busy:
            assert state.spell == goal, (state.spell, goal)
            assert not state.accepts_seals
            # Keep a subset of effects on screen long enough to sample real render timing.
            if goal in (Spell.CLONE, Spell.SUMMON, Spell.FIRE):
                if state.started is None or state.age(now) <= 0:
                    return
                times = timings.setdefault(goal.name, [])
                times.append(now)
                if now - times[0] < 1.3:
                    return
            complete.append((state.mode.value, goal.name))
            print("Matched", state.mode, goal.name, flush=True)
            current += 1
            if current < len(plan):
                feed = SEQUENCES[plan[current]][0]
            last_progress = -1
            key(pg.K_SPACE)
            return
        if current == len(plan) - 1 and not selected:
            sc = zoom(renderer.size)
            if not transitioned:
                click(168 * sc, 54 * sc)
                transitioned = True
                return
            assert state.mode == Mode.GUIDE
            top, factor = menu_position(renderer.size[1], sc, Mode.GUIDE)
            click(131 * factor, top + factor * (FIRST + (int(goal) - 0.5) * ROW))
            selected = True
            return
        if state.mode == Mode.GUIDE:
            assert state.guide == goal
        if state.status == "載入中":
            return
        if last_progress != state.progress:
            last_progress = state.progress
            since = now
        feed = SEQUENCES[goal][state.progress]
        if now - since > 7.0:
            raise AssertionError(
                (goal, state.progress, feed, state.detected, state.confidence, state.tracker)
            )

    with (
        patch.object(main, "Camera", Replayed),
        patch.object(main, "draw_ui", observe),
        patch.object(pg.display, "set_mode", hidden_mode),
    ):
        with patch.object(main, "Practice", wraps=main.Practice) as practice:

            def ready(*args):
                from ar.practice import Practice

                session = Practice(*args)
                session.background = read(samples[12][0]).copy()
                return session

            practice.side_effect = ready
            main.run(windowed=True, mute=True)
    assert len(complete) == 7 and selected and changed
    assert "ultralytics" not in sys.modules and "ar.yolo" not in sys.modules
    import numpy as np
    import json

    fps = {k: round((len(v) - 1) / (v[-1] - v[0]), 1) for k, v in timings.items()}
    metrics = dict(
        casts=complete, fps=fps, latency_ms_p50_p95=np.percentile(arrivals, [50, 95]).tolist()
    )
    print(metrics)
    (ROOT / ".local/landmarks/window.json").write_text(json.dumps(metrics, indent=2))
    print("mean loop FPS including startup", round(frames / (monotonic() - start), 1))
    print(
        "Verified six free casts, guided Phoenix, L model swap and new inference.", frames, "frames"
    )


if __name__ == "__main__":
    integrated()
