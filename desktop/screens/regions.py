import math

import glass
from data import REGION_CENTRES, region_map_frame
from screens.base import NATIONAL, SHORT, Screen, grid, num, pct, pp, region_order
from theme import THEME
from widgets import CardSpec, Chip, Gauge, PillTabs, Stepper, Table


LABELS = {
    "Glasgow City Region": (-1, 0, "e"),
    "Ayrshire": (-1, 0.3, "e"),
    "Forth Valley": (0, -1, "s"),
    "Edinburgh and South East Scotland": (1, 0.2, "w"),
    "South of Scotland": (1, 0.3, "w"),
    "Tayside": (1, 0, "w"),
    "Aberdeen City and Shire": (1, 0, "w"),
    "Highlands and Islands": (1, 0, "w"),
}


class RegionsScreen(Screen):
    key = "regions"
    icon = "map-pinned"
    title = "Regional gaps"
    subtabs = ["Gaps", "Skill groups"]

    def header_subtitle(self):
        return ("Skill share in job adverts minus skill share in taught curricula, by region. "
                "A relative indicator, not a count of vacancies.")

    @property
    def region(self):
        regions = region_order(self.d["gaps"]["rsa_region"])
        value = self.get("region", regions[0])
        return value if value in regions else regions[0]

    @property
    def n(self):
        return self.get("n", 10)

    def subset(self):
        g = self.d["gaps"]
        return g[g["rsa_region"] == self.region]

    def visible_rows(self, sub):
        if self.app.settings.get("hide_small_cells"):
            return sub[~sub["small_cell"]]
        return sub

    def cards(self, area):
        if self.sub == "Skill groups":
            return self.group_cards(area)
        ui = self.ui
        x0, y0, x1, y1 = area
        regions = region_order(self.d["gaps"]["rsa_region"])
        self.pill_y = y0
        probe = PillTabsProbe(ui, regions, x1 - x0)
        top = y0 + probe.height + self.gap
        g = grid((x0, top, x1, y1), 3, 2, self.gap, col_weights=[0.9, 1.35, 1.15])
        self.rects = r = {"gauge": g(0, 0), "controls": g(0, 1), "top": g(1, 0), "low": g(1, 1), "map": g(2, 0), "table": g(2, 1)}
        sub = self.subset()
        share = float((sub["gap"] > 0).mean()) if len(sub) else 0.0
        gw, gh = r["gauge"][2] - r["gauge"][0], r["gauge"][3] - r["gauge"][1]
        gd = int(min(gw * 0.78, gh - self.pad * 3.2))
        top_rows = self.bar_rows(sub, True)
        low_rows = self.bar_rows(sub, False)
        frame = region_map_frame(self.d["gaps"])
        return [
            CardSpec("rg.gauge", r["gauge"], painter=Gauge.painter("arc", share, (int((gw - gd) / 2), int(self.pad * 2.4), gd)),
                     content=(self.region, round(share, 4))),
            CardSpec("rg.controls", r["controls"], highlight=True, hover=False),
            CardSpec("rg.top", r["top"], painter=self.bar_painter(top_rows, True), content=(self.region, self.n, tuple(top_rows)), hover=False),
            CardSpec("rg.low", r["low"], painter=self.bar_painter(low_rows, False), content=(self.region, self.n, tuple(low_rows)), hover=False),
            CardSpec("rg.map", r["map"], painter=self.map_painter(frame), content=(self.region, tuple(frame["postings"])), hover=False),
            CardSpec("rg.table", r["table"], hover=False),
        ]

    def bar_rows(self, sub, positive):
        sub = self.visible_rows(sub)
        part = sub.nlargest(self.n, "gap") if positive else sub.nsmallest(self.n, "gap")
        return [(str(s), float(v)) for s, v in zip(part["skill"], part["gap"])]

    def bar_area(self, rect):
        x0, y0, x1, y1 = rect
        return (self.pad, self.pad + self.ui.px(46), x1 - x0 - self.pad, y1 - y0 - self.pad)

    def bar_painter(self, rows, positive):
        def paint(img, scale):
            bx0, by0, bx1, by1 = [int(v) for v in self.bar_area((0, 0, img.width, img.height))]
            bimg, _ = glass.bars(bx1 - bx0, by1 - by0, rows, positive)
            img.alpha_composite(bimg, (bx0, by0))
        return paint

    def map_points(self, w, h):
        lats = [v[0] for v in REGION_CENTRES.values()]
        lons = [v[1] for v in REGION_CENTRES.values()]
        la0, la1, lo0, lo1 = min(lats) - 0.5, max(lats) + 0.5, min(lons) - 0.9, max(lons) + 0.9
        mx0, my0 = self.pad, self.pad + self.ui.px(46)
        mw, mh = w - self.pad * 2, h - self.pad * 2 - self.ui.px(56)
        pts = {}
        for region, (lat, lon) in REGION_CENTRES.items():
            pts[region] = (mx0 + (lon - lo0) / (lo1 - lo0) * mw * 0.92, my0 + (la1 - lat) / (la1 - la0) * mh)
        return pts

    def map_painter(self, frame):
        def paint(img, scale):
            pts = self.map_points(img.width, img.height)
            peak = max(1, frame["postings"].max())
            layer = glass.Canvas2x(img.width, img.height)
            for _, row in frame.iterrows():
                x, y = pts[row["rsa_region"]]
                rad = self.ui.px(7) + self.ui.px(22) * math.sqrt(row["postings"] / peak)
                active = row["rsa_region"] == self.region
                fill = (240, 122, 74, 210) if active else (255, 255, 255, 70)
                halo = (240, 122, 74, 60) if active else (255, 255, 255, 22)
                layer.d.ellipse(layer.s(x - rad * 1.5, y - rad * 1.5, x + rad * 1.5, y + rad * 1.5), fill=halo)
                layer.d.ellipse(layer.s(x - rad, y - rad, x + rad, y + rad), fill=fill)
            img.alpha_composite(layer.done())
        return paint

    def draw(self, area):
        if self.sub == "Skill groups":
            return self.draw_groups(area)
        ui, r, pad = self.ui, self.rects, self.pad
        x0, y0, x1, y1 = area
        regions = region_order(self.d["gaps"]["rsa_region"])
        PillTabs(ui, x0, y0, [SHORT.get(x, x) for x in regions], SHORT.get(self.region, self.region),
                 lambda s: self.set("region", next(k for k in regions if SHORT.get(k, k) == s)), max_w=x1 - x0)
        sub = self.subset()

        gx0, gy0, gx1, gy1 = r["gauge"]
        self.card_title(r["gauge"], self.region, icon="map-pinned")
        gw, gh = gx1 - gx0, gy1 - gy0
        gd = min(gw * 0.78, gh - pad * 3.2)
        share = float((sub["gap"] > 0).mean()) if len(sub) else 0.0
        Gauge.label(ui, (gx0 + gx1) / 2, gy0 + pad * 2.4 + gd / 2, pct(share, 0), "of skills taught less than demanded",
                    size="metric", diameter=gd * 1.25)
        postings = int(sub["region_postings"].max()) if len(sub) else 0
        ui.text((gx0 + gx1) / 2, gy1 - pad, f"{num(postings)} adverts in this region", size="small", fill="muted", anchor="s")

        cx0, cy0, cx1, cy1 = r["controls"]
        y = self.card_title(r["controls"], "Skills to show", dark=True)
        Stepper(ui, cx0 + pad, y + ui.px(30), self.n, 5, 25, lambda v: self.set("n", v), dark=True)
        ny = y + ui.px(78)
        notes = []
        if len(sub) and sub["small_cell"].all():
            notes.append(("Few adverts", "Read these results with caution."))
        if len(sub) and not sub["has_supply_data"].any():
            notes.append(("No curriculum data", "Supply is shown as zero for this region."))
        if self.app.settings.get("hide_small_cells"):
            notes.append(("Filtered", "Small-cell skills are hidden (Settings)."))
        if not notes:
            notes.append(("Reliable", "Enough adverts and curriculum data in this region."))
        for label, text in notes:
            if ny > cy1 - pad - ui.px(20):
                break
            w = Chip.draw(ui, cx0 + pad, ny, label, tone="accent" if label != "Reliable" else "low")
            ui.text(cx0 + pad + w + ui.px(10), ny, text, size="small", fill="highlight_muted", anchor="w",
                    width=cx1 - cx0 - pad * 2 - w - ui.px(10))
            ny += ui.px(42)

        for key, title, positive in (("top", "Taught less than demanded", True), ("low", "Taught more than demanded", False)):
            rx0, ry0, rx1, ry1 = r[key]
            self.card_title(r[key], title, icon="trending-up" if positive else None)
            rows = self.bar_rows(sub, positive)
            bx0, by0, bx1, by1 = self.bar_area(r[key])
            if not rows:
                ui.text(rx0 + pad, ry0 + pad * 3, "No skills to show.", size="label", fill="muted")
                continue
            row_h = (by1 - by0) / len(rows)
            for i, (name, v) in enumerate(rows):
                ty = ry0 + by0 + i * row_h + row_h * 0.62 - ui.px(3)
                ui.text(rx0 + bx0, ty, ui.fit(name, (bx1 - bx0) * 0.75, "small"), size="small", anchor="sw")
                ui.text(rx0 + bx1, ty, pp(v), size="small", fill="muted", anchor="se")

        mx0, my0, mx1, my1 = r["map"]
        self.card_title(r["map"], "Adverts by region", icon="map-pinned")
        frame = region_map_frame(self.d["gaps"])
        pts = self.map_points(mx1 - mx0, my1 - my0)
        for _, row in frame.iterrows():
            px, py = pts[row["rsa_region"]]
            tag = f"mapdot:{row['rsa_region']}"
            active = row["rsa_region"] == self.region
            dx, dy, anchor = LABELS.get(row["rsa_region"], (1, 0, "w"))
            ui.text(mx0 + px + dx * ui.px(30), my0 + py + dy * ui.px(26), f"{SHORT[row['rsa_region']]}  {num(row['postings'])}",
                    size="small", weight="medium" if active else "regular", fill="text" if active else "muted", anchor=anchor, tags=(tag,))
            hit = ui.pill_img(ui.px(40), ui.px(40), (255, 255, 255, 1))
            item, normal = ui.image(mx0 + px, my0 + py, hit, anchor="center", tags=(tag,))
            ui.bind_click(tag, lambda reg=row["rsa_region"]: self.set("region", reg))
        sel = frame[frame["rsa_region"] == self.region]
        if len(sel):
            ui.text(mx0 + pad, my1 - pad, f"Top gap here: {sel['top_gap_skill'].iloc[0]}", size="small", fill="muted", anchor="sw")

        tx0, ty0, tx1, ty1 = r["table"]
        y = self.card_title(r["table"], "Full table")
        rows = self.visible_rows(sub)[["skill", "skill_group", "postings", "demand_share", "supply_share", "gap", "small_cell"]]
        rows = rows.assign(small_cell=rows["small_cell"].map({True: "Few", False: ""})).to_dict("records")
        cols = [("skill", "Skill", 3), ("skill_group", "Group", 2), ("postings", "Adverts", 1.2, num, "e"),
                ("demand_share", "Demand", 1.2, pct, "e"), ("supply_share", "Taught", 1.2, pct, "e"),
                ("gap", "Gap", 1.3, pp, "e"), ("small_cell", "", 0.9, "chip", "e")]
        Table(ui, (tx0 + pad, y, tx1 - pad, ty1 - pad - ui.px(14)), cols, rows, key=f"regions:{self.region}", row_h=34)

    def group_cards(self, area):
        self.rects = {"heat": area}
        groups = self.d["groups"]
        return [CardSpec("rg.heat", area, painter=self.heat_painter(groups), content=(len(groups),), hover=False)]

    def heat_layout(self, w, h):
        groups = self.d["groups"]
        rows = sorted(groups["skill_group"].unique())
        cols = region_order(groups["rsa_region"])
        label_w = self.ui.px(170)
        top = self.pad + self.ui.px(92)
        cw = (w - self.pad * 2 - label_w) / max(1, len(cols))
        rh = min(self.ui.px(46), (h - top - self.pad - self.ui.px(30)) / max(1, len(rows)))
        return rows, cols, label_w, top, cw, rh

    def heat_painter(self, groups):
        def paint(img, scale):
            if groups.empty:
                return
            rows, cols, label_w, top, cw, rh = self.heat_layout(img.width, img.height)
            pivot = groups.pivot_table(index="skill_group", columns="rsa_region", values="gap")
            peak = float(pivot.abs().max().max() or 1)
            for i, grp in enumerate(rows):
                for j, reg in enumerate(cols):
                    v = pivot.at[grp, reg] if reg in pivot.columns and grp in pivot.index else float("nan")
                    if v != v:
                        continue
                    cell = glass.heat_cell(int(cw - self.ui.px(6)), int(rh - self.ui.px(6)), v, peak, radius=self.ui.px(10))
                    img.alpha_composite(cell, (int(self.pad + label_w + j * cw), int(top + i * rh)))
        return paint

    def draw_groups(self, area):
        ui, pad = self.ui, self.pad
        x0, y0, x1, y1 = area
        self.card_title(area, "Gap by skill group and region",
                        "Coral cells: taught less than demanded. Sand cells: taught more than demanded. Values in percentage points.")
        groups = self.d["groups"]
        if groups.empty:
            ui.text(x0 + pad, y0 + pad * 4, "No skill-group results yet.", size="label", fill="muted")
            return
        rows, cols, label_w, top, cw, rh = self.heat_layout(x1 - x0, y1 - y0)
        pivot = groups.pivot_table(index="skill_group", columns="rsa_region", values="gap")
        for j, reg in enumerate(cols):
            ui.text(x0 + pad + label_w + j * cw + (cw - ui.px(6)) / 2, y0 + top - ui.px(12), SHORT.get(reg, reg),
                    size="small", weight="medium", fill="muted", anchor="s")
        for i, grp in enumerate(rows):
            cy = y0 + top + i * rh + (rh - ui.px(6)) / 2
            ui.text(x0 + pad, cy, grp, size="label", anchor="w")
            for j, reg in enumerate(cols):
                v = pivot.at[grp, reg] if reg in pivot.columns and grp in pivot.index else float("nan")
                if v == v:
                    dark = abs(v) > float(pivot.abs().max().max() or 1) * 0.45
                    ui.text(x0 + pad + label_w + j * cw + (cw - ui.px(6)) / 2, cy, f"{v * 100:+.1f}", size="small",
                            fill="highlight_text" if dark else "text", anchor="center")


class PillTabsProbe:
    def __init__(self, ui, regions, max_w):
        pad, gap, h = ui.px(18), ui.px(8), ui.px(36)
        widths = [ui.measure(SHORT.get(r, r), "label", "medium") + pad * 2 for r in regions]
        rows, w = 1, 0
        for x in widths:
            if w and w + x > max_w:
                rows, w = rows + 1, 0
            w += x + gap
        self.height = rows * h + (rows - 1) * gap
