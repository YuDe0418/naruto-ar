"""Standalone effects desk. No camera, model or audio on startup."""

from contextlib import ExitStack
import os
from time import monotonic

os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
import cv2
import moderngl as gl
import pygame as pg
import numpy as np

from ar.casting import Spell, ARTS
from ar.render import Renderer
from ar.vfx import Look, TIERS
from .controls import VIEW, WINDOW, SLIDERS, panel
from .scene import Stage, SIZE
from .monitor import Capture, Monitor


class Desk:
    def __init__(self):
        self.spell = Spell.SPHERE
        self.room = self.variant = 0
        self.t = 0.0
        self.paused = self.slow = self.shot = False
        self.pos = self.drag = None
        self.camera = self.tracker = self.packet = None
        self.stage = Stage()
        self.note = ""
        self.notice_until = 0.0
        self.record = Capture()

    @property
    def duration(self):
        return ARTS[self.spell].duration or 8.0

    @property
    def live(self):
        return self.camera is not None

    def notice(self, note):
        self.note = note
        self.notice_until = monotonic() + 3.0

    def disconnect(self):
        if self.camera:
            self.camera.close()
            self.camera = None
        if self.tracker:
            self.tracker.close()
            self.tracker = None
        self.packet = None
        self.stage.current = None
        self.stage.state.stop()
        self.stage.state.pose = None

    def close(self):
        self.record.close()
        self.disconnect()

    def action(self, key, r):
        if isinstance(key, Spell):
            self.spell = key
            self.pos = None
        elif key in TIERS:
            r.quality.set(key)
            return
        elif key == "pause":
            self.paused = not self.paused
            return
        elif key == "slow":
            self.slow = not self.slow
            return
        elif key == "shot":
            self.shot = True
            return
        elif key == "record":
            self.notice(self.record.toggle())
            return
        elif key == "reset":
            r.look = Look()
            self.pos = None
            return
        elif key == "room":
            self.room = (self.room + 1) % 3
            self.disconnect()
        elif key == "variant":
            self.variant = 1 - self.variant
        elif key == "camera":
            self.record.close()
            self.shot = False
            if self.live:
                self.disconnect()
            else:
                from tools.detector.main import Camera
                from ar.tracking import Tracker

                self.camera = Camera(0)
                self.tracker = Tracker()
                self.pos = None
                self.notice("鏡頭預覽使用即時追蹤，變身術使用測試空景。")
        self.t = 0.0
        self.paused = False
        self.packet = None
        self.stage.current = None

    def pointer(self, point, r):
        x, y = point
        if self.drag == "anchor":
            self.pos = (
                np.clip((x - VIEW.left) / VIEW.w, 0.0, 1.0),
                np.clip((y - VIEW.top) / VIEW.h, 0.0, 1.0),
            )
        elif self.drag == "seek":
            self.paused = True
            self.t = float(np.clip((x - 378) / 540, 0.0, 0.99999)) * self.duration
            self.stage.current = None
        elif self.drag:
            key, _, lo, hi = SLIDERS[self.drag[1]]
            setattr(r.look, key, lo + (hi - lo) * float(np.clip((x - 958) / 219, 0.0, 1.0)))

    def event(self, e, buttons, r, scale):
        if e.type == pg.QUIT or (e.type == pg.KEYDOWN and e.key == pg.K_ESCAPE):
            return False
        if e.type == pg.KEYDOWN:
            if pg.K_1 <= e.key <= pg.K_8:
                self.action(Spell(e.key - pg.K_0), r)
            else:
                action = {
                    pg.K_SPACE: "pause",
                    pg.K_r: "replay",
                    pg.K_s: "shot",
                    pg.K_v: "record",
                    pg.K_b: "room",
                    pg.K_c: "camera",
                    pg.K_l: "slow",
                }.get(e.key)
                if action:
                    self.action(action, r)
        if e.type == pg.MOUSEBUTTONUP:
            self.drag = None
        if e.type in (pg.MOUSEBUTTONDOWN, pg.MOUSEMOTION):
            point = tuple(round(v / scale) for v in e.pos)
            if e.type == pg.MOUSEBUTTONDOWN and e.button == 1:
                if VIEW.collidepoint(point) and not self.live:
                    self.drag = "anchor"
                for area, key in buttons:
                    if area.collidepoint(point):
                        if key == "seek" or isinstance(key, tuple):
                            self.drag = key
                        else:
                            self.action(key, r)
                        break
            self.pointer(point, r)
        return True

    def frame(self, dt, r, fb):
        if monotonic() > self.notice_until:
            self.note = ""
        if not self.paused:
            self.t += min(dt, 0.15) * (0.25 if self.slow else 1.0)
            if self.t >= self.duration:
                self.t = 0.0
                self.stage.current = None
        if self.live and (not self.paused or self.packet is None):
            img = cv2.flip(self.camera.read()[0], 1)
            key = "eclipse" if self.spell == Spell.MOON else ARTS[self.spell].tracker
            self.packet = (img, self.tracker.detect(key, img))
        img, data = self.packet or (None, None)
        keys = pg.key.get_pressed()
        self.stage.draw(
            r,
            self.spell,
            self.t,
            self.pos,
            room=self.room,
            variant=self.variant,
            webcam=img,
            fist=keys[pg.K_f],
            lost=keys[pg.K_g],
            detection=data,
        )
        rgb = (
            np.frombuffer(fb.read(components=3, alignment=1), np.uint8)
            .reshape(720, 1280, 3)[::-1]
            .copy()
        )
        if self.shot or self.record.writer:
            bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
            self.record.write(bgr)
            if self.shot:
                self.shot = False
                self.notice(self.record.snapshot(bgr))
        return pg.image.frombuffer(rgb, SIZE, "RGB")


def main():
    with ExitStack() as stack:
        pg.display.init()
        pg.font.init()
        stack.callback(pg.quit)
        desktop = pg.display.get_desktop_sizes()[0]
        scale = min(1.0, (desktop[0] - 30) / WINDOW[0], (desktop[1] - 95) / WINDOW[1])
        window = pg.display.set_mode(tuple(round(x * scale) for x in WINDOW))
        pg.display.set_caption("NarutoAR    /    VFX Preview")
        canvas = pg.Surface(WINDOW)
        ctx = gl.create_standalone_context(require=330)
        stack.callback(ctx.release)
        fb = ctx.simple_framebuffer(SIZE)
        fb.use()
        stack.callback(fb.release)
        renderer = Renderer(ctx)
        stack.callback(renderer.close)
        monitor = Monitor(ctx.info["GL_RENDERER"])
        stack.callback(monitor.close)
        desk = Desk()
        stack.callback(desk.close)
        clock = pg.time.Clock()
        buttons = []
        while True:
            dt = clock.tick(60) / 1000
            try:
                for e in pg.event.get():
                    if not desk.event(e, buttons, renderer, scale):
                        return
                preview = desk.frame(dt, renderer, fb)
            except (OSError, RuntimeError, cv2.error) as exc:
                desk.close()
                desk.shot = False
                desk.notice(str(exc)[:85])
                continue
            monitor.update()
            buttons = panel(canvas, preview, desk, renderer, monitor, desk.record, clock)
            pg.transform.smoothscale(canvas, window.get_size(), window)
            pg.display.flip()


if __name__ == "__main__":
    main()
