"""720p, synthetic inputs, camera upload and GPU completion, no UI or encoding."""
import json
from time import perf_counter

import moderngl as gl
import numpy as np
from PIL import Image, ImageDraw

from ar import __version__
from ar.casting import ARTS, Spell
from ar.models import CACHE
from ar.render import Renderer
from ar.ui import font
from ar.vfx import TIERS
from .scene import Stage, SIZE, MOMENTS

OUTPUT = CACHE / "vfx"


def compare(before, after):
    # Keep every pair adjacent, at identical pose, time, and scale.
    sheet=Image.new("RGB",(1664,1168),"#0e151f")
    pen=ImageDraw.Draw(sheet)
    pen.text((20,18),"NarutoAR    /    八術特效比較",font=font(28),fill="#f2f5f9")
    pen.text((1642,27),"720p   ·   合成輸入   /   同一施放時間",font=font(17),fill="#a0b1c4",anchor="ra")
    for i,spell in enumerate(Spell):
        x=20+(i//4)*822
        y=74+(i%4)*272
        pen.text((x,y),ARTS[spell].name,font=font(19),fill="#e9eff8")
        pen.text((x+153,y+2),f"{MOMENTS[i]:.2f} s",font=font(15),fill="#9eb0c2")
        for j,folder in enumerate((before,after)):
            left=x+j*404
            pen.text((left+398,y+1),"v"+folder.name+("   Medium" if j else ""),font=font(17),anchor="ra",fill="#67e3cc" if j else "#a0b1c4")
            with Image.open(folder/(spell.name+".png")) as pic:
                sheet.paste(pic.resize((400,225),Image.Resampling.LANCZOS),(left,y+32))
    sheet.save(after/"comparison.png")


def benchmark(frames=80,renderer_type=Renderer,version=__version__):
    folder=OUTPUT/version
    folder.mkdir(exist_ok=True,parents=True)
    ctx=gl.create_standalone_context(require=330)
    fb=ctx.simple_framebuffer(SIZE)
    fb.use()
    renderer=renderer_type(ctx)
    stage=Stage()
    results={"adapter":ctx.info["GL_RENDERER"],"version":version,"size":SIZE,"frames":frames,
             "columns":["mean_ms","p95_ms","fps"]}
    print(results,flush=True)
    try:
        for level in TIERS if hasattr(renderer,"quality") else ("baseline",):
            if level in TIERS:
                renderer.quality.set(level)
            stats={}
            for spell in (None,*Spell):
                name=spell.name if spell else "IDLE"
                t=MOMENTS[spell-1] if spell else .5
                times=[]
                for step in range(-8,frames):
                    start=perf_counter()
                    stage.draw(renderer,spell,t+step/(frames*3))
                    ctx.finish()
                    if step>=0:
                        times.append((perf_counter()-start)*1000)
                    if step==0 and level in ("medium","baseline") and spell:
                        image=Image.frombytes("RGB",SIZE,fb.read()).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                        image.save(folder/(name+".png"))
                assert ctx.error=="GL_NO_ERROR"
                mean=np.mean(times)
                stats[name]=[round(float(n),2) for n in (mean,np.percentile(times,95),1000/mean)]
            results[level]=stats
            print(level,stats,flush=True)
        (folder/"timings.json").write_text(json.dumps(results,indent=2),encoding="utf8")
        before=OUTPUT/"1.1.0"
        if before!=folder and all((before/(s.name+".png")).exists() for s in Spell):
            compare(before,folder)
    finally:
        renderer.close()
        fb.release()
        ctx.release()


if __name__=="__main__":
    benchmark()
