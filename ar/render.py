"""OpenGL compositor. Coordinates in shader space use screen height as one unit."""

from functools import lru_cache
from math import cos, sin, tau
from pathlib import Path
import re

import moderngl as gl
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from ar.casting import Spell, LAUNCH, IMPACT
from ar.models import ASSETS
from ar.vfx import TIERS, Look, Quality, Trail, contraction
from ar.vfx.lightning import PERIOD, patterns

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
in vec2 streak;
out vec4 frag;
void main(){
    vec2 q=gl_PointCoord-.5;
    if(dot(streak,streak)>.5){
        float along=dot(q,streak);
        float across=dot(q,vec2(-streak.y,streak.x));
        q=vec2(along,across*(3.5+3.*along));
    }
    float r=length(q);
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
            [point(248, a), point(95, a + tau / 6), point(248, a + tau / 3)],
            fill="white",
            width=5,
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
        f"#version 330\n#define LAUNCH_TIME {LAUNCH}\n#define HIT_TIME {IMPACT}\n#define BOLT_PERIOD {PERIOD}\n{common}",
    )

    def include(match):
        return (HERE / "vfx/shaders" / match[1]).read_text(encoding="utf8")

    return re.sub(r'^#include "([a-z_]+\.glsl)"$', include, text, flags=re.MULTILINE)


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


class Lightning:
    """Keep the previous discharge alive while the next leader grows."""

    def __init__(self, ctx):
        self.ctx = ctx
        self.program = ctx.program(
            vertex_shader=shader("vfx/shaders/lightning.vert"),
            fragment_shader=shader("vfx/shaders/lightning.frag"),
        )
        self.patterns = patterns()
        capacity = max(data.nbytes for data, _ in self.patterns)
        self.channels = []
        self.cached = [None, None]
        for _ in range(2):
            buffer = ctx.buffer(reserve=capacity, dynamic=True)
            vao = ctx.vertex_array(
                self.program, [(buffer, "4f 4f 4f /i", "segment", "span", "pulse")]
            )
            self.channels.append((buffer, vao))

    def hand(self, aspect, wrist, tips, palm_size):
        self.program["aspect"] = aspect
        self.program["anchors"] = (*tips, wrist)
        self.program["palmSize"] = palm_size

    def draw(self, args, height, detail):
        t = args["t"]
        current = int(t / PERIOD)
        self.program["height"] = height
        self.program["target"] = args["target"]
        self.program["strength"] = args["strength"]
        self.ctx.enable(gl.BLEND)
        self.ctx.blend_equation = (gl.MAX, gl.MIN)
        try:
            for index in range(max(0, current - 1), current + 1):
                slot = index % 2
                buffer, vao = self.channels[slot]
                data, counts = self.patterns[index % len(self.patterns)]
                if self.cached[slot] != index:
                    buffer.write(data)
                    self.cached[slot] = index
                self.program["age"] = t - index * PERIOD
                vao.render(gl.TRIANGLE_STRIP, vertices=4, instances=counts[detail])
        finally:
            self.ctx.blend_equation = gl.FUNC_ADD
            self.ctx.disable(gl.BLEND)

    def release(self):
        for buffer, vao in self.channels:
            vao.release()
            buffer.release()
        self.program.release()


class Renderer:
    def __init__(self, ctx):
        self.ctx = ctx
        self.quality = Quality()
        self.lightning = Lightning(ctx)
        self.look = Look()
        self.trail = Trail()
        self.fx = None
        self.composite = ctx.program(
            vertex_shader=QUAD, fragment_shader=shader("vfx/shaders/composite.frag")
        )
        self.composite["camera"] = 0
        self.composite["fx"] = 13
        self.finish = ctx.vertex_array(self.composite, [])
        self.scene = ctx.program(vertex_shader=QUAD, fragment_shader=shader("scene.frag"))
        self.quad = ctx.vertex_array(self.scene, [])
        self.panel = ctx.program(vertex_shader=QUAD, fragment_shader=PANEL)
        self.overlay = ctx.vertex_array(self.panel, [])
        self.panel["image"] = 10
        self.panel["field"] = 3
        rng = np.random.default_rng(314)
        self.particles = ctx.program(
            vertex_shader=shader("particles.vert"), fragment_shader=SPARK
        )
        capacity = max(limit for _, limit in TIERS.values())
        self.seeds = ctx.buffer(rng.random((capacity, 4), dtype=np.float32).tobytes())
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
            self.trail.samples.clear()
            self.generation = generation

    def person(self, generation, now, body):
        self.reset(generation)
        if self.history and now - self.history[-1][0] < 0.033:
            return
        if self.history and now - self.history[-1][0] > 0.14:
            self.history.clear()
        # At most 12 textures. Reuse the oldest slot and sample by time, not display FPS.
        key = self.history.pop(0)[1] if len(self.history) == 12 else f"body{len(self.history)}"
        self.upload(key, body)
        self.history.append((now, key))

    def matte(self, generation, mask):
        self.upload("matte", mask)
        self.mask_generation = generation

    def release_fx(self):
        if self.fx is not None:
            self.fx.release()
            self.layer.release()
            self.fx = None

    def render_layer(self, size, args):
        if self.fx is None or self.fx.size != size:
            self.release_fx()
            self.layer = self.ctx.texture(size, 4, dtype="f2")
            self.layer.repeat_x = self.layer.repeat_y = False
            self.fx = self.ctx.framebuffer([self.layer])
        output = self.ctx.fbo
        try:
            self.fx.use()
            self.ctx.viewport = (0, 0, *size)
            self.quad.render(vertices=3)
            if args["spell"] == Spell.LIGHTNING:
                self.lightning.draw(args, size[1], tuple(TIERS).index(self.quality.level))
        finally:
            output.use()
        self.layer.use(13)

    def draw(self, size, state, now, frame=None):
        if frame is not None:
            self.shape = frame.shape[:2]
            self.upload("camera", frame)
        self.reset(state.generation)
        aspect, crop = geometry(size, self.shape)
        spell = (
            state.spell if state.started is not None and state.elapsed(now) >= state.intro else 0
        )
        self.ctx.disable(gl.BLEND)
        self.tex.get("camera", self.tex["none"]).use(0)
        self.tex["field"].use(3)  # Also sampled by the UI during idle frames.
        self.composite["crop"] = crop
        self.composite["spell"] = int(spell)
        self.size = size
        if spell:
            args = self.scene_inputs(state, now, aspect, crop)
            self.render_layer(self.quality.size(size), args)
            self.composite["aspect"] = aspect
            self.composite["t"] = args["t"]
            self.composite["stepUV"] = (1.0 / size[0], 1.0 / size[1])
            self.composite["bloom"] = self.look.glow if self.quality.level != "low" else 0.0
            self.composite["gain"] = self.look.brightness
        self.ctx.viewport = (0, 0, *size)
        self.finish.render(vertices=3)
        self.ctx.enable(gl.BLEND)
        if spell and spell not in (Spell.CLONE, Spell.CHANGE):
            self.sparks(args)
        self.ctx.blend_func = (gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA)

    def scene_inputs(self, state, now, aspect, crop):
        spell = state.spell
        if state.background is not self.bg:
            self.bg = state.background
            if self.bg is not None:
                self.upload("emptyRoom", self.bg)
        self.tex.get("emptyRoom", self.tex["none"]).use(1)
        self.tex["sprites"].use(2)
        self.tex["seals"].use(4)
        for i, delay in enumerate((0, 0.065, 0.125, 0.19, 0.26)):
            key = "none"
            if self.history:
                key = min(self.history, key=lambda pair: abs(now - delay - pair[0]))[1]
            self.tex[key].use(5 + i)
        self.tex["motion"].use(11)
        has_mask = self.mask_generation == state.generation
        self.tex["matte" if has_mask else "none"].use(12)
        eyes, companion, leap, fade = pose_uniforms(state, now, aspect, crop)
        target = (0.5 * aspect, 0.5, 0.1)
        span = target[2]
        wrist = (0.5 * aspect, 0.6)
        strength = 1.0
        if state.anchor:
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
        collapse = contraction(state, now)
        strength *= collapse
        if spell in (Spell.SPHERE, Spell.LIGHTNING):
            target = (
                *target[:2],
                max(0.003, target[2] * max(0.07, collapse) * self.look.size),
            )
        tips = state.anchor.tips if spell == Spell.LIGHTNING and state.anchor else ()
        self.scene["fingerCount"] = len(tips)
        projected = tuple(project(pt, aspect, crop) for pt in tips)
        projected += (target[:2],) * (5 - len(projected))
        self.scene["tips"] = projected
        if spell == Spell.LIGHTNING:
            self.lightning.hand(aspect, wrist, projected, span)
        if spell in (Spell.LIGHTNING, Spell.SPHERE):
            trail = self.trail.update(now, target[:2])
            self.scene["trail"] = trail
            if spell == Spell.LIGHTNING:
                self.particles["drift"] = trail
        self.scene["detail"] = tuple(TIERS).index(self.quality.level)
        self.scene["effectScale"] = self.look.size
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
        ).items():
            self.scene[k] = v
        for k, v in eyes.items():
            program = self.composite if k in self.composite else self.scene
            program[k] = v
        return args

    def sparks(self, args):
        count = round(self.quality.limit * min(1.0, max(0.0, self.look.particles)))
        if args["spell"] == Spell.LIGHTNING:
            count = round(count * 0.38)
        if count:
            self.ctx.enable(gl.PROGRAM_POINT_SIZE)
            self.ctx.blend_func = (gl.SRC_ALPHA, gl.ONE)
            for k, v in dict(args, viewportSize=self.size).items():
                self.particles[k] = v
            self.particles["effectScale"] = self.look.size
            self.points.render(gl.POINTS, vertices=count)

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
        self.release_fx()
        for obj in [
            self.lightning,
            self.finish,
            self.composite,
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
