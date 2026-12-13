---
name: naruto-ar-vfx
description: Develop and test NarutoAR ModernGL effects, compositing, particles and the VFX preview. Use for visual changes to the eight techniques and GPU performance work.
---

Follow the project's development authorization and privacy rules. Keep ar.render.Renderer shared by the live app and preview. Check casting.py and audio.py for the existing contract before editing a visual cue.

* For shader changes read [shader design](references/shader-design.md), [lighting](references/dynamic-lighting.md) and [compositing](references/ar-compositing.md). Start with templates/effect.glsl.
* For timing and particles use [animation](references/animation-principles.md), [particles](references/particle-system.md), templates/effect.py and templates/particle.vert.
* Verify with [performance](references/performance.md). Compare identical times, variants and inputs. Report synthetic and live observations separately.
