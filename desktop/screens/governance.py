import pandas as pd

import glass
from screens.base import Screen, grid, initials, inset
from theme import THEME
from widgets import CardSpec, Chip, Table

STATUSES = ["Open", "Mitigating", "Closed"]
AVATAR_COLOURS = ["#f5e6dc", "#f7c6a9", "#f2b263", "#a9c99f", "#e8c9a6"]


class GovernanceScreen(Screen):
    key = "governance"
    icon = "users"
    title = "Project governance"
    subtabs = ["Risks", "Team"]

    def header_subtitle(self):
        if self.sub == "Team":
            return "Who is responsible, accountable, consulted and informed for each deliverable."
        dirty = " · unsaved changes" if self.get("dirty") else ""
        return f"Drag risk cards between columns to update their status{dirty}."

    def header_actions(self):
        return [("save", self.save, 1 if self.get("dirty") else 0)] if self.sub == "Risks" else []

    def risks(self):
        r = self.d["risks"]
        if r.empty:
            return r
        r["status"] = r["status"].where(r["status"].isin(STATUSES), "Open")
        return r

    def owner_colour(self, owner):
        people = sorted(self.d["risks"]["owner"].dropna().unique()) if not self.d["risks"].empty else []
        return AVATAR_COLOURS[people.index(owner) % len(AVATAR_COLOURS)] if owner in people else AVATAR_COLOURS[0]

    def cards(self, area):
        if self.sub == "Team":
            return self.team_cards(area)
        g = grid(area, 3, 1, self.gap)
        self.columns = {s: g(i, 0) for i, s in enumerate(STATUSES)}
        self.rects, specs = {}, []
        risks = self.risks()
        tile_h = self.ui.px(132)
        for status, rect in self.columns.items():
            specs.append(CardSpec(f"gv.col.{status}", rect, hover=False))
            items = risks[risks["status"] == status] if not risks.empty else risks
            offset = self.get(f"offset.{status}", 0)
            x0, y0, x1, y1 = rect
            y = y0 + self.pad + self.ui.px(54)
            for _, row in list(items.iterrows())[offset:]:
                if y + tile_h > y1 - self.pad:
                    break
                tr = (x0 + self.pad * 0.6, y, x1 - self.pad * 0.6, y + tile_h - self.ui.px(12))
                self.rects[row["risk_id"]] = tr
                specs.append(CardSpec(f"gv.risk.{row['risk_id']}", tr, radius=THEME["radius"]["tile"],
                                      content=(status,), hover=True))
                y += tile_h
        return specs

    def draw(self, area):
        if self.sub == "Team":
            return self.draw_team(area)
        ui, pad = self.ui, self.pad
        risks = self.risks()
        for status, rect in self.columns.items():
            x0, y0, cx1, y1 = rect
            n = int((risks["status"] == status).sum()) if not risks.empty else 0
            ui.text(x0 + pad, y0 + pad, status, size="h3", weight="medium")
            Chip.draw(ui, cx1 - pad, y0 + pad + ui.px(12), str(n), tone="accent" if status == "Open" else "low", anchor="e")
            items = risks[risks["status"] == status] if not risks.empty else risks
            offset = self.get(f"offset.{status}", 0)
            shown = sum(1 for rid in items["risk_id"] if rid in self.rects) if not items.empty else 0
            if offset or offset + shown < n:
                ui.text((x0 + cx1) / 2, y1 - pad * 0.45, f"{offset + 1}–{offset + shown} of {n} · scroll", size="small",
                        fill="muted", anchor="s")
            ui.add_scroll(rect, lambda step, s=status, total=n, vis=max(1, shown): self.scroll(s, step, total, vis))
        for _, row in risks.iterrows():
            rect = self.rects.get(row["risk_id"])
            if rect:
                self.draw_tile(row, rect)

    def draw_tile(self, row, rect):
        ui, pad = self.ui, self.ui.px(18)
        x0, y0, x1, y1 = rect
        tag = f"risk:{row['risk_id']}"
        ui.canvas.addtag_withtag(tag, f"card:gv.risk.{row['risk_id']}")
        dot = ui.pill_cache.get_or(("rdot", row["rating"], ui.px(10)), lambda: glass.circle(ui.px(10), THEME["colors"][row["rating"].lower()]))
        ui.image(x0 + pad, y0 + pad + ui.px(9), dot, anchor="w", tags=(tag,))
        ui.text(x0 + pad + ui.px(18), y0 + pad, f"{row['risk_id']} · {row['cluster']}", size="small", fill="muted", tags=(tag,))
        ui.text(x1 - pad, y0 + pad, f"{int(row['score'])}", size="label", weight="medium", anchor="ne", tags=(tag,))
        ui.text(x0 + pad, y0 + pad + ui.px(26), row["risk"], size="label", width=x1 - x0 - pad * 2, tags=(tag,))
        av_d = ui.px(30)
        av = ui.pill_cache.get_or(("avatar", row["owner"], av_d), lambda: glass.avatar(av_d, initials(row["owner"]), self.owner_colour(row["owner"])))
        ui.image(x0 + pad, y1 - pad * 0.7, av, anchor="sw", tags=(tag,))
        ui.text(x0 + pad + av_d + ui.px(8), y1 - pad * 0.7 - av_d / 2, ui.fit(row["owner"], (x1 - x0) * 0.5, "small"),
                size="small", fill="muted", anchor="w", tags=(tag,))
        Chip.draw(ui, x1 - pad, y1 - pad * 0.7 - av_d / 2, row["rating"], anchor="e", tags=(tag,))
        self.make_draggable(tag, row["risk_id"])

    def make_draggable(self, tag, risk_id):
        c = self.ui.canvas
        drag = {}

        def press(e):
            drag.update(x=e.x, y=e.y, sx=e.x, sy=e.y)
            c.tag_raise(tag)
            c.configure(cursor="fleur")

        def motion(e):
            c.move(tag, e.x - drag["x"], e.y - drag["y"])
            drag.update(x=e.x, y=e.y)

        def release(e):
            c.configure(cursor="")
            if abs(e.x - drag["sx"]) + abs(e.y - drag["sy"]) < 6:
                c.move(tag, drag["sx"] - e.x, drag["sy"] - e.y)
                return
            for status, (x0, y0, x1, y1) in self.columns.items():
                if x0 <= e.x <= x1:
                    self.move(risk_id, status)
                    return
            self.app.render()

        c.tag_bind(tag, "<ButtonPress-1>", press)
        c.tag_bind(tag, "<B1-Motion>", motion)
        c.tag_bind(tag, "<ButtonRelease-1>", release)

    def move(self, risk_id, status):
        risks = self.d["risks"]
        old = risks.loc[risks["risk_id"] == risk_id, "status"].iloc[0]
        if old != status:
            risks.loc[risks["risk_id"] == risk_id, "status"] = status
            self.app.state[f"{self.key}.dirty"] = True
            self.app.toast(f"{risk_id} moved to {status}. Press save to keep it.")
        self.app.render()

    def scroll(self, status, step, total, visible):
        offset = max(0, min(max(0, total - visible), self.get(f"offset.{status}", 0) + step))
        if offset != self.get(f"offset.{status}", 0):
            self.set(f"offset.{status}", offset)

    def save(self):
        path = self.app.gov_dir / "risk_register.csv"
        reg = pd.read_csv(path)
        status = dict(zip(self.d["risks"]["risk_id"], self.d["risks"]["status"]))
        reg["status"] = reg["risk_id"].map(status).fillna(reg["status"])
        reg.to_csv(path, index=False)
        self.d["risks"].to_csv(self.app.out_dir / "risk_register_scored.csv", index=False)
        self.app.state[f"{self.key}.dirty"] = False
        self.app.toast("Risk register saved.")
        self.app.render()

    def people(self):
        raci = self.d["raci"]
        risks = self.d["risks"]
        out = []
        if raci.empty:
            return out
        for person in raci.columns[1:]:
            col = raci[person].astype(str)
            owns = raci.loc[col.str.contains("R|A"), raci.columns[0]].tolist()
            counts = {k: int(col.str.contains(k).sum()) for k in "RACI"}
            owned = int((risks["owner"] == person).sum()) if not risks.empty else 0
            out.append({"name": person, "owns": owns, "counts": counts, "risks": owned,
                        "load": counts["R"] * 2 + counts["A"] + counts["C"] * 0.5 + owned})
        return out

    def team_cards(self, area):
        people = self.people()
        n = max(1, len(people))
        g = grid(area, n, 2, self.gap, row_weights=[1.1, 1])
        self.rects = {"raci": g(0, 1, n)}
        peak = max([p["load"] for p in people] or [1]) or 1
        specs = []
        for i, p in enumerate(people):
            rect = g(i, 0)
            self.rects[p["name"]] = rect

            def bar(img, scale, v=p["load"] / peak):
                w, h = img.width - self.pad * 2, self.ui.px(10)
                b = glass.Canvas2x(w, h)
                b.d.rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), h, fill=THEME["colors"]["track"])
                b.d.rounded_rectangle((0, 0, max(h * 2, w * 2 * v) - 1, h * 2 - 1), h, fill=glass.rgba(THEME["colors"]["accent"]))
                img.alpha_composite(b.done(), (int(self.pad), int(img.height - self.pad - self.ui.px(10))))
            specs.append(CardSpec(f"gv.person.{i}", rect, highlight=i == 0, painter=bar, content=(p["load"], peak)))
        specs.append(CardSpec("gv.raci", self.rects["raci"], hover=False))
        return specs

    def draw_team(self, area):
        ui, pad = self.ui, self.pad
        people = self.people()
        peak = max([p["load"] for p in people] or [1]) or 1
        for i, p in enumerate(people):
            dark = i == 0
            x0, y0, x1, y1 = self.rects[p["name"]]
            d = ui.px(64)
            av = ui.pill_cache.get_or(("avatar", p["name"], d), lambda: glass.avatar(d, initials(p["name"]), AVATAR_COLOURS[i % 5] if not dark else "#f07a4a"))
            ui.image(x0 + pad, y0 + pad, av)
            ui.text(x0 + pad, y0 + pad + d + ui.px(14), p["name"], size="h3", weight="medium", fill="highlight_text" if dark else "text",
                    width=x1 - x0 - pad * 2)
            role = "; ".join(o.split(" (")[0] for o in p["owns"]) or "Consulted on deliverables"
            ui.text(x0 + pad, y0 + pad + d + ui.px(64), role, size="small", fill="highlight_muted" if dark else "muted",
                    width=x1 - x0 - pad * 2)
            cy = y1 - pad - ui.px(66)
            cx = x0 + pad
            for k in "RACI":
                cx += Chip.draw(ui, cx, cy, f"{k} {p['counts'][k]}", tone="accent" if k in "RA" else "negative") + ui.px(6)
            ui.text(x1 - pad, y1 - pad - ui.px(18), f"Workload {p['load'] / peak:.0%} · {p['risks']} risks", size="small",
                    fill="highlight_muted" if dark else "muted", anchor="se")
        x0, y0, x1, y1 = self.rects["raci"]
        y = self.card_title(self.rects["raci"], "RACI matrix", "R responsible · A accountable · C consulted · I informed")
        raci = self.d["raci"]
        if raci.empty:
            return
        cols = [(raci.columns[0], "Deliverable", 3)] + [(c, c.split()[0], 1, None, "e") for c in raci.columns[1:]]
        Table(ui, (x0 + pad, y, x1 - pad, y1 - pad - ui.px(14)), cols, raci.to_dict("records"), key="raci", row_h=36)
