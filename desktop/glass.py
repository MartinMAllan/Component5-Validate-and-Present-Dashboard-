import math
from collections import OrderedDict
from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from theme import ASSETS, THEME, rgb, rgba

SS = THEME["supersample"]


class LRU(OrderedDict):
    def __init__(self, size=160):
        super().__init__()
        self.size = size

    def get_or(self, key, build):
        if key in self:
            self.move_to_end(key)
            return self[key]
        value = build()
        self[key] = value
        if len(self) > self.size:
            self.popitem(last=False)
        return value


@lru_cache(maxsize=64)
def pil_font(weight, px):
    try:
        return ImageFont.truetype(str(ASSETS / "fonts" / THEME["fonts"]["pil"][weight]), max(6, int(px)))
    except OSError:
        return ImageFont.load_default()


def gradient(size, top, bottom, diagonal=True):
    w, h = size
    small = Image.new("RGB", (2, 2))
    a, b = rgb(top), rgb(bottom)
    m = tuple((x + y) // 2 for x, y in zip(a, b))
    small.putdata([a, m, m, b] if diagonal else [a, a, b, b])
    return small.resize((w, h), Image.BILINEAR)


def make_background(size):
    w, h = max(1, size[0]), max(1, size[1])
    cfg = THEME["background"]
    ds = cfg["downsample"]
    sw, sh = max(8, w // ds), max(8, h // ds)
    photo = cfg["photo"]
    if photo and photo.exists():
        img = Image.open(photo).convert("RGB")
        scale = max(sw / img.width, sh / img.height)
        img = img.resize((math.ceil(img.width * scale), math.ceil(img.height * scale)), Image.LANCZOS)
        left, top = (img.width - sw) // 2, (img.height - sh) // 2
        img = img.crop((left, top, left + sw, top + sh))
        img = Image.blend(img, gradient((sw, sh), THEME["colors"]["bg_dark"], THEME["colors"]["bg_warm"]), 0.35)
    else:
        img = gradient((sw, sh), THEME["colors"]["bg_dark"], THEME["colors"]["bg_warm"])
        glow = Image.new("RGB", (sw, sh), (0, 0, 0))
        d = ImageDraw.Draw(glow)
        for (cx, cy, r), col in zip(cfg["glow_spots"], THEME["colors"]["glows"]):
            rad = r * max(sw, sh)
            c = tuple(int(v * 0.55) for v in rgb(col))
            d.ellipse((cx * sw - rad, cy * sh - rad * 0.7, cx * sw + rad, cy * sh + rad * 0.7), fill=c)
        glow = glow.filter(ImageFilter.GaussianBlur(max(sw, sh) / 9))
        img = ImageChops.add(img, glow)
    img = img.filter(ImageFilter.GaussianBlur(cfg["blur"] / ds))
    return img


@lru_cache(maxsize=96)
def rounded_mask(w, h, radius):
    big = Image.new("L", (w * SS, h * SS), 0)
    ImageDraw.Draw(big).rounded_rectangle((0, 0, w * SS - 1, h * SS - 1), radius * SS, fill=255)
    return big.resize((w, h), Image.LANCZOS)


@lru_cache(maxsize=96)
def border_layer(w, h, radius, alpha):
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle((0, 0, w * SS - 1, h * SS - 1), radius * SS, outline=(255, 255, 255, alpha), width=SS)
    return big.resize((w, h), Image.LANCZOS)


def glass_card(bg_small, rect, radius, highlight=False, lighten=0.0):
    x0, y0, x1, y1 = [int(v) for v in rect]
    w, h = max(2, x1 - x0), max(2, y1 - y0)
    g = THEME["glass"]
    if highlight:
        img = gradient((w, h), g["highlight_top"], g["highlight_bottom"], diagonal=False).convert("RGBA")
    else:
        ds = THEME["background"]["downsample"]
        crop = bg_small.crop((x0 // ds, y0 // ds, max(x0 // ds + 1, x1 // ds), max(y0 // ds + 1, y1 // ds)))
        crop = crop.filter(ImageFilter.GaussianBlur(g["extra_blur"] / ds + 1))
        img = crop.resize((w, h), Image.BICUBIC)
        img = Image.blend(img, Image.new("RGB", (w, h), (0, 0, 0)), g["dark_mix"])
        img = Image.blend(img, Image.new("RGB", (w, h), (255, 255, 255)), g["white_mix"])
        img = text_safe(img, g["max_luma"]).convert("RGBA")
    if lighten:
        img = Image.blend(img, Image.new("RGBA", (w, h), (255, 255, 255, 255)), lighten)
    if lighten < 0:
        img = Image.blend(img, Image.new("RGBA", (w, h), (0, 0, 0, 255)), -lighten)
    img.putalpha(rounded_mask(w, h, radius))
    if not highlight:
        img.alpha_composite(border_layer(w, h, radius, g["border_alpha"]))
    return img


def text_safe(img, max_luma):
    hist = img.convert("L").histogram()
    total, seen, p95 = sum(hist), 0, 0
    for value, count in enumerate(hist):
        seen += count
        if seen >= total * 0.97:
            p95 = value
            break
    if p95 <= max_luma:
        return img
    return Image.blend(img, Image.new("RGB", img.size, (24, 16, 12)), 1 - max_luma / p95)


def tint(img, amount):
    target = (255, 255, 255, 255) if amount > 0 else (0, 0, 0, 255)
    alpha = img.getchannel("A")
    out = Image.blend(img, Image.new("RGBA", img.size, target), abs(amount))
    out.putalpha(alpha)
    return out


def average_color(img):
    small = img.convert("RGB").resize((1, 1), Image.BOX)
    return "#%02x%02x%02x" % small.getpixel((0, 0))


class Canvas2x:
    def __init__(self, w, h):
        self.w, self.h = max(1, int(w)), max(1, int(h))
        self.img = Image.new("RGBA", (self.w * SS, self.h * SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def s(self, *v):
        return [x * SS for x in v]

    def done(self):
        return self.img.resize((self.w, self.h), Image.LANCZOS)


def pill(w, h, fill, border=None, radius=None):
    c = Canvas2x(w, h)
    r = (h / 2 if radius is None else radius) * SS
    c.d.rounded_rectangle((0, 0, c.w * SS - 1, c.h * SS - 1), r, fill=rgba(fill), outline=rgba(border) if border else None,
                          width=SS if border else 0)
    return c.done()


def circle(d, fill, border=None, glow=None):
    pad = int(d * 0.35) if glow else 0
    size = d + pad * 2
    c = Canvas2x(size, size)
    if glow:
        halo = Image.new("RGBA", c.img.size, (0, 0, 0, 0))
        ImageDraw.Draw(halo).ellipse(c.s(pad * 0.4, pad * 0.4, size - pad * 0.4, size - pad * 0.4), fill=rgba(glow, 150))
        halo = halo.filter(ImageFilter.GaussianBlur(pad * SS * 0.45))
        c.img.alpha_composite(halo)
    c.d.ellipse(c.s(pad, pad, pad + d - 0.5, pad + d - 0.5), fill=rgba(fill), outline=rgba(border) if border else None,
                width=SS if border else 0)
    return c.done()


def avatar(d, initials, fill):
    c = Canvas2x(d, d)
    c.d.ellipse((0, 0, d * SS - 1, d * SS - 1), fill=rgba(fill), outline=(255, 255, 255, 160), width=SS)
    f = pil_font("medium", d * 0.38 * SS)
    c.d.text((d * SS / 2, d * SS / 2), initials, font=f, fill=rgba(THEME["colors"]["highlight_text"]), anchor="mm")
    return c.done()


def arc_gauge(d, value, start=135, sweep=270, width=None, knob=True, track=None, colour=None, ticks=False):
    value = max(0.0, min(1.0, float(value)))
    width = width or max(4, d * 0.075)
    track = track or THEME["colors"]["track"]
    colour = colour or THEME["colors"]["accent"]
    c = Canvas2x(d, d)
    m = width / 2 + max(d * 0.06, width * 1.9 if knob else 0)
    box = c.s(m, m, d - m, d - m)
    c.d.arc(box, start, start + sweep, fill=rgba(track), width=int(width * SS))
    if value > 0:
        c.d.arc(box, start, start + sweep * value, fill=rgba(colour), width=int(width * SS))
        for ang in (start, start + sweep * value):
            a = math.radians(ang)
            r = (d - 2 * m) / 2
            cx, cy = d / 2 + r * math.cos(a), d / 2 + r * math.sin(a)
            c.d.ellipse(c.s(cx - width / 2, cy - width / 2, cx + width / 2, cy + width / 2), fill=rgba(colour))
    if ticks:
        for i in range(0, 41):
            a = math.radians(start + sweep * i / 40)
            r1, r2 = d / 2 - m * 0.35, d / 2 - m * 0.15
            c.d.line(c.s(d / 2 + r1 * math.cos(a), d / 2 + r1 * math.sin(a), d / 2 + r2 * math.cos(a), d / 2 + r2 * math.sin(a)),
                     fill=(255, 255, 255, 90), width=max(1, SS))
    if knob:
        a = math.radians(start + sweep * value)
        r = (d - 2 * m) / 2
        cx, cy = d / 2 + r * math.cos(a), d / 2 + r * math.sin(a)
        kr = width * 0.95
        halo = Image.new("RGBA", c.img.size, (0, 0, 0, 0))
        ImageDraw.Draw(halo).ellipse(c.s(cx - kr * 1.8, cy - kr * 1.8, cx + kr * 1.8, cy + kr * 1.8), fill=(0, 0, 0, 90))
        c.img.alpha_composite(halo.filter(ImageFilter.GaussianBlur(kr * SS * 0.6)))
        c.d.ellipse(c.s(cx - kr, cy - kr, cx + kr, cy + kr), fill=(255, 255, 255, 255))
        c.d.ellipse(c.s(cx - kr * 0.45, cy - kr * 0.45, cx + kr * 0.45, cy + kr * 0.45), fill=rgba(colour))
    return c.done()


def dial(d, value, colour=None):
    colour = colour or THEME["colors"]["accent"]
    img = arc_gauge(d, value, start=135, sweep=270, width=d * 0.045, knob=True, colour=colour, ticks=True)
    c = Canvas2x(d, d)
    inner = d * 0.52
    o = (d - inner) / 2
    shadow = Image.new("RGBA", c.img.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse(c.s(o, o + d * 0.03, o + inner, o + inner + d * 0.03), fill=(0, 0, 0, 110))
    c.img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(d * 0.04 * SS)))
    face = gradient((int(inner * SS), int(inner * SS)), "#fbf3ee", "#ead6c9", diagonal=False).convert("RGBA")
    mask = Image.new("L", face.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, face.width - 1, face.height - 1), fill=255)
    face.putalpha(mask)
    c.img.alpha_composite(face, (int(o * SS), int(o * SS)))
    out = c.done()
    img.alpha_composite(out)
    return img


def bars(w, h, rows, positive=True, label_px=13, value_fmt="{:+.1%}"):
    c = Canvas2x(w, h)
    if not rows:
        return c.done(), []
    n = len(rows)
    row_h = h / n
    bar_h = min(row_h * 0.42, 16)
    peak = max(abs(v) for _, v in rows) or 1
    colour = THEME["colors"]["positive"] if positive else THEME["colors"]["negative"]
    for i, (_, v) in enumerate(rows):
        y = i * row_h + row_h * 0.62
        c.d.rounded_rectangle(c.s(0, y, w, y + bar_h), bar_h * SS / 2, fill=rgba(THEME["colors"]["track"]))
        length = max(bar_h, w * abs(v) / peak)
        c.d.rounded_rectangle(c.s(0, y, length, y + bar_h), bar_h * SS / 2, fill=rgba(colour))
    labels = [(i * row_h + row_h * 0.62 - 2, name, value_fmt.format(v)) for i, (name, v) in enumerate(rows)]
    return c.done(), labels


def heat_cell(w, h, value, peak, radius=10):
    t = 0 if not peak else max(-1.0, min(1.0, value / peak))
    if t >= 0:
        fill = rgba(THEME["colors"]["positive"], int(40 + 200 * t))
    else:
        fill = rgba(THEME["colors"]["negative"], int(40 + 200 * -t))
    return pill(w, h, fill, radius=radius)


def load_icon(name, px, colour="#ffffff"):
    path = ASSETS / "icons" / f"{name}.png"
    px = max(8, int(px))
    if path.exists():
        src = Image.open(path).convert("RGBA")
        alpha = src.getchannel("A").resize((px, px), Image.LANCZOS)
    else:
        big = Image.new("L", (px * SS, px * SS), 0)
        ImageDraw.Draw(big).ellipse((px * SS * 0.3, px * SS * 0.3, px * SS * 0.7, px * SS * 0.7), fill=255)
        alpha = big.resize((px, px), Image.LANCZOS)
    out = Image.new("RGBA", (px, px), rgba(colour))
    out.putalpha(alpha)
    return out


def line_chart(w, h, x_labels, series, band=None, y_fmt="{:.0%}", px=12):
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    dpi = 100
    fig = Figure(figsize=(w * SS / dpi, h * SS / dpi), dpi=dpi)
    fig.patch.set_alpha(0)
    ax = fig.add_axes([0.07, 0.16, 0.9, 0.78])
    ax.set_facecolor((0, 0, 0, 0))
    text = THEME["colors"]["muted"]
    xs = list(range(len(x_labels)))
    colours = THEME["colors"]["chart_lines"]
    if band is not None:
        lo, hi, start = band
        ax.fill_between(xs[start:], lo, hi, color=THEME["colors"]["accent"], alpha=0.22, linewidth=0)
    for i, (name, values, start, dashed) in enumerate(series):
        ax.plot(xs[start:start + len(values)], values, color=colours[i % len(colours)], linewidth=1.6 * SS,
                linestyle=(0, (4, 3)) if dashed else "-", label=name, solid_capstyle="round")
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color((1, 1, 1, 0.25))
    ax.tick_params(colors=text, labelsize=px * SS * 0.72, length=0)
    ax.grid(axis="y", color=(1, 1, 1, 0.12), linewidth=SS * 0.6)
    step = max(1, len(xs) // 8)
    ax.set_xticks(xs[::step])
    ax.set_xticklabels([x_labels[i] for i in xs[::step]])
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: y_fmt.format(v)))
    if len(series) > 1:
        leg = ax.legend(frameon=False, fontsize=px * SS * 0.72, loc="upper left", ncol=len(series))
        for t in leg.get_texts():
            t.set_color(text)
    try:
        prop = matplotlib.font_manager.FontProperties(fname=str(ASSETS / "fonts" / THEME["fonts"]["pil"]["regular"]))
        for lab in ax.get_xticklabels() + ax.get_yticklabels():
            lab.set_fontproperties(prop)
            lab.set_fontsize(px * SS * 0.72)
    except Exception:
        pass
    canvas = FigureCanvasAgg(fig)
    canvas.draw()
    img = Image.frombuffer("RGBA", canvas.get_width_height(), canvas.buffer_rgba(), "raw", "RGBA", 0, 1)
    return img.resize((int(w), int(h)), Image.LANCZOS)
