from pathlib import Path

ASSETS = Path(__file__).resolve().parent / "assets"

THEME = {
    "colors": {
        "bg_dark": "#1e1612",
        "bg_warm": "#5a3a28",
        "glows": ["#ff9a5a", "#f07a4a", "#ffb878"],
        "text": "#ffffff",
        "muted": "#e6d9d0",
        "faint": "#cbb8ab",
        "highlight": "#f5e6dc",
        "highlight_text": "#2b1d16",
        "highlight_muted": "#6b5244",
        "accent": "#f07a4a",
        "accent_light": "#f79a72",
        "accent_text": "#2b1d16",
        "positive": "#f07a4a",
        "negative": "#e8c9a6",
        "high": "#f07a4a",
        "medium": "#f2b263",
        "low": "#a9c99f",
        "pass": "#a9c99f",
        "fail": "#f07a4a",
        "track": (255, 255, 255, 46),
        "pill_glass": (255, 255, 255, 38),
        "pill_border": (255, 255, 255, 70),
        "pill_selected": (255, 255, 255, 255),
        "menu_bg": "#3a2a22",
        "menu_active": "#f07a4a",
        "chart_lines": ["#f07a4a", "#f5e6dc", "#f2b263", "#a9c99f"],
    },
    "glass": {
        "dark_mix": 0.30,
        "white_mix": 0.12,
        "extra_blur": 6,
        "border_alpha": 78,
        "max_luma": 88,
        "hover_lighten": 0.05,
        "press_darken": 0.06,
        "highlight_top": "#f8ece4",
        "highlight_bottom": "#f1ddd0",
    },
    "background": {
        "photo": ASSETS / "workspace.jpg",
        "blur": 48,
        "downsample": 4,
        "glow_spots": [(0.16, 0.62, 0.30), (0.80, 0.34, 0.26), (0.52, 0.95, 0.32)],
    },
    "radius": {"card": 28, "tile": 22, "chip": 13, "button": 25},
    "space": {"gap": 20, "pad": 26, "nav": 88, "header": 112, "margin": 26},
    "fonts": {
        "files": ["Poppins-Light.ttf", "Poppins-Regular.ttf", "Poppins-Medium.ttf"],
        "families": {
            "light": ["Poppins Light", "Outfit Light", "Segoe UI Light", "Segoe UI", "Helvetica"],
            "regular": ["Poppins", "Outfit", "Segoe UI", "Helvetica"],
            "medium": ["Poppins Medium", "Outfit Medium", "Segoe UI Semibold", "Segoe UI", "Helvetica"],
        },
        "pil": {"light": "Poppins-Light.ttf", "regular": "Poppins-Regular.ttf", "medium": "Poppins-Medium.ttf"},
        "sizes": {"metric": 72, "metric_small": 46, "h1": 40, "h2": 21, "h3": 17, "body": 15, "label": 13, "small": 12},
    },
    "base_size": (1920, 1080),
    "min_size": (1280, 720),
    "resize_debounce_ms": 150,
    "supersample": 2,
}


def color(name):
    return THEME["colors"][name]


def rgb(value):
    if isinstance(value, tuple):
        return value[:3]
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def rgba(value, alpha=255):
    if isinstance(value, tuple):
        return value if len(value) == 4 else value + (alpha,)
    return rgb(value) + (alpha,)


def mix(a, b, t):
    a, b = rgb(a), rgb(b)
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def luminance(value):
    def channel(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = rgb(value)
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)
