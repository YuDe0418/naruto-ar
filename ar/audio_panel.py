"""Desktop audio library and preview. No camera, display renderer or tracking."""

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

import pygame as pg

from ar.audio import Audio
from ar.audio_pack import ROLES, roles_for
from ar.casting import ARTS, Spell

INK = "#25211f"
PAPER = "#f7efdb"
LINE = "#e3d4b4"
RED = "#a63424"
GOLD = "#edc689"
MUTED = "#74644e"


def label(parent, text, size=15, color=INK, bold=False, **options):
    return tk.Label(
        parent,
        text=text,
        font=("Microsoft JhengHei UI", -size, "bold" if bold else "normal"),
        bg=parent["bg"],
        fg=color,
        anchor="w",
        **options,
    )


def button(parent, text, action, bg=LINE, fg=INK, **options):
    return tk.Button(
        parent,
        text=text,
        font=("Microsoft JhengHei UI", -15, "bold"),
        command=action,
        bg=bg,
        fg=fg,
        activebackground="#87412e",
        activeforeground=PAPER,
        disabledforeground="#9f927d",
        relief="flat",
        borderwidth=0,
        padx=options.pop("padx", 13),
        pady=6,
        cursor="hand2",
        **options,
    )


class AudioPanel:
    def __init__(self, root, audio):
        self.root = root
        self.audio = audio
        self.timer = None
        self.spell = Spell.CLONE
        root.title("NarutoAR　忍術音訊")
        root.configure(bg=PAPER)
        root.minsize(850, 546)
        root.geometry(
            f"{min(980, root.winfo_screenwidth())}x{min(626, root.winfo_screenheight() - 88)}"
        )
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<Escape>", lambda event: self.stop())

        nav = tk.Frame(root, bg=INK)
        nav.pack(side="left", fill="y")
        label(nav, "忍術音訊", 23, GOLD, True).pack(padx=26, pady=(20, 14), anchor="w")
        self.tabs = {}
        for key, art in ARTS.items():
            tab = button(
                nav,
                f"{art.name}\n{art.title}",
                lambda k=key: self.select(k),
                INK,
                PAPER,
                anchor="w",
                justify="left",
                padx=24,
            )
            tab.pack(fill="both", expand=True)
            self.tabs[key] = tab

        body = tk.Frame(root, bg=PAPER)
        body.pack(fill="both", expand=True, padx=24, pady=18)
        head = tk.Frame(body, bg=PAPER)
        head.pack(fill="x")
        self.title = label(head, "", 26, INK, True)
        self.title.pack(side="left")
        self.volume_text = label(head, "", 14, MUTED, width=5)
        self.volume_text.pack(side="right")
        scale = tk.Scale(
            head,
            orient="horizontal",
            from_=0,
            to=100,
            bg=PAPER,
            troughcolor=LINE,
            activebackground=RED,
            showvalue=False,
            length=135,
            width=10,
            sliderlength=21,
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
        )
        scale.set(audio.level)
        scale.configure(command=self.set_volume)
        scale.pack(side="right", padx=7)
        self.set_volume(audio.level)
        label(head, "試聽音量", 14, MUTED).pack(side="right")

        self.mode = label(body, "", 14, RED, True)
        self.mode.pack(fill="x", pady=(4, 12))
        self.tracks = tk.Frame(body, bg=PAPER)
        self.tracks.pack(fill="x")
        self.tracks.columnconfigure(1, weight=1)

        label(body, "僅匯入有權使用的 WAV、MP3 或 OGG。更換或還原會保留備份。", 14, MUTED).pack(
            side="bottom", fill="x"
        )
        self.status = label(body, "", 14, MUTED, wraplength=570)
        self.status.pack(side="bottom", fill="x", pady=(0, 5))
        controls = tk.Frame(body, bg=PAPER)
        controls.pack(side="bottom", fill="x", pady=10)
        button(controls, "整招試聽", self.play, RED, PAPER).pack(side="left")
        button(controls, "停止  Esc", self.stop).pack(side="left", padx=8)
        label(controls, "匯入後請重新啟動主程式套用", 14, MUTED).pack(side="right")
        self.select(self.spell)

    def set_volume(self, value):
        self.audio.volume(round(float(value)) - self.audio.level)
        self.volume_text.configure(text=f"{self.audio.level}%")

    def select(self, spell):
        self.stop()
        self.spell = spell
        self.title.configure(text=ARTS[spell].name)
        for key, tab in self.tabs.items():
            tab.configure(bg=RED if key == spell else INK)
        self.refresh()
        timing = {
            Spell.MOON: "閉眼蓄力 3 秒後喊招。整招試聽在第 7 秒模擬空白鍵解除。",
            Spell.SPHERE: "第 3 秒停止持續音，播放發射與衝擊、解除音效。",
        }
        self.status.configure(text=timing.get(spell, "選擇音軌單獨試聽，或播放整招確認時機。"))

    def refresh(self):
        pack = self.audio.pack
        mixed = pack.get(self.spell, "mix") is not None
        self.mode.configure(
            text=(
                "整招使用混合音檔，單獨的語音和施放音效暫停套用。"
                if mixed
                else "施放音效使用單顆火球，按發射時機播放七次。整段音檔請選混合軌。"
                if self.spell == Spell.PHOENIX
                else "可分開匯入語音和施放音效，也可直接匯入混合音檔。"
            )
        )
        for child in self.tracks.winfo_children():
            child.destroy()
        for i, role in enumerate(roles_for(self.spell)):
            row = i * 2
            tk.Frame(self.tracks, bg=LINE, height=1).grid(
                row=row, column=0, columnspan=5, sticky="ew"
            )
            row += 1
            custom = pack.is_custom(self.spell, role)
            label(self.tracks, ROLES[role], 15, INK, True).grid(row=row, column=0, sticky="w")
            label(
                self.tracks, pack.label(self.spell, role), 14, RED if custom else MUTED, width=1
            ).grid(row=row, column=1, sticky="ew", padx=10)
            button(
                self.tracks,
                "試聽",
                lambda r=role: self.play(r),
                state="disabled" if pack.get(self.spell, role) is None else "normal",
            ).grid(row=row, column=2, pady=4)
            button(self.tracks, "匯入", lambda r=role: self.change(r), INK, PAPER).grid(
                row=row, column=3, padx=6
            )
            button(
                self.tracks,
                "還原",
                lambda r=role: self.change(r, restore=True),
                state="normal" if custom else "disabled",
            ).grid(row=row, column=4)

    def change(self, role, restore=False):
        self.stop()
        name = ROLES[role]
        try:
            if restore:
                self.audio.pack.restore(self.spell, role)
                message = f"已還原{name}，原檔已備份。"
            else:
                selected = filedialog.askopenfilename(
                    parent=self.root,
                    title=f"匯入{ARTS[self.spell].name}的{name}",
                    filetypes=[("音訊檔", "*.wav *.mp3 *.ogg")],
                )
                if not selected:
                    return
                path = Path(selected)
                self.audio.pack.install(self.spell, role, path)
                message = f"已匯入{name}　{path.name}"
        except (ValueError, OSError, pg.error) as exc:
            messagebox.showerror("無法更新音軌", str(exc), parent=self.root)
            return
        self.refresh()
        self.status.configure(text=message)

    def play(self, role=None):
        self.stop()
        if role is None:
            self.audio.preview_cast(self.spell)
            track = "整招"
        else:
            if not self.audio.audition(self.spell, role):
                self.status.configure(text="這個音軌目前沒有可播放的音檔。")
                return
            track = ROLES[role]
        self.status.configure(text=f"正在試聽　{ARTS[self.spell].name}　／　{track}")
        self.timer = self.root.after(30, self.tick)

    def tick(self):
        self.timer = None
        if self.audio.preview_tick():
            self.timer = self.root.after(30, self.tick)
        else:
            self.status.configure(text="試聽結束")

    def stop(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
            self.status.configure(text="已停止試聽")
        self.audio.stop_preview()

    def close(self):
        self.stop()
        self.root.destroy()


def build_panel(root, audio):
    return AudioPanel(root, audio)


def run_panel():
    root = tk.Tk()
    root.withdraw()
    try:
        audio = Audio(preview=True)
        if not audio.channels:
            messagebox.showerror(
                "忍術音訊", "無法開啟音訊裝置，請檢查播放裝置後再試。", parent=root
            )
            root.destroy()
            return 1
        build_panel(root, audio)
        root.deiconify()
        root.mainloop()
        return 0
    finally:
        pg.mixer.quit()
