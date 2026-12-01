from datetime import datetime
from pathlib import Path

import pandas as pd

from theme import THEME

NATIONAL = "All Scotland"
SHORT = {
    "All Scotland": "Scotland",
    "Aberdeen City and Shire": "Aberdeen",
    "Ayrshire": "Ayrshire",
    "Edinburgh and South East Scotland": "Edinburgh & SE",
    "Forth Valley": "Forth Valley",
    "Glasgow City Region": "Glasgow",
    "Highlands and Islands": "Highlands",
    "South of Scotland": "South",
    "Tayside": "Tayside",
    "Unassigned": "Unassigned",
}


def grid(area, cols, rows, gap, col_weights=None, row_weights=None):
    x0, y0, x1, y1 = area
    cw = col_weights or [1] * cols
    rw = row_weights or [1] * rows
    free_w = x1 - x0 - gap * (cols - 1)
    free_h = y1 - y0 - gap * (rows - 1)
    xs, x = [], x0
    for w in cw:
        xs.append((x, x + free_w * w / sum(cw)))
        x += free_w * w / sum(cw) + gap
    ys, y = [], y0
    for h in rw:
        ys.append((y, y + free_h * h / sum(rw)))
        y += free_h * h / sum(rw) + gap

    def cell(c, r, cs=1, rs=1):
        return (xs[c][0], ys[r][0], xs[c + cs - 1][1], ys[r + rs - 1][1])
    return cell


def inset(rect, d):
    return (rect[0] + d, rect[1] + d, rect[2] - d, rect[3] - d)


def region_order(regions):
    return sorted(set(regions), key=lambda r: (r != NATIONAL, r))


def initials(name):
    parts = [p for p in str(name).split() if p[:1].isalpha()]
    return (parts[0][0] + parts[-1][0]).upper() if len(parts) > 1 else str(name)[:2].upper()


def rel_time(ts):
    secs = (datetime.now() - ts).total_seconds()
    if secs < 90:
        return "just now"
    if secs < 3600:
        return f"{int(secs // 60)} min ago"
    if secs < 86400:
        return f"{int(secs // 3600)} h ago"
    days = int(secs // 86400)
    return f"{days} day{'s' if days != 1 else ''} ago"


def mtime(path):
    path = Path(path)
    return datetime.fromtimestamp(path.stat().st_mtime) if path.exists() else None


def pp(v):
    return f"{v * 100:+.1f} pp"


def pct(v, digits=1):
    return "–" if pd.isna(v) else f"{v * 100:.{digits}f}%"


def num(v, digits=0):
    try:
        return f"{float(v):,.{digits}f}"
    except (TypeError, ValueError):
        return str(v)


class Screen:
    key = ""
    icon = ""
    title = ""
    subtitle = ""
    subtabs = []

    def __init__(self, app):
        self.app = app
        self.rects = {}

    @property
    def d(self):
        return self.app.data

    @property
    def ui(self):
        return self.app.ui

    @property
    def gap(self):
        return self.ui.px(THEME["space"]["gap"])

    @property
    def pad(self):
        return self.ui.px(THEME["space"]["pad"])

    def get(self, name, default=None):
        return self.app.state.get(f"{self.key}.{name}", default)

    def set(self, name, value):
        self.app.state[f"{self.key}.{name}"] = value
        self.app.render()

    @property
    def sub(self):
        return self.get("sub", self.subtabs[0] if self.subtabs else None)

    def header_subtitle(self):
        return self.subtitle

    def header_actions(self):
        return []

    def cards(self, area):
        return []

    def draw(self, area):
        pass

    def card_title(self, rect, title, caption=None, dark=False, icon=None):
        ui = self.ui
        x, y = rect[0] + self.pad, rect[1] + self.pad * 0.85
        if icon:
            ui.image(x, y + ui.px(2), ui.icon(icon, ui.px(18), THEME["colors"]["highlight_text"] if dark else "#ffffff"))
            x += ui.px(28)
        ui.text(x, y, title, size="h3", weight="medium", fill="highlight_text" if dark else "text")
        if caption:
            ui.text(rect[0] + self.pad, y + ui.px(28), caption, size="small", fill="highlight_muted" if dark else "muted",
                    width=rect[2] - rect[0] - self.pad * 2)
        return y + ui.px(30 if not caption else 52)
