import ctypes
import getpass
import os
import queue
import shutil
import sys
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(HERE.parent))

from main_scale import scale_for
from theme import ASSETS, THEME, color


def enable_dpi_awareness():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass


def register_fonts():
    files = [ASSETS / "fonts" / f for f in THEME["fonts"]["files"]]
    if sys.platform.startswith("win"):
        for f in files:
            try:
                ctypes.windll.gdi32.AddFontResourceExW(str(f), 0x10, 0)
            except Exception:
                pass
        return
    target = Path.home() / ("Library/Fonts" if sys.platform == "darwin" else ".local/share/fonts")
    try:
        target.mkdir(parents=True, exist_ok=True)
        for f in files:
            if f.exists() and not (target / f.name).exists():
                shutil.copy2(f, target / f.name)
    except OSError:
        pass


enable_dpi_awareness()
register_fonts()

import customtkinter as ctk

import glass
from data import load_all, load_config
from screens import SCREENS
from widgets import CardSpec, GlassCard, IconButton, NavBar, PillTabs, UI, ListPopover
from screens.base import initials

NAV = ["overview", "regions", "trends", "quality", "governance", "settings"]


class App:
    def __init__(self):
        try:
            ctk.deactivate_automatic_dpi_awareness()
        except AttributeError:
            pass
        ctk.set_appearance_mode("dark")
        self.root = ctk.CTk(fg_color=color("bg_dark"))
        self.root.title("Scotland Skill-Gap Dashboard")
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        ctk.set_widget_scaling(scale_for(sw, sh))
        mw, mh = THEME["min_size"]
        self.root.minsize(int(mw * min(1, sw / 1920)), int(mh * min(1, sh / 1080)))
        self.canvas = tk.Canvas(self.root, bg=color("bg_dark"), highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self.ui = UI(self.canvas)
        self.cfg = load_config()
        self.data = load_all(self.cfg)
        self.out_dir = HERE.parent / self.cfg["output_dir"]
        self.gov_dir = HERE.parent / self.cfg["governance_dir"]
        self.user = self.cfg.get("user_name") or getpass.getuser().split(".")[0].title()
        self.settings = {"hide_small_cells": False, "show_notices": True, "side_nav": True}
        self.state = {}
        self.screens = {cls.key: cls(self) for cls in SCREENS}
        self.current, self.history = "overview", []
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.results = queue.Queue()
        self.bg_cache = glass.LRU(4)
        self.full_cache = glass.LRU(2)
        self.card_cache = glass.LRU(240)
        self.gen = 0
        self.pending = None
        self.size = (0, 0)
        self.hovered = None
        self.pressed = None
        self.overlay = None
        self.root.bind("<Configure>", self.on_configure)
        self.canvas.bind("<Motion>", self.on_motion)
        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.canvas.bind("<Leave>", lambda e: self.set_hover(None))
        self.maximise()
        self.root.after(15, self.poll)
        self.root.after(60, self.render)

    def maximise(self):
        try:
            self.root.state("zoomed")
        except tk.TclError:
            try:
                self.root.attributes("-zoomed", True)
            except tk.TclError:
                self.root.geometry(f"{self.root.winfo_screenwidth()}x{self.root.winfo_screenheight()}+0+0")

    def on_configure(self, event):
        if event.widget is not self.root:
            return
        size = (self.canvas.winfo_width(), self.canvas.winfo_height())
        if size == self.size:
            return
        if self.pending:
            self.root.after_cancel(self.pending)
        self.pending = self.root.after(THEME["resize_debounce_ms"], self.render)

    def layout(self, w, h, S):
        px = lambda v: int(round(v * S))
        m, gap = px(THEME["space"]["margin"]), px(THEME["space"]["gap"])
        header = px(THEME["space"]["header"])
        n = len(NAV)
        side = self.settings["side_nav"] and w / max(1, h) >= 1.45
        if side:
            nav_w, nav_h = px(THEME["space"]["nav"]), n * px(76) + px(28)
            nav = (m, (h - nav_h) / 2, m + nav_w, (h + nav_h) / 2)
            content = (m + nav_w + gap * 1.4, m + header, w - m, h - m)
        else:
            nav_w, nav_h = n * px(80) + px(28), px(THEME["space"]["nav"])
            nav = ((w - nav_w) / 2, h - m - nav_h, (w + nav_w) / 2, h - m)
            content = (m, m + header, w - m, h - m - nav_h - gap)
        return side, nav, content

    def render(self):
        self.pending = None
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        if w < 50 or h < 50:
            self.root.after(50, self.render)
            return
        self.size = (w, h)
        self.gen += 1
        S = scale_for(w, h)
        self.ui.S = S
        side, nav, content = self.layout(w, h, S)
        screen = self.screens[self.current]
        specs = screen.cards(content)
        specs.append(CardSpec("chrome.nav", nav, hover=False, radius=int(THEME["space"]["nav"] / 2)))
        self.frame = {"side": side, "nav": nav, "content": content, "specs": specs, "S": S}
        gen = self.gen
        self.executor.submit(self.build_images, gen, (w, h), specs, S)

    def build_images(self, gen, size, specs, S):
        try:
            bg_small = self.bg_cache.get_or(size, lambda: glass.make_background(size))
            bg_full = self.full_cache.get_or(size, lambda: bg_small.resize(size, glass.Image.BICUBIC))
            images = {}
            for spec in specs:
                if gen != self.gen:
                    return
                images[spec.key] = self.card_cache.get_or(spec.cache_key(S) + (size,), lambda s=spec: GlassCard.render(bg_small, s, S))
            self.results.put((gen, bg_full, images))
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.results.put((gen, None, e))

    def poll(self):
        try:
            while True:
                gen, bg, images = self.results.get_nowait()
                if gen == self.gen and bg is not None:
                    self.draw(bg, images)
        except queue.Empty:
            pass
        self.root.after(15, self.poll)

    def draw(self, bg, images):
        f = self.frame
        ui = self.ui
        ui.reset(f["S"])
        self.hovered = self.pressed = None
        ui.image(0, 0, bg)
        for spec in f["specs"]:
            GlassCard.place(ui, spec, images[spec.key])
        screen = self.screens[self.current]
        screen.draw(f["content"])
        NavBar(ui, f["nav"], [(k, self.screens[k].icon, self.screens[k].title) for k in NAV], self.current,
               self.navigate, vertical=f["side"])
        self.draw_header(screen, f["content"])
        if self.overlay:
            self.overlay()

    def notices(self):
        out = []
        d = self.data
        if d["gap_sample"]:
            out.append("Showing sample data. Run the Gap-Analysis component to see real results.")
        v = d["validation"]
        if not v.empty and v["benchmark_file"].astype(str).str.contains("ILLUSTRATIVE").any():
            out.append("Validation uses placeholder benchmark values. Add input/benchmark.csv with real survey figures.")
        gate = d["quality_gate"]
        if not gate.empty and (gate["result"] == "FAIL").any():
            out.append(f"{int((gate['result'] == 'FAIL').sum())} Definition of Done checks failed.")
        if not d["forecasts"].empty:
            out.append("Forecasts from one or two snapshots are a method demonstration only.")
        return out

    def draw_header(self, screen, content):
        ui = self.ui
        x0, _, x1, _ = content
        m = ui.px(THEME["space"]["margin"])
        top = m + ui.px(4)
        title = f"Hi {self.user}" if self.current == "overview" else screen.title
        ui.text(x0, top, title, size="h1", weight="light")
        btn = ui.px(50)
        bx = x1 - btn / 2
        cy = top + ui.px(30)
        av = ui.pill_cache.get_or(("me", btn), lambda: glass.avatar(btn, initials(self.user), color("highlight")))
        ui.image(bx, cy, av, anchor="center")
        bx -= btn + ui.px(14)
        IconButton(ui, bx, cy, "menu", lambda: self.navigate("settings"), tag="hdr:menu")
        bx -= btn + ui.px(12)
        IconButton(ui, bx, cy, "bell", self.show_notices, tag="hdr:bell", badge=len(self.notices()))
        bx -= btn + ui.px(12)
        IconButton(ui, bx, cy, "search", self.search, tag="hdr:search")
        for icon, callback, badge in screen.header_actions():
            bx -= btn + ui.px(12)
            IconButton(ui, bx, cy, icon, callback, tag=f"hdr:{icon}", badge=badge)
        if self.history:
            bx -= btn + ui.px(12)
            IconButton(ui, bx, cy, "arrow-left", self.back, tag="hdr:back")
        right = bx - btn / 2 - ui.px(20)
        if screen.subtabs:
            width = sum(ui.measure(s, "label", "medium") + ui.px(36) for s in screen.subtabs) + ui.px(8) * len(screen.subtabs)
            PillTabs(ui, right - width, cy - ui.px(19), screen.subtabs, screen.sub, lambda s: screen.set("sub", s), height=38)
            right -= width + ui.px(20)
        sub = screen.header_subtitle()
        if self.settings["show_notices"] and self.data["gap_sample"]:
            sub = "Sample data · " + sub
        ui.text(x0, top + ui.px(54), ui.fit(sub, right - x0, "label"), size="label", fill="muted")

    def on_motion(self, e):
        target = None
        for entry in reversed(self.ui.cards):
            spec = entry["spec"]
            x0, y0, x1, y1 = spec.rect
            if x0 <= e.x <= x1 and y0 <= e.y <= y1:
                target = entry if (spec.hover or spec.on_click) else None
                break
        self.set_hover(target)

    def set_hover(self, entry):
        if entry is self.hovered:
            return
        if self.hovered:
            self.canvas.itemconfigure(self.hovered["item"], image=self.hovered["photo"])
        self.hovered = entry
        if entry:
            GlassCard.variants(self.ui, entry)
            self.canvas.itemconfigure(entry["item"], image=entry["hover"])
        self.canvas.configure(cursor="hand2" if entry and entry["spec"].on_click else "")

    def on_press(self, e):
        self.ui.consumed = False
        if self.hovered and self.hovered["spec"].on_click:
            self.pressed = self.hovered
            self.canvas.itemconfigure(self.pressed["item"], image=self.pressed["pressed"])

    def on_release(self, e):
        entry, self.pressed = self.pressed, None
        if self.ui.consumed:
            self.ui.consumed = False
            return
        if entry:
            self.canvas.itemconfigure(entry["item"], image=entry["hover"])
            x0, y0, x1, y1 = entry["spec"].rect
            if x0 <= e.x <= x1 and y0 <= e.y <= y1:
                entry["spec"].on_click()

    def navigate(self, key, sub=None):
        if key != self.current:
            self.history.append(self.current)
            self.history = self.history[-20:]
        self.current = key
        if sub:
            self.state[f"{key}.sub"] = sub
        self.overlay = None
        self.render()

    def back(self):
        if self.history:
            self.current = self.history.pop()
            self.render()

    def set_setting(self, key, value):
        self.settings[key] = value
        self.render()

    def reload(self):
        self.data = load_all(self.cfg)
        self.card_cache.clear()
        self.toast("Data reloaded.")
        self.render()

    def search(self):
        g = self.data["gaps"]
        skills = sorted(g["skill"].unique())
        x = self.size[0] - self.ui.px(560)

        def pick(skill):
            self.state["trends.skill"] = skill
            self.navigate("trends", "Trends")
        ListPopover(self.root, self.ui, x, self.ui.px(100), skills, pick, title="Skills")

    def show_notices(self):
        if self.overlay:
            self.overlay = None
            self.canvas.delete("overlay")
            return
        items = self.notices() or ["No notices. Everything is up to date."]
        ui = self.ui

        def draw():
            w = ui.px(520)
            x1 = self.size[0] - ui.px(THEME["space"]["margin"])
            y0 = ui.px(THEME["space"]["margin"] + 70)
            h = ui.px(70) + len(items) * ui.px(64)
            rect = (x1 - w, y0, x1, y0 + h)
            bg = self.bg_cache.get_or(self.size, lambda: glass.make_background(self.size))
            img = glass.glass_card(bg, rect, ui.px(THEME["radius"]["card"]))
            img = glass.tint(img, -0.25)
            ui.image(rect[0], rect[1], img, tags=("overlay",))
            ui.text(rect[0] + ui.px(24), y0 + ui.px(22), "Notices", size="h3", weight="medium", tags=("overlay",))
            for i, msg in enumerate(items):
                ui.text(rect[0] + ui.px(24), y0 + ui.px(64) + i * ui.px(64), msg, size="label", fill="muted",
                        width=w - ui.px(48), tags=("overlay",))
            self.canvas.tag_bind("overlay", "<ButtonRelease-1>", lambda e: (setattr(self, "overlay", None), self.canvas.delete("overlay")))
        self.overlay = draw
        draw()

    def toast(self, message):
        ui = self.ui
        self.canvas.delete("toast")
        w = ui.measure(message, "label", "medium") + ui.px(48)
        h = ui.px(46)
        x = (self.size[0] - w) / 2
        y = self.size[1] - ui.px(160)
        ui.image(x, y, ui.pill_img(w, h, (43, 29, 22, 235), (255, 255, 255, 60)), tags=("toast",))
        ui.text(x + w / 2, y + h / 2, message, size="label", weight="medium", anchor="center", tags=("toast",))
        self.root.after(2600, lambda: self.canvas.delete("toast"))

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    App().run()
