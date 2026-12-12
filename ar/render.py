"""OpenGL compositor. Coordinates in shader space use screen height as one unit."""

from functools import lru_cache
from math import cos, sin, tau
from pathlib import Path

import moderngl as gl
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from ar.casting import Spell, LAUNCH, IMPACT
from ar.models import ASSETS

HERE = Path(__file__).resolve().parent
QUAD = """#version 330
out vec2 uv;
void main(){
    vec2 pos=vec2(gl_VertexID==1?2.:0.,gl_VertexID==2?2.:0.);
    gl_Position=vec4(pos*2.-1.,0.,1.);
    uv=vec2(pos.x,1.-pos.y);
}
"""
PANEL = """#version 330
in vec2 uv;
out vec4 frag;
uniform sampler2D image, field;
uniform float opacity, reveal;
void main(){
    vec4 c=texture(image,uv);
    float n=texture(field,uv*vec2(.13,.4)).r;
    float ink=1.-smoothstep(reveal,reveal+.08,uv.y+.13*n);
    frag=vec4(c.rgb,c.a*opacity*ink);
}
"""
SPARK = """#version 330
in vec4 tint;
out vec4 frag;
void main(){
    float r=length(gl_PointCoord-.5);
    frag=vec4(tint.rgb+(1.-smoothstep(.0,.23,r))*.75,tint.a*(1.-smoothstep(.08,.5,r)));
}
"""


@lru_cache(maxsize=1)
def seal():
    img = Image.new("RGBA", (768, 768))
    d = ImageDraw.Draw(img)
    for r, w in [(352, 7), (340, 2), (258, 5), (246, 2), (167, 6), (90, 4), (80, 2)]:
        d.ellipse((384 - r, 384 - r, 384 + r, 384 + r), outline="white", width=w)

    def point(r, a):
        return (384 + r * cos(a), 384 + r * sin(a))

    for i in range(96):
        a = i * tau / 96
        d.line((point(354, a), point(378 if i % 8 == 0 else 362, a)), fill="white", width=4)
    font = ImageFont.truetype(str(ASSETS / "YujiBoku-Regular.ttf"), 59)
    for i, ch in enumerate("子丑寅卯辰巳午未申酉戌亥"):
        a = i * tau / 12
        d.text(point(299, a), ch, font=font, fill="white", anchor="mm")
        d.line(
            [point(248, a), point(95, a + tau / 6), point(248, a + tau / 3)], fill="white", width=5
        )
        d.line([point(258, a + tau / 24), point(340, a + tau / 24)], fill="white", width=3)
    for i in range(3):
        pts = [point(10 + j * 1.42, i * tau / 3 + j * 0.038) for j in range(48)]
        d.line(pts, fill="white", width=12)
    return img


def geometry(size, frame_shape):
    aspect = size[0] / size[1]
    source = frame_shape[1] / frame_shape[0]
    crop = (min(1.0, aspect / source), min(1.0, source / aspect))
    return aspect, crop


def project(pos, aspect, crop):
    return ((0.5 + (pos[0] - 0.5) / crop[0]) * aspect, 0.5 + (pos[1] - 0.5) / crop[1])


def shader(name):
    text = (HERE / name).read_text(encoding="utf8")
    common = (HERE / "trajectory.glsl").read_text(encoding="utf8")
    text = text.replace(
        "#version 330",
        f"#version 330\n#define LAUNCH_TIME {LAUNCH}\n#define HIT_TIME {IMPACT}\n{common}",
    )
    for include in ("moon.glsl", "guardian.glsl", "companion.glsl"):
        if include in text:
            text = text.replace(
                f'#include "{include}"', (HERE / include).read_text(encoding="utf8")
            )
    return text


def pose_uniforms(state, now, aspect, crop):
    """Anchor iris masks and guardian heads to the same aspect-corrected frame."""
    pose = state.pose
    age = state.age(now)
    fade = 0.0 if pose is None else max(0.0, min(1.0, 1.7 - (now - state.pose_seen) * 6.0))
    eyes = {}
    for i in (0, 1):
        if pose:
            eye = pose.eyes[i]
            visible = (state.moon_since is not None or state.lit_eye == i) and not eye.closed
            eyes[f"iris{i}"] = (
                *project(eye.iris, aspect, crop),
                eye.radius / crop[1],
                fade if visible else 0.0,
            )
            eyes[f"lid{i}"] = (
                *project(eye.center, aspect, crop),
                eye.width / crop[1],
                max(eye.height / crop[1], 0.0001),
            )
        else:
            eyes[f"iris{i}"] = (0.0, 0.0, 0.01, 0.0)
            eyes[f"lid{i}"] = (0.0, 0.0, 0.01, 0.01)
    eyes["eyeAngles"] = tuple(e.roll for e in pose.eyes) if pose else (0.0, 0.0)
    eyes["moonSide"] = state.moon_side
    companion = (0.5 * aspect, 0.56, 0.23, 0.0)
    leap = -1.0
    if state.leap_at is not None and pose is not None:
        leap = max(0.0, (age - state.leap_at) / 1.53)
        location = project(pose.skull or pose.center, aspect, crop)
        companion = (*location, (pose.radius or pose.width * 0.94) / crop[1], pose.roll)
    eyes["poseAngles"] = (pose.yaw, pose.pitch) if pose else (0.0, 0.0)

    def closure(eye):
        return 1.0 if eye.closed else max(0.0, min(1.0, (eye.blink - 0.18) * 1.85))

    eyes["expression"] = (
        (closure(pose.eyes[0]), closure(pose.eyes[1]), pose.jaw) if pose else (0.0, 0.0, 0.0)
    )
    return eyes, companion, leap, fade


class Renderer:
    def __init__(self, ctx):
        self.ctx = ctx
        self.scene = ctx.program(vertex_shader=QUAD, fragment_shader=shader("scene.frag"))
        self.quad = ctx.vertex_array(self.scene, [])
        self.panel = ctx.program(vertex_shader=QUAD, fragment_shader=PANEL)
        self.overlay = ctx.vertex_array(self.panel, [])
        self.panel["image"] = 10
        self.panel["field"] = 3
        rng = np.random.default_rng(314)
        self.particles = ctx.program(vertex_shader=shader("particles.vert"), fragment_shader=SPARK)
        self.seeds = ctx.buffer(rng.random((420, 4), dtype=np.float32).tobytes())
        self.points = ctx.vertex_array(self.particles, [(self.seeds, "4f", "seed")])
        self.tex = {}
        self.panels = {}
        self.bg = None
        self.history = []
        self.generation = -1
        self.shape = (720, 1280)
        self.upload("sprites", np.asarray(Image.open(ASSETS / "spirits.png").convert("RGBA")))
        self.upload("seals", np.asarray(seal()))
        motion = self.upload(
            "motion", np.asarray(Image.open(ASSETS / "motion.png").convert("RGBA"))
        )
        motion.build_mipmaps()
        self.tex["sprites"].build_mipmaps()
        self.scene["motion"] = 11
        self.scene["matteTex"] = 12
        self.mask_generation = None
        field = self.upload("field", rng.integers(0, 256, (256, 256, 1), dtype=np.uint8))
        field.repeat_x = field.repeat_y = True
        self.upload("none", np.zeros((1, 1, 4), np.uint8))
        for i, key in enumerate(
            (
                "camera",
                "emptyRoom",
                "sprites",
                "field",
                "seals",
                "nowBody",
                "echoA",
                "echoB",
                "echoC",
                "echoD",
            )
        ):
            self.scene[key] = i

    def upload(self, key, array):
        h, w, n = array.shape
        old = self.tex.get(key)
        if old is None or old.size != (w, h) or old.components != n:
            if old is not None:
                old.release()
            old = self.tex[key] = self.ctx.texture((w, h), n)
            old.repeat_x = old.repeat_y = False
        old.write(np.ascontiguousarray(array))
        return old

    def reset(self, generation):
        if self.generation != generation:
            self.history.clear()
            self.generation = generation

    def person(self, generation, now, body):
        self.reset(generation)
        if self.history and now - self.history[-1][0] < 0.033:
            return
        # At most 12 textures. Reuse the oldest slot and sample by time, not display FPS.
        key = self.history.pop(0)[1] if len(self.history) == 12 else f"body{len(self.history)}"
        self.upload(key, body)
        self.history.append((now, key))

    def matte(self, generation, mask):
        self.upload("matte", mask)
        self.mask_generation = generation

    def draw(self, size, state, now, frame=None):
        if frame is not None:
            self.shape = frame.shape[:2]
            self.upload("camera", frame)
        self.reset(state.generation)
        if state.background is not self.bg:
            self.bg = state.background
            if self.bg is not None:
                self.upload("emptyRoom", self.bg)
        for i, name in enumerate(("camera", "emptyRoom", "sprites", "field", "seals")):
            self.tex.get(name, self.tex["none"]).use(i)
        for i, delay in enumerate((0, 0.065, 0.125, 0.19, 0.26)):
            key = "none"
            if self.history:
                key = min(self.history, key=lambda pair: abs(now - delay - pair[0]))[1]
            self.tex[key].use(5 + i)
        self.tex["motion"].use(11)
        has_mask = self.mask_generation == state.generation
        self.tex["matte" if has_mask else "none"].use(12)
        aspect, crop = geometry(size, self.shape)
        eyes, companion, leap, fade = pose_uniforms(state, now, aspect, crop)
        spell = (
            state.spell if state.started is not None and state.elapsed(now) >= state.intro else 0
        )
        target = (0.5 * aspect, 0.5, 0.1)
        wrist = (0.5 * aspect, 0.6)
        strength = 1.0
        if spell and state.anchor:
            a = state.anchor
            x, y = project((a.x, a.y), aspect, crop)
            span = a.size / crop[1]
            if spell == Spell.SPHERE:
                y -= span * 0.66
            target = (x, y, span)
            wrist = project(a.wrist, aspect, crop)
            if state.need_sample(now):
                strength = max(0.0, min(1.0, 1.5 - (now - state.last_seen) * 2.6))
        if spell == Spell.SUMMON and state.leap_at is not None:
            strength = fade
        if spell == Spell.MOON:
            target = eyes[f"iris{state.lit_eye}"][:3]
        args = dict(
            t=state.age(now),
            spell=int(spell),
            target=target,
            strength=strength,
            companion=companion,
            leap=leap,
        )
        for k, v in dict(
            args,
            aspect=aspect,
            crop=crop,
            wrist=wrist,
            variant=getattr(state, "variant", 0),
            heading=state.heading,
            haveMatte=int(has_mask),
            **eyes,
        ).items():
            self.scene[k] = v
        self.ctx.viewport = (0, 0, *size)
        self.ctx.disable(gl.BLEND)
        self.quad.render(vertices=3)
        self.ctx.enable(gl.BLEND)
        if spell in (3, 4, 5, 6, 7, 8):
            self.ctx.enable(gl.PROGRAM_POINT_SIZE)
            self.ctx.blend_func = (gl.SRC_ALPHA, gl.ONE)
            for k, v in dict(args, viewportSize=size).items():
                self.particles[k] = v
            self.points.render(gl.POINTS)
        self.ctx.blend_func = (gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA)
        self.size = size

    def paste(self, name, img, x, y, opacity=1.0, reveal=1.2):
        if self.panels.get(name) is not img:
            self.upload(name, np.asarray(img))
            self.panels[name] = img
        tex = self.tex[name]
        tex.use(10)
        self.ctx.viewport = (round(x), round(self.size[1] - y - img.height), *img.size)
        self.panel["opacity"] = opacity
        self.panel["reveal"] = reveal
        self.overlay.render(vertices=3)

    def close(self):
        for obj in [
            *self.tex.values(),
            self.quad,
            self.overlay,
            self.points,
            self.seeds,
            self.particles,
            self.scene,
            self.panel,
        ]:
            obj.release()
