"""Verify the Windows audio manager using an invisible Tk root and dummy mixer."""

from pathlib import Path
import sys
import os
import tkinter as tk

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame as pg
from ar.audio import Audio
from ar.audio_pack import roles_for
from ar.audio_panel import build_panel
from ar.casting import Spell
from tools.detector.main import enable_dpi


def verify_layout(widget):
    for child in widget.winfo_children():
        if not child.winfo_ismapped():
            raise AssertionError(f"unmapped {child}")
        if isinstance(child, (tk.Label, tk.Button)) and child.cget("text"):
            import tkinter.font as tkfont

            f = tkfont.Font(font=child.cget("font"))
            width = max(f.measure(line) for line in child.cget("text").splitlines())
            if width > child.winfo_width() + 2 and not int(child.cget("wraplength")):
                raise AssertionError((child.cget("text"), width, child.winfo_width()))
        assert child.winfo_y() + child.winfo_height() <= widget.winfo_height() + 2
        assert child.winfo_x() + child.winfo_width() <= widget.winfo_width() + 2
        verify_layout(child)


def smoke():
    enable_dpi()
    root = tk.Tk()
    root.withdraw()
    root.attributes("-alpha", 0)
    audio = Audio(preview=True)
    panel = build_panel(root, audio)
    try:
        root.deiconify()
        for geometry in ("980x626", "850x546"):
            root.geometry(geometry)
            for spell in Spell:
                panel.select(spell)
                root.update()
                verify_layout(root)
                panel.play()
                assert audio.active == spell
                panel.stop()
                assert not audio.preview_tick()
                for role in roles_for(spell):
                    panel.play(role)
                    assert audio.preview_tick()
                    panel.stop()
            print("Verified", len(Spell), "tabs at", geometry)
        assert not hasattr(audio.pack, "install")
        assert set(roles_for(Spell.SPHERE)) == {"voice", "effect", "loop", "launch", "release"}
        print("Verified synthesized-only playback")
    finally:
        panel.close()
        pg.mixer.quit()


if __name__ == "__main__":
    smoke()
