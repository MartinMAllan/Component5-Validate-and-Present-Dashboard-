import pandas as pd

import glass
from screens.base import NATIONAL, Screen, grid, initials, mtime, num, pct, pp, rel_time
from theme import THEME
from widgets import CardSpec, Chip, Gauge


class OverviewScreen(Screen):
    key = "overview"
    icon = "house"
    title = "Overview"

    def facts(self):
        d = self.d
        gaps = d["gaps"]
        nat = gaps[gaps["rsa_region"] == NATIONAL].sort_values("gap", ascending=False)
        regional = gaps[~gaps["rsa_region"].isin([NATIONAL, "Unassigned"])]
        trends = d["trends"]
        tnat = trends[trends["rsa_region"] == NATIONAL] if not trends.empty else trends
        gate = d["quality_gate"]
        risks = d["risks"]
        return {
            "top": nat.iloc[0] if not nat.empty else None,
            "adverts": int(nat["region_postings"].max()) if not nat.empty else 0,
            "regions": regional["rsa_region"].nunique(),
            "supply_regions": int(regional.groupby("rsa_region")["has_supply_data"].any().sum()) if not regional.empty else 0,
            "skills": nat["skill"].nunique(),
            "emerging": int((tnat["trend"] == "emerging").sum()) if not tnat.empty else 0,
            "declining": int((tnat["trend"] == "declining").sum()) if not tnat.empty else 0,
            "stable": int((tnat["trend"] == "stable").sum()) if not tnat.empty else 0,
            "gate_pass": (gate["result"] == "PASS").mean() if not gate.empty else 0,
            "gate_n": len(gate),
            "high_risks": int((risks["rating"] == "High").sum()) if not risks.empty else 0,
            "risks": risks,
        }

    def header_subtitle(self):
        f = self.facts()
        return f"{f['high_risks']} high risks to review · {f['emerging']} emerging skills"

    def workload(self):
        raci = self.d["raci"]
        risks = self.d["risks"]
        rows = []
        if raci.empty:
            return rows
        for person in raci.columns[1:]:
            col = raci[person].astype(str)
            ra = int(col.str.contains("R|A").sum())
            owned = int((risks["owner"] == person).sum()) if not risks.empty else 0
            rows.append((person, ra * 2 + int((col == "C").sum()) + owned))
        return sorted(rows, key=lambda r: -r[1])

    def activity(self):
        app = self.app
        files = [("Gap index rebuilt", self.d["gap_dir"] / "gap_index.csv"),
                 ("Trends recalculated", self.d["gap_dir"] / "trends.csv"),
                 ("Forecasts updated", self.d["gap_dir"] / "forecasts.csv"),
                 ("Validation run", app.out_dir / "validation.csv"),
                 ("Quality gate checked", app.out_dir / "quality_gate.csv"),
                 ("Risk register edited", app.gov_dir / "risk_register.csv")]
        rows = [(label, mtime(p)) for label, p in files if mtime(p)]
        return sorted(rows, key=lambda r: r[1], reverse=True)

    def cards(self, area):
        g = grid(area, 4, 3, self.gap, row_weights=[1.05, 1, 1])
        f = self.facts()
        self.rects = r = {
            "top": g(0, 0, 2), "adverts": g(2, 0), "quality": g(3, 0),
            "supply": g(0, 1), "trends": g(1, 1), "team": g(2, 1, 2),
            "fresh": g(0, 2), "activity": g(1, 2, 2), "risks": g(3, 2),
        }
        S = self.ui.S
        ring_d = int(min(r["quality"][2] - r["quality"][0], r["quality"][3] - r["quality"][1]) * 0.56)
        qx = int((r["quality"][2] - r["quality"][0] - ring_d) / 2)
        sw = r["supply"][2] - r["supply"][0]
        half_d = int(min(sw * 0.62, (r["supply"][3] - r["supply"][1]) * 1.0))
        team = self.workload()

        def team_painter(img, scale):
            if not team:
                return
            w = int(img.width * 0.62)
            h = int(img.height - self.pad * 2 - self.ui.px(46))
            peak = max(v for _, v in team) or 1
            bimg, _ = glass.bars(w, h, [(n, v / peak) for n, v in team], value_fmt="{:.0%}")
            img.alpha_composite(bimg, (int(img.width * 0.33), int(self.pad + self.ui.px(40))))

        supply_val = f["supply_regions"] / max(1, f["regions"])
        nav = self.app.navigate
        return [
            CardSpec("ov.top", r["top"], highlight=True, on_click=lambda: nav("regions")),
            CardSpec("ov.adverts", r["adverts"]),
            CardSpec("ov.quality", r["quality"], painter=Gauge.painter("ring", f["gate_pass"], (qx, int(self.pad * 2.3), ring_d)),
                     content=(round(f["gate_pass"], 3),), on_click=lambda: nav("quality")),
            CardSpec("ov.supply", r["supply"], painter=Gauge.painter("half", supply_val, (int((sw - half_d) / 2), int(self.pad * 2.4), half_d)),
                     content=(f["supply_regions"], f["regions"])),
            CardSpec("ov.trends", r["trends"], on_click=lambda: nav("trends")),
            CardSpec("ov.team", r["team"], painter=team_painter, content=tuple(team), on_click=lambda: nav("governance", "Team")),
            CardSpec("ov.fresh", r["fresh"], highlight=True),
            CardSpec("ov.activity", r["activity"]),
            CardSpec("ov.risks", r["risks"], on_click=lambda: nav("governance", "Risks")),
        ]

    def draw(self, area):
        ui, r, f, pad = self.ui, self.rects, self.facts(), self.pad
        top = f["top"]
        x0, y0, x1, y1 = r["top"]
        self.card_title(r["top"], "Biggest skill gap in Scotland", dark=True, icon="sparkles")
        if top is not None:
            ui.text(x0 + pad, y0 + pad + ui.px(44), ui.fit(str(top["skill"]).capitalize(), (x1 - x0) * 0.62, "h1", "light"),
                    size="h1", weight="light", fill="highlight_text")
            ui.text(x0 + pad, y0 + pad + ui.px(100), f"{top['skill_group']} · in {num(top['postings'])} adverts",
                    size="label", fill="highlight_muted")
            ui.text(x1 - pad, y0 + pad + ui.px(30), pp(top["gap"]).replace(" pp", ""), size="metric", weight="light",
                    fill="highlight_text", anchor="ne")
            ui.text(x1 - pad, y0 + pad + ui.px(120), "percentage points gap", size="label", fill="highlight_muted", anchor="ne")
            by = y1 - pad - ui.px(16)
            ui.text(x0 + pad, by, f"Demand share  {pct(top['demand_share'])}", size="label", weight="medium", fill="highlight_text", anchor="sw")
            ui.text(x0 + pad + ui.px(190), by, f"Taught share  {pct(top['supply_share'])}", size="label", weight="medium",
                    fill="highlight_text", anchor="sw")
            ui.text(x1 - pad, by, "Open regions  →", size="label", weight="medium", fill="accent_text", anchor="se")

        x0, y0, x1, y1 = r["adverts"]
        self.card_title(r["adverts"], "Adverts analysed", icon="layout-grid")
        ui.text(x0 + pad, y1 - pad - ui.px(34), num(f["adverts"]), size="metric", weight="light", anchor="sw")
        ui.text(x0 + pad, y1 - pad, f"across {f['regions']} regions · {f['skills']} skills", size="label", fill="muted", anchor="sw")

        x0, y0, x1, y1 = r["quality"]
        self.card_title(r["quality"], "Data quality", icon="shield-check")
        cx = (x0 + x1) / 2
        ring_d = min(x1 - x0, y1 - y0) * 0.56
        cy = y0 + pad * 2.3 + ring_d / 2
        ui.text(cx, cy, pct(f["gate_pass"], 0), size=min(46, ring_d * 0.22 / ui.S), weight="light", anchor="center")
        ui.text(cx, y1 - pad, f"Definition of Done checks passed ({f['gate_n']})", size="small", fill="muted", anchor="s")

        x0, y0, x1, y1 = r["supply"]
        self.card_title(r["supply"], "Curriculum coverage", icon="map-pinned")
        sw = x1 - x0
        half_d = min(sw * 0.62, (y1 - y0) * 1.0)
        ui.text((x0 + x1) / 2, y0 + pad * 2.4 + half_d / 2, f"{f['supply_regions']}/{f['regions']}", size="metric_small",
                weight="light", anchor="s")
        ui.text((x0 + x1) / 2, y1 - pad, "regions with curriculum data", size="label", fill="muted", anchor="s")

        x0, y0, x1, y1 = r["trends"]
        self.card_title(r["trends"], "Emerging skills", icon="trending-up")
        ui.text(x0 + pad, y1 - pad - ui.px(40), str(f["emerging"]), size="metric", weight="light", anchor="sw")
        ui.text(x0 + pad, y1 - pad, f"{f['declining']} declining · {f['stable']} stable", size="label", fill="muted", anchor="sw")
        Chip.draw(ui, x1 - pad, y0 + pad + ui.px(10), "Mann-Kendall", tone="accent", anchor="e")

        x0, y0, x1, y1 = r["team"]
        self.card_title(r["team"], "Team workload", icon="users")
        team = self.workload()
        if team:
            h = y1 - y0 - pad * 2 - ui.px(46)
            row_h = h / len(team)
            peak = max(v for _, v in team) or 1
            for i, (name, v) in enumerate(team):
                cy = y0 + pad + ui.px(40) + i * row_h + row_h * 0.62 + ui.px(6)
                ui.text(x0 + pad, cy, ui.fit(name, (x1 - x0) * 0.30 - pad, "label"), size="label", anchor="w")
                ui.text(x1 - pad, cy - ui.px(12), f"{v / peak:.0%}", size="small", fill="muted", anchor="e")

        x0, y0, x1, y1 = r["fresh"]
        self.card_title(r["fresh"], "Data freshness", dark=True, icon="calendar-clock")
        ts = mtime(self.d["gap_dir"] / "gap_index.csv")
        if ts:
            age = rel_time(ts)
            value, unit = (age.split(" ", 1) + [""])[:2] if age[0].isdigit() else (age, "")
            ui.text(x0 + pad, y1 - pad - ui.px(36), value, size="metric", weight="light", fill="highlight_text", anchor="sw")
            ui.text(x0 + pad + ui.measure(value, "metric", "light") + ui.px(10), y1 - pad - ui.px(50), unit, size="h3",
                    fill="highlight_muted", anchor="sw")
            ui.text(x0 + pad, y1 - pad, f"Gap index built {ts:%d %b %Y, %H:%M}", size="label", fill="highlight_muted", anchor="sw")
        if self.d["gap_sample"]:
            Chip.draw(ui, x1 - pad, y0 + pad + ui.px(10), "Sample data", tone="accent", anchor="e")

        x0, y0, x1, y1 = r["activity"]
        y = self.card_title(r["activity"], "Recent activity", icon="refresh-cw")
        rows = self.activity()
        row_h = ui.px(34)
        for label, ts in rows[: int((y1 - y - pad) // row_h)]:
            dot = ui.pill_cache.get_or(("dot", ui.px(9)), lambda: glass.circle(ui.px(9), THEME["colors"]["accent"]))
            ui.image(x0 + pad, y + row_h / 2, dot, anchor="w")
            ui.text(x0 + pad + ui.px(20), y + row_h / 2, label, size="label", anchor="w")
            ui.text(x1 - pad, y + row_h / 2, rel_time(ts), size="small", fill="muted", anchor="e")
            y += row_h

        x0, y0, x1, y1 = r["risks"]
        y = self.card_title(r["risks"], "Project risks", icon="shield-check")
        risks = f["risks"]
        for i, rating in enumerate(["High", "Medium", "Low"]):
            n = int((risks["rating"] == rating).sum()) if not risks.empty else 0
            cy = y + ui.px(10) + i * ui.px(44)
            Chip.draw(ui, x0 + pad, cy, rating)
            ui.text(x1 - pad, cy, str(n), size="h2", weight="light", anchor="e")
