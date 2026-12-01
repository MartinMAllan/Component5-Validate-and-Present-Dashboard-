import tkinter as tk
import tkinter.font as tkfont
from dataclasses import dataclass, field
from typing import Callable, Optional

import customtkinter as ctk
from PIL import ImageTk

import glass
from theme import THEME, color, mix, rgba


@dataclass
class CardSpec:
    key: str
    rect: tuple
    highlight: bool = False
    painter: Optional[Callable] = None
    content: tuple = ()
    on_click: Optional[Callable] = None
    hover: bool = True
    radius: Optional[int] = None

    def cache_key(self, scale):
        r = tuple(int(v) for v in self.rect)
        return (self.key, r, self.highlight, self.content, round(scale, 3), self.radius)


class UI:
    def __init__(self, canvas):
        self.canvas = canvas
        self.S = 1.0
        self.refs = []
        self.fonts = {}
        self.families = {}
        self.icon_cache = glass.LRU(300)
        self.pill_cache = glass.LRU(400)
        self.scroll_regions = []
        self.state = {}
        self.card_images = {}
        self.cards = []
        self.consumed = False
        available = set(tkfont.families(canvas))
        for weight, names in THEME["fonts"]["families"].items():
            self.families[weight] = next((n for n in names if n in available), names[-1])
        canvas.bind("<MouseWheel>", self._wheel)
        canvas.bind("<Button-4>", lambda e: self._wheel(e, 120))
        canvas.bind("<Button-5>", lambda e: self._wheel(e, -120))

    def reset(self, scale):
        self.S = scale
        self.canvas.delete("all")
        self.refs = []
        self.scroll_regions = []
        self.card_images = {}
        self.cards = []
        self.consumed = False

    def px(self, v):
        return int(round(v * self.S))

    def size(self, key):
        return THEME["fonts"]["sizes"][key] if isinstance(key, str) else key

    def font(self, weight="regular", size="body"):
        px = max(8, self.px(self.size(size)))
        key = (weight, px)
        if key not in self.fonts:
            self.fonts[key] = tkfont.Font(self.canvas, family=self.families[weight], size=-px)
        return self.fonts[key]

    def text(self, x, y, txt, size="body", weight="regular", fill="text", anchor="nw", width=None, tags=()):
        colour = color(fill) if fill in THEME["colors"] else fill
        return self.canvas.create_text(x, y, text=txt, font=self.font(weight, size), fill=colour, anchor=anchor,
                                       width=width, tags=("screen",) + tuple(tags))

    def measure(self, txt, size="body", weight="regular"):
        return self.font(weight, size).measure(txt)

    def fit(self, txt, max_w, size="body", weight="regular"):
        if self.measure(txt, size, weight) <= max_w:
            return txt
        while txt and self.measure(txt + "…", size, weight) > max_w:
            txt = txt[:-1]
        return txt + "…"

    def image(self, x, y, pil, anchor="nw", tags=()):
        photo = ImageTk.PhotoImage(pil)
        self.refs.append(photo)
        return self.canvas.create_image(x, y, image=photo, anchor=anchor, tags=("screen",) + tuple(tags)), photo

    def icon(self, name, px, colour="#ffffff"):
        return self.icon_cache.get_or((name, int(px), colour), lambda: glass.load_icon(name, px, colour))

    def pill_img(self, w, h, fill, border=None, radius=None):
        key = (int(w), int(h), str(fill), str(border), radius)
        return self.pill_cache.get_or(key, lambda: glass.pill(int(w), int(h), fill, border, radius))

    def bind_click(self, tag, callback, hover_item=None, normal=None, hover=None, pressed=None):
        c = self.canvas

        def enter(_):
            c.configure(cursor="hand2")
            if hover_item and hover:
                c.itemconfigure(hover_item, image=hover)

        def leave(_):
            c.configure(cursor="")
            if hover_item and normal:
                c.itemconfigure(hover_item, image=normal)

        def press(_):
            if hover_item and pressed:
                c.itemconfigure(hover_item, image=pressed)

        def release(e):
            self.consumed = True
            if hover_item and hover:
                c.itemconfigure(hover_item, image=hover)
            items = c.find_overlapping(e.x, e.y, e.x, e.y)
            if any(tag in c.gettags(i) for i in items):
                callback()

        c.tag_bind(tag, "<Enter>", enter)
        c.tag_bind(tag, "<Leave>", leave)
        c.tag_bind(tag, "<ButtonPress-1>", press)
        c.tag_bind(tag, "<ButtonRelease-1>", release)

    def add_scroll(self, rect, handler):
        self.scroll_regions.append((rect, handler))

    def _wheel(self, e, delta=None):
        d = delta if delta is not None else e.delta
        for (x0, y0, x1, y1), handler in reversed(self.scroll_regions):
            if x0 <= e.x <= x1 and y0 <= e.y <= y1:
                handler(-1 if d > 0 else 1)
                return


class GlassCard:
    @staticmethod
    def render(bg_small, spec, scale):
        radius = int((spec.radius or THEME["radius"]["card"]) * scale)
        img = glass.glass_card(bg_small, spec.rect, radius, spec.highlight)
        if spec.painter:
            spec.painter(img, scale)
        return img

    @staticmethod
    def place(ui, spec, img):
        item, photo = ui.image(int(spec.rect[0]), int(spec.rect[1]), img, tags=(f"card:{spec.key}", "card"))
        ui.card_images[spec.key] = item
        ui.cards.append({"spec": spec, "item": item, "photo": photo, "img": img, "hover": None, "pressed": None})
        return item

    @staticmethod
    def variants(ui, entry):
        if entry["hover"] is None:
            entry["hover"] = ImageTk.PhotoImage(glass.tint(entry["img"], THEME["glass"]["hover_lighten"]))
            entry["pressed"] = ImageTk.PhotoImage(glass.tint(entry["img"], -THEME["glass"]["press_darken"]))
            ui.refs.extend([entry["hover"], entry["pressed"]])
        return entry


class Gauge:
    @staticmethod
    def painter(kind, value, box, colour=None):
        def paint(img, scale):
            x0, y0, d = [int(v) for v in box]
            if kind == "dial":
                g = glass.dial(d, value, colour)
            elif kind == "ring":
                g = glass.arc_gauge(d, value, start=-90, sweep=360, width=d * 0.085, knob=False, colour=colour)
            elif kind == "half":
                g = glass.arc_gauge(d, value, start=180, sweep=180, width=d * 0.06, knob=True, colour=colour)
            else:
                g = glass.arc_gauge(d, value, start=135, sweep=270, width=d * 0.06, knob=True, colour=colour)
            img.alpha_composite(g, (x0, y0))
        return paint

    @staticmethod
    def label(ui, cx, cy, value_text, caption, dark=False, size="metric_small", diameter=None):
        if diameter:
            size = min(ui.size(size), diameter * 0.2 / ui.S)
        ui.text(cx, cy, value_text, size=size, weight="light", fill="highlight_text" if dark else "text", anchor="s")
        ui.text(cx, cy + ui.px(2), caption, size="label", fill="highlight_muted" if dark else "muted", anchor="n")


class PillTabs:
    def __init__(self, ui, x, y, items, selected, on_select, max_w=None, size="label", height=36, align="left"):
        self.height = ui.px(height)
        pad, gap = ui.px(18), ui.px(8)
        widths = [ui.measure(str(i), size, "medium") + pad * 2 for i in items]
        max_w = max_w or sum(widths) + gap * len(items)
        rows, row, row_w = [], [], 0
        for item, w in zip(items, widths):
            if row and row_w + w > max_w:
                rows.append((row, row_w - gap))
                row, row_w = [], 0
            row.append((item, w))
            row_w += w + gap
        if row:
            rows.append((row, row_w - gap))
        cy = y
        for row, total in rows:
            cx = x + (max_w - total if align == "right" else 0)
            for item, w in row:
                active = item == selected
                fill = THEME["colors"]["pill_selected"] if active else THEME["colors"]["pill_glass"]
                border = None if active else THEME["colors"]["pill_border"]
                img = ui.pill_img(w, self.height, fill, border)
                tag = f"pill:{id(self)}:{item}"
                it, normal = ui.image(cx, cy, img, tags=(tag,))
                hover = ImageTk.PhotoImage(glass.tint(img, 0.10 if not active else -0.04))
                ui.refs.append(hover)
                ui.text(cx + w / 2, cy + self.height / 2, str(item), size=size, weight="medium",
                        fill="highlight_text" if active else "text", anchor="center", tags=(tag,))
                ui.bind_click(tag, lambda i=item: on_select(i), it, normal, hover, hover)
                cx += w + gap
            cy += self.height + gap
        self.total_height = cy - y - gap


class NavBar:
    def __init__(self, ui, rect, items, active, on_select, vertical=True):
        x0, y0, x1, y1 = rect
        n = len(items)
        size = ui.px(52)
        for i, (key, icon, label) in enumerate(items):
            if vertical:
                cx = (x0 + x1) / 2
                cy = y0 + (y1 - y0) * (i + 0.5) / n
            else:
                cx = x0 + (x1 - x0) * (i + 0.5) / n
                cy = (y0 + y1) / 2
            tag = f"nav:{key}"
            if key == active:
                halo = ui.pill_cache.get_or(("navglow", size), lambda: glass.circle(size, THEME["colors"]["accent"], glow=THEME["colors"]["accent_light"]))
                ui.image(cx, cy, halo, anchor="center", tags=(tag,))
            hit = ui.pill_img(size, size, (255, 255, 255, 1))
            item, normal = ui.image(cx, cy, hit, anchor="center", tags=(tag,))
            hov = ImageTk.PhotoImage(ui.pill_img(size, size, (255, 255, 255, 34)))
            ui.refs.append(hov)
            ui.image(cx, cy, ui.icon(icon, ui.px(24)), anchor="center", tags=(tag,))
            tip_tag = f"tip:{key}"

            def show(_, cx=cx, cy=cy, label=label, tip_tag=tip_tag):
                ui.canvas.delete(tip_tag)
                if vertical:
                    ui.text(cx + size * 0.75, cy, label, size="label", weight="medium", anchor="w", tags=(tip_tag,))
                else:
                    ui.text(cx, cy - size * 0.75, label, size="label", weight="medium", anchor="s", tags=(tip_tag,))

            ui.bind_click(tag, lambda k=key: on_select(k), item, normal, hov, hov)
            ui.canvas.tag_bind(tag, "<Enter>", show, add="+")
            ui.canvas.tag_bind(tag, "<Leave>", lambda e, t=tip_tag: ui.canvas.delete(t), add="+")


class ToggleSwitch:
    def __init__(self, ui, x, y, value, on_toggle, width=52, height=30, tag=None):
        w, h = ui.px(width), ui.px(height)
        tag = tag or f"toggle:{id(self)}"
        track = THEME["colors"]["accent"] if value else (255, 255, 255, 60)
        img = ui.pill_img(w, h, track, None if value else THEME["colors"]["pill_border"])
        item, normal = ui.image(x, y, img, tags=(tag,))
        k = h - ui.px(6)
        knob = ui.pill_cache.get_or(("knob", k), lambda: glass.circle(k, "#ffffff", glow=(0, 0, 0)))
        kx = x + (w - h / 2) if value else x + h / 2
        ui.image(kx, y + h / 2, knob, anchor="center", tags=(tag,))
        hover = ImageTk.PhotoImage(glass.tint(img, 0.08))
        ui.refs.append(hover)
        ui.bind_click(tag, lambda: on_toggle(not value), item, normal, hover, hover)
        self.width, self.height = w, h


class IconButton:
    def __init__(self, ui, cx, cy, icon, on_click, size=50, tag=None, badge=0, dark=False):
        d = ui.px(size)
        tag = tag or f"iconbtn:{icon}:{int(cx)}:{int(cy)}"
        fill, border = ((43, 29, 22, 26), (43, 29, 22, 70)) if dark else (THEME["colors"]["pill_glass"], THEME["colors"]["pill_border"])
        img = ui.pill_cache.get_or(("iconbtn", d, dark), lambda: glass.circle(d, fill, border))
        item, normal = ui.image(cx, cy, img, anchor="center", tags=(tag,))
        hover = ImageTk.PhotoImage(glass.tint(img, 0.12))
        pressed = ImageTk.PhotoImage(glass.tint(img, 0.22))
        ui.refs.extend([hover, pressed])
        ui.image(cx, cy, ui.icon(icon, d * 0.44, THEME["colors"]["highlight_text"] if dark else "#ffffff"), anchor="center", tags=(tag,))
        if badge:
            b = ui.px(10)
            dot = ui.pill_cache.get_or(("badge", b), lambda: glass.circle(b, THEME["colors"]["accent"]))
            ui.image(cx + d * 0.28, cy - d * 0.28, dot, anchor="center", tags=(tag,))
        ui.bind_click(tag, on_click, item, normal, hover, pressed)


class Stepper:
    def __init__(self, ui, x, cy, value, lo, hi, on_change, label=None, dark=False):
        d = ui.px(46)
        IconButton(ui, x + d / 2, cy, "minus", lambda: on_change(max(lo, value - 1)), size=46, tag=f"step-:{id(self)}", dark=dark)
        pill_w = ui.px(78)
        fill, border = ((43, 29, 22, 22), (43, 29, 22, 60)) if dark else ((255, 255, 255, 30), THEME["colors"]["pill_border"])
        img = ui.pill_img(pill_w, ui.px(40), fill, border)
        ui.image(x + d + ui.px(10), cy, img, anchor="w")
        ui.text(x + d + ui.px(10) + pill_w / 2, cy, str(value), size="h2", weight="medium", fill="highlight_text" if dark else "text", anchor="center")
        IconButton(ui, x + d * 1.5 + pill_w + ui.px(20), cy, "plus", lambda: on_change(min(hi, value + 1)), size=46, tag=f"step+:{id(self)}", dark=dark)
        if label:
            ui.text(x + d * 2 + pill_w + ui.px(32), cy, label, size="label", fill="highlight_muted" if dark else "muted", anchor="w")


class Chip:
    COLOURS = {"PASS": "pass", "FAIL": "fail", "High": "high", "Medium": "medium", "Low": "low",
               "emerging": "accent", "declining": "negative", "stable": "low", "agrees": "pass",
               "disagrees": "fail", "weak or no agreement": "medium", "too few pairs": "negative"}

    @staticmethod
    def draw(ui, x, cy, txt, tone=None, anchor="w", tags=()):
        tone = tone or Chip.COLOURS.get(str(txt), "negative")
        w = ui.measure(str(txt), "small", "medium") + ui.px(22)
        h = ui.px(26)
        img = ui.pill_img(w, h, color(tone))
        x0 = x if anchor == "w" else x - w
        ui.image(x0, cy - h / 2, img, tags=tags)
        ui.text(x0 + w / 2, cy, str(txt), size="small", weight="medium", fill="accent_text", anchor="center", tags=tags)
        return w


class Table:
    def __init__(self, ui, rect, columns, rows, key, row_h=40, dark=False, empty="No rows to show."):
        self.ui, self.rect, self.columns, self.rows, self.key = ui, rect, columns, rows, key
        self.row_h = ui.px(row_h)
        self.dark = dark
        self.empty = empty
        self.tag = f"table:{key}"
        ui.state.setdefault(self.tag, 0)
        ui.add_scroll(rect, self.scroll)
        self.draw()

    def visible(self):
        x0, y0, x1, y1 = self.rect
        return max(1, int((y1 - y0 - self.row_h) // self.row_h))

    def scroll(self, step):
        top = self.ui.state[self.tag]
        self.ui.state[self.tag] = max(0, min(max(0, len(self.rows) - self.visible()), top + step * 3))
        self.ui.canvas.delete(self.tag)
        self.draw()

    def draw(self):
        ui, (x0, y0, x1, y1) = self.ui, self.rect
        total_w = sum(c[2] for c in self.columns)
        width = x1 - x0
        text = "highlight_text" if self.dark else "text"
        muted = "highlight_muted" if self.dark else "muted"
        line = mix(color("highlight"), "#000000", 0.12) if self.dark else "#8a6f60"
        xs, cx = [], x0
        for _, _, w, *_ in self.columns:
            xs.append(cx)
            cx += width * w / total_w
        for (_, title, w, *rest), x in zip(self.columns, xs):
            align = rest[1] if len(rest) > 1 else "w"
            colw = width * w / total_w - ui.px(10)
            tx = x + colw if align == "e" else x
            ui.text(tx, y0 + self.row_h / 2, ui.fit(title, colw, "small", "medium"), size="small", weight="medium",
                    fill=muted, anchor=align, tags=(self.tag,))
        ui.canvas.create_line(x0, y0 + self.row_h, x1, y0 + self.row_h, fill=line, tags=("screen", self.tag))
        if not self.rows:
            ui.text(x0, y0 + self.row_h * 1.5, self.empty, size="label", fill=muted, anchor="w", tags=(self.tag,))
            return
        top = self.ui.state[self.tag]
        shown = self.rows[top:top + self.visible()]
        for r, row in enumerate(shown):
            cy = y0 + self.row_h * (r + 1.5)
            for (key, _, w, *rest), x in zip(self.columns, xs):
                fmt = rest[0] if rest else None
                align = rest[1] if len(rest) > 1 else "w"
                colw = width * w / total_w - ui.px(10)
                value = row.get(key, "")
                if fmt == "chip":
                    if str(value) not in ("", "nan", "None"):
                        Chip.draw(ui, x + (colw if align == "e" else 0), cy, value, anchor=align, tags=(self.tag,))
                    continue
                if callable(fmt):
                    value = fmt(value)
                txt = ui.fit(str(value), colw, "label")
                ui.text(x + colw if align == "e" else x, cy, txt, size="label", fill=text, anchor=align, tags=(self.tag,))
        if len(self.rows) > self.visible():
            end = min(len(self.rows), top + self.visible())
            ui.text(x1, y1 + ui.px(4), f"{top + 1}–{end} of {len(self.rows)} · scroll for more", size="small",
                    fill=muted, anchor="ne", tags=(self.tag,))


class ListPopover:
    def __init__(self, root, ui, x, y, options, on_select, title="Choose"):
        self.top = ctk.CTkToplevel(root)
        self.top.overrideredirect(True)
        self.top.configure(fg_color=color("menu_bg"))
        w, h = ui.px(380), ui.px(460)
        self.top.geometry(f"{w}x{h}+{int(root.winfo_rootx() + x)}+{int(root.winfo_rooty() + y)}")
        font = (ui.families["regular"], -ui.px(14))
        self.entry = ctk.CTkEntry(self.top, placeholder_text=f"Search {title.lower()}", font=font, height=ui.px(40),
                                  fg_color="#4a372d", border_color=color("accent"), text_color="#ffffff", corner_radius=ui.px(20))
        self.entry.pack(fill="x", padx=ui.px(12), pady=(ui.px(12), ui.px(6)))
        self.frame = ctk.CTkScrollableFrame(self.top, fg_color="transparent")
        self.frame.pack(fill="both", expand=True, padx=ui.px(6), pady=(0, ui.px(10)))
        self.options, self.on_select, self.font, self.ui = list(options), on_select, font, ui
        self.entry.bind("<KeyRelease>", lambda e: self.fill())
        self.entry.bind("<Escape>", lambda e: self.close())
        self.top.bind("<FocusOut>", lambda e: self.top.after(150, self.check_focus))
        self.fill()
        self.top.after(50, self.entry.focus_set)

    def check_focus(self):
        try:
            if self.top.focus_get() is None:
                self.close()
        except (KeyError, tk.TclError):
            self.close()

    def fill(self):
        for child in self.frame.winfo_children():
            child.destroy()
        q = self.entry.get().lower()
        for opt in [o for o in self.options if q in str(o).lower()][:250]:
            ctk.CTkButton(self.frame, text=str(opt), anchor="w", font=self.font, height=self.ui.px(34),
                          fg_color="transparent", hover_color=color("accent"), text_color="#ffffff",
                          corner_radius=self.ui.px(17), command=lambda o=opt: self.pick(o)).pack(fill="x", pady=1)

    def pick(self, opt):
        self.close()
        self.on_select(opt)

    def close(self):
        try:
            self.top.destroy()
        except tk.TclError:
            pass


class PillField:
    def __init__(self, ui, root, x, y, w, label, value, options, on_select, title="Skill"):
        h = ui.px(44)
        tag = f"field:{id(self)}"
        img = ui.pill_img(w, h, (255, 255, 255, 30), THEME["colors"]["pill_border"])
        item, normal = ui.image(x, y, img, tags=(tag,))
        hover = ImageTk.PhotoImage(glass.tint(img, 0.08))
        ui.refs.append(hover)
        if label:
            ui.text(x + ui.px(20), y + h / 2, label, size="small", fill="muted", anchor="w", tags=(tag,))
        lx = x + ui.px(20) + (ui.measure(label, "small") + ui.px(10) if label else 0)
        ui.text(lx, y + h / 2, ui.fit(str(value), w - (lx - x) - ui.px(44), "body", "medium"), size="body",
                weight="medium", anchor="w", tags=(tag,))
        ui.image(x + w - ui.px(24), y + h / 2, ui.icon("search", ui.px(16)), anchor="center", tags=(tag,))
        ui.bind_click(tag, lambda: ListPopover(root, ui, x, y + h + ui.px(6), options, on_select, title), item, normal, hover, hover)
        self.height = h
