"""NarutoAR Windows desktop launcher. One camera, shared hand landmarks."""

import argparse
import os
import sys
from contextlib import ExitStack
from time import monotonic

os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
import cv2
import moderngl as gl
import pygame as pg

from ar import __version__
from ar.audio import Audio
from ar.casting import Spell, WINK_GAP
from ar.practice import Mode, Practice, SIGNS
from core.recognition import Recognizer, MODELS
from ar.models import prepare
from ar.render import Renderer
from ar.vfx import Quality, TIERS
from ar.tracking import Worker
from ar.ui import draw_ui, locate
from tools.detector.main import Camera, enable_dpi


def screen(fullscreen, desktop):
    # Create a fresh GL context on each display mode change. Avoid assuming
    # that SDL preserves textures across fullscreen transitions on Windows.
    pg.display.init()
    pg.display.gl_set_attribute(pg.GL_CONTEXT_MAJOR_VERSION, 3)
    pg.display.gl_set_attribute(pg.GL_CONTEXT_MINOR_VERSION, 3)
    pg.display.gl_set_attribute(pg.GL_CONTEXT_PROFILE_MASK, pg.GL_CONTEXT_PROFILE_CORE)
    width = min(1440, int(desktop[0] * 0.84), int(desktop[1] * 0.84 * 16 / 9))
    size = desktop if fullscreen else (width, round(width * 9 / 16))
    flags = pg.OPENGL | pg.DOUBLEBUF
    if fullscreen:
        flags |= pg.FULLSCREEN
    pg.display.set_caption(f"NarutoAR   /   {__version__}")
    pg.display.set_mode(size, flags)
    ctx = gl.create_context(require=330)
    return Renderer(ctx), pg.display.get_window_size()


def poll(camera):
    # Nonblocking consumer of the detector's latest-frame producer.
    with camera.ready:
        if camera.closed:
            raise RuntimeError("鏡頭讀取中斷，請確認連線及其他使用相機的程式")
        packet, camera.latest = camera.latest, None
        return packet


def run(index=0, windowed=False, mute=False, mode=Mode.FREE, model="auto", quality="medium"):
    prepare()
    enable_dpi()
    with ExitStack() as stack:
        stack.callback(pg.quit)
        audio = Audio(mute)
        tracker = Worker()
        stack.callback(tracker.close)
        camera = Camera(index)
        stack.callback(camera.close)
        pg.display.init()
        desktop = pg.display.get_desktop_sizes()[0]
        full = not windowed
        renderer, size = screen(full, desktop)

        budget = Quality(quality)
        renderer.quality = budget
        print("OpenGL", renderer.ctx.info["GL_RENDERER"])

        def release():
            renderer.close()
            renderer.ctx.release()
            pg.display.quit()

        # Register the final renderer exactly once, even after F11.
        def cleanup():
            if pg.display.get_init() and renderer:
                release()

        stack.callback(cleanup)
        state = Practice(mode, model)
        engine = None

        def load_engine():
            try:
                classifier = Recognizer(state.model)
            except (OSError, ValueError, KeyError, ImportError, EOFError) as error:
                print("結印模型載入失敗", error, file=sys.stderr)
                state.model_error = True
                state.status = "載入失敗"
                return None
            state.model = classifier.name
            state.status = "CPU"
            state.model_error = False
            return classifier

        seal_ms = 0.0
        hidden = debug = False
        frame = None
        face_picture = None
        face_time = -1.0
        painted = None
        fps = ms = 0.0
        clock = pg.time.Clock()
        entered = last = monotonic()
        if audio.problem:
            state.info(audio.problem, last, 5)
        while True:
            now = monotonic()
            for event in pg.event.get():
                if event.type == pg.QUIT:
                    return
                if event.type == pg.KEYDOWN:
                    action = {
                        pg.K_1: Mode.FREE,
                        pg.K_2: Mode.GUIDE,
                        pg.K_3: Mode.DEMO,
                        pg.K_l: "model",
                        pg.K_ESCAPE: "quit",
                        pg.K_F11: "screen",
                        pg.K_F1: "debug",
                        pg.K_SPACE: "stop",
                        pg.K_b: "capture",
                        pg.K_m: "mute",
                        pg.K_h: "hide",
                    }.get(event.key)
                elif (
                    event.type == pg.MOUSEBUTTONDOWN
                    and event.button == 1
                    and not hidden
                    and not state.busy
                ):
                    action = locate(size, event.pos, state.mode)
                else:
                    continue
                if action == "quit":
                    return
                if action == "screen":
                    full = not full
                    release()
                    renderer = None
                    renderer, size = screen(full, desktop)
                    renderer.quality = budget
                    if frame is not None:
                        renderer.upload("camera", frame)
                        renderer.shape = frame.shape[:2]
                    painted = None
                elif isinstance(action, Mode) and not state.busy:
                    state.switch(action, now)
                    entered = now
                    hidden = False
                    audio.select()
                elif action == "model" and not state.busy and state.mode != Mode.DEMO:
                    state.reset()
                    state.clear(release=True)
                    state.model = (
                        MODELS[(MODELS.index(state.model) + 1) % len(MODELS)]
                        if state.model in MODELS
                        else "auto"
                    )
                    state.model_error = False
                    engine = None
                    audio.select()
                elif action == "stop":
                    state.reset()
                    state.until = 0.0
                    entered = now
                elif action == "hide":
                    if not state.busy:
                        hidden = not hidden
                        if not hidden:
                            entered = now
                elif action == "capture" and not hidden:
                    state.capture(now)
                elif action == "debug":
                    debug = not debug
                elif action == "mute":
                    audio.muted = not audio.muted
                    audio.volume()
                elif action in ("less", "more"):
                    audio.volume(10 if action == "more" else -10)
                elif isinstance(action, Spell):
                    state.choose(action, now, audio)

            if engine is None and state.mode != Mode.DEMO and not state.model_error:
                engine = load_engine()
                now = monotonic()
            packet = poll(camera)
            if packet is not None:
                raw, last, fps = packet
                frame = cv2.flip(raw, 1)
                if state.need_sample(now):
                    tracker.submit(
                        state.tracker,
                        frame,
                        state.generation,
                        last,
                        engine if state.accepts_seals else None,
                    )
            elif now - last > 5:
                raise RuntimeError("鏡頭逾時，請確認鏡頭權限、相機編號及連線")
            if frame is None:
                clock.tick(60)
                continue

            busy = state.busy
            result = tracker.poll()
            if result and result.generation == state.generation and result.key == state.tracker:
                ms = result.latency * 1000
                if result.error:
                    print("追蹤失敗", result.error)
                    if result.key == "seals":
                        state.model_error = True
                        state.status = "載入失敗"
                    elif result.key in ("idle", "palm"):
                        state.info("自動追蹤失敗，請檢查主控台", now, 5)
                        state.palms_enabled = False
                    elif result.key in ("eyes", "eclipse"):
                        state.eyes_enabled = False
                        state.stop()
                        state.info("臉部追蹤已停用，請檢查模型檔案", now, 5)
                    else:
                        state.stop()
                        state.info("追蹤失敗，請檢查主控台訊息", now, 5)
                elif result.key in ("idle", "palm", "seals"):
                    if result.prediction is not None and state.accepts_seals:
                        seal_ms = 1000 * (now - result.sampled)
                        state.seal(*result.prediction, result.sampled, now, audio)
                    if result.key != "seals" and now - result.sampled < WINK_GAP:
                        state.idle_sample(result.targets, result.hands, result.sampled)
                        if result.picture is not None:
                            face_picture, face_time = result.picture, result.sampled
                elif result.key in ("eyes", "eclipse"):
                    if now - result.sampled < WINK_GAP:
                        state.track(result.targets, result.sampled)
                        face_picture, face_time = result.picture, result.sampled
                        if result.cutout is not None and state.spell == Spell.MOON:
                            renderer.matte(state.generation, result.cutout)
                else:
                    state.track(result.targets, now)
                    if result.cutout is not None and state.spell == Spell.CLONE:
                        renderer.person(state.generation, now, result.cutout)
            # Only capture a new frame after the countdown has elapsed.
            fresh = packet is not None and (state.capture_at is None or last >= state.capture_at)
            state.tick(now, frame if fresh else None)
            if busy and not state.busy:
                entered = now
            audio.update(state, now)
            pg.mouse.set_visible(not (state.busy or hidden))
            hover = locate(size, pg.mouse.get_pos(), state.mode)
            stats = ""
            if debug:
                name = state.tracker or "off"
                detection_label = (
                    SIGNS[state.detected]
                    if state.detected is not None and now - state.sampled < 0.35
                    else "—"
                )
                stats = (
                    (
                        f"{state.model.upper()}  {state.status}  {detection_label} {state.confidence:.2f}  {seal_ms:.0f} ms    "
                        if state.accepts_seals
                        else ""
                    )
                    + f"鏡頭 {frame.shape[1]} × {frame.shape[0]}  {fps:.0f} FPS   "
                    f"畫面 {clock.get_fps():.0f} FPS   追蹤 {name}  {ms if state.need_sample(now) else 0:.0f} ms   "
                    f"經過 {state.elapsed(now):.1f} s  VFX {budget.level}"
                    + (
                        "   眼睛 "
                        + " / ".join(f"{e.height / e.width:.2f}" for e in state.pose.eyes)
                        if state.tracker in ("eyes", "eclipse", "idle")
                        and state.pose
                        and now - state.pose_seen < 0.3
                        else ""
                    )
                )
            # Display the source frame for the face geometry and matte together.
            # With motion, even one frame of skew puts a pupil on the eyelid.
            matched = state.spell in (Spell.SUMMON, Spell.MOON) and now - face_time < 0.23
            picture = face_picture if matched else frame
            budget.sample(
                clock.get_time() / 1000,
                state.started is not None and state.elapsed(now) >= state.intro,
            )
            renderer.draw(size, state, now, picture if picture is not painted else None)
            painted = picture
            draw_ui(renderer, state, now, hover, audio, hidden, stats, entered)
            pg.display.flip()
            clock.tick(60)


def main():
    parser = argparse.ArgumentParser(description="NarutoAR 八術互動體驗")
    parser.add_argument("--windowed", action="store_true", help="視窗模式啟動")
    parser.add_argument("--mute", action="store_true", help="以靜音啟動")
    parser.add_argument("--camera", type=int, default=0, help="攝影機編號")
    parser.add_argument(
        "--mode",
        choices=("free", "guide", "demo"),
        default="free",
        help="自由、引導、展示",
    )
    parser.add_argument("--model", choices=("auto", *MODELS), default="auto", help="結印模型")
    parser.add_argument("--quality", choices=tuple(TIERS), default="medium", help="特效起始畫質")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--prepare", action="store_true", help="只準備追蹤模型，不啟用鏡頭")
    modes.add_argument("--audio", action="store_true", help="試聽合成音訊，不啟用鏡頭")
    modes.add_argument(
        "--audio-check", action="store_true", help="列出音訊來源，不啟用鏡頭或喇叭"
    )
    args = parser.parse_args()
    if args.audio_check:
        from ar.audio import audit

        return audit()
    if args.audio:
        from ar.audio_panel import run_panel

        enable_dpi()
        return run_panel()
    if args.prepare:
        prepare()
        try:
            classifier = Recognizer(args.model)
        except FileNotFoundError:
            print("追蹤模型已就緒，請依 tools/landmarks/README.md 準備分類器。")
            return
        print("追蹤與結印模型已就緒", classifier.name, classifier.threshold)
        return
    try:
        run(
            args.camera,
            args.windowed,
            args.mute,
            Mode[args.mode.upper()],
            args.model,
            args.quality,
        )
    except (OSError, RuntimeError, gl.Error, pg.error, cv2.error) as exc:
        print(
            "無法執行 NarutoAR，請檢查相機、OpenGL 3.3 驅動及模型檔案。",
            exc,
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
