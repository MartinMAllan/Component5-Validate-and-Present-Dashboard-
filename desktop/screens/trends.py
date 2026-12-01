import glass
from screens.base import NATIONAL, SHORT, Screen, grid, num, region_order
from screens.regions import PillTabsProbe
from widgets import CardSpec, Chip, PillField, PillTabs, Table


class TrendsScreen(Screen):
    key = "trends"
    icon = "trending-up"
    title = "Trends and forecasts"
    subtabs = ["Trends", "Forecasts"]

    def header_subtitle(self):
        if self.sub == "Forecasts":
            return "Monthly adverts mentioning a skill, with a 12-month forecast and 95% interval."
        return "Share of adverts mentioning each skill per month. Mann-Kendall test on a 3-month moving average."

    @property
    def region(self):
        regions = region_order(self.d["trends"]["rsa_region"]) if not self.d["trends"].empty else [NATIONAL]
        value = self.get("region", regions[0])
        return value if value in regions else regions[0]

    def region_trends(self):
        t = self.d["trends"]
        return t[t["rsa_region"] == self.region] if not t.empty else t

    def skill(self, options):
        value = self.get("skill")
        return value if value in options else (options[0] if options else None)

    def cards(self, area):
        if self.sub == "Forecasts":
            return self.forecast_cards(area)
        t = self.d["trends"]
        if t.empty:
            self.rects = {"empty": area}
            return [CardSpec("tr.empty", area, hover=False)]
        x0, y0, x1, y1 = area
        probe = PillTabsProbe(self.ui, region_order(t["rsa_region"]), x1 - x0)
        top = y0 + probe.height + self.gap
        g = grid((x0, top, x1, y1), 3, 2, self.gap, col_weights=[1, 1, 1.15], row_weights=[0.42, 1])
        self.rects = r = {"emerging": g(0, 0), "declining": g(1, 0), "stable": g(2, 0), "chart": g(0, 1, 2), "table": g(2, 1)}
        rt = self.region_trends()
        skills = sorted(rt["skill"].unique())
        skill = self.skill(skills)
        series = self.d["monthly"]
        series = series[(series["rsa_region"] == self.region) & (series["skill"] == skill)].sort_values("month")
        months, values = list(series["month"]), [float(v) for v in series["share"]]

        def chart(img, scale):
            if not months:
                return
            ch = glass.line_chart(img.width - self.pad * 2, img.height - self.pad * 2 - self.ui.px(70), months,
                                  [(skill, values, 0, False)], y_fmt="{:.1%}", px=self.ui.px(13))
            img.alpha_composite(ch, (int(self.pad), int(self.pad + self.ui.px(66))))

        return [
            CardSpec("tr.emerging", r["emerging"], highlight=True, hover=False),
            CardSpec("tr.declining", r["declining"], hover=False),
            CardSpec("tr.stable", r["stable"], hover=False),
            CardSpec("tr.chart", r["chart"], painter=chart, content=(self.region, skill, len(values)), hover=False),
            CardSpec("tr.table", r["table"], hover=False),
        ]

    def draw(self, area):
        if self.sub == "Forecasts":
            return self.draw_forecasts(area)
        ui, r, pad = self.ui, self.rects, self.pad
        if "empty" in r:
            ui.text(r["empty"][0] + pad, r["empty"][1] + pad, "No trend results yet.", size="h3", fill="muted")
            return
        x0, y0, x1, y1 = area
        regions = region_order(self.d["trends"]["rsa_region"])
        PillTabs(ui, x0, y0, [SHORT.get(x, x) for x in regions], SHORT.get(self.region, self.region),
                 lambda s: self.set("region", next(k for k in regions if SHORT.get(k, k) == s)), max_w=x1 - x0)
        t = self.region_trends()
        for key, label, dark in (("emerging", "Emerging skills", True), ("declining", "Declining skills", False),
                                 ("stable", "Stable skills", False)):
            rx0, ry0, rx1, ry1 = r[key]
            ui.text(rx0 + pad, ry0 + pad * 0.85, label, size="label", fill="highlight_muted" if dark else "muted")
            ui.text(rx0 + pad, ry1 - pad * 0.7, str(int((t["trend"] == key).sum())), size="metric", weight="light",
                    fill="highlight_text" if dark else "text", anchor="sw")
        cx0, cy0, cx1, cy1 = r["chart"]
        skills = sorted(t["skill"].unique())
        skill = self.skill(skills)
        PillField(ui, self.app.root, cx0 + pad, cy0 + pad * 0.8, min(ui.px(460), (cx1 - cx0) * 0.6), "Skill", skill, skills,
                  lambda s: self.set("skill", s))
        row = t[t["skill"] == skill]
        if len(row):
            Chip.draw(ui, cx1 - pad, cy0 + pad * 0.8 + ui.px(22), row["trend"].iloc[0], anchor="e")
        tx0, ty0, tx1, ty1 = r["table"]
        y = self.card_title(r["table"], "Emerging and declining")
        rows = t[t["trend"].isin(["emerging", "declining"])].sort_values("tau", ascending=False).to_dict("records")
        cols = [("skill", "Skill", 3), ("trend", "Trend", 1.6, "chip"), ("tau", "Tau", 1, lambda v: f"{v:+.2f}", "e"),
                ("p_value", "p", 1, lambda v: f"{v:.3f}", "e")]
        Table(ui, (tx0 + pad, y, tx1 - pad, ty1 - pad - ui.px(14)), cols, rows, key=f"trends:{self.region}", row_h=36,
              empty="No significant trends in this region.")

    def forecast_cards(self, area):
        fc = self.d["forecasts"]
        if fc.empty:
            self.rects = {"empty": area}
            return [CardSpec("fc.empty", area, hover=False)]
        g = grid(area, 3, 2, self.gap, col_weights=[1, 1, 1.05], row_weights=[1, 0.62])
        self.rects = r = {"chart": g(0, 0, 2, 2), "metrics": g(2, 0), "warning": g(2, 1)}
        skills = sorted(fc["skill"].unique())
        skill = self.skill(skills)
        f = fc[fc["skill"] == skill]
        obs = f[f["model"] == "observed"].sort_values("month")
        fut = f[f["model"] != "observed"].sort_values("month")
        months = list(obs["month"]) + list(fut["month"])
        start = len(obs)

        def chart(img, scale):
            if not months:
                return
            series = [("observed", [float(v) for v in obs["forecast"]], 0, False)]
            band = None
            if len(fut):
                series.append((f"forecast ({fut['model'].iloc[0]})", [float(v) for v in fut["forecast"]], start, True))
                band = ([float(v) for v in fut["lower"]], [float(v) for v in fut["upper"]], start)
            ch = glass.line_chart(img.width - self.pad * 2, img.height - self.pad * 2 - self.ui.px(84), months, series, band,
                                  y_fmt="{:,.0f}", px=self.ui.px(13))
            img.alpha_composite(ch, (int(self.pad), int(self.pad + self.ui.px(80))))

        return [
            CardSpec("fc.chart", r["chart"], painter=chart, content=(skill, len(months)), hover=False),
            CardSpec("fc.metrics", r["metrics"], hover=False),
            CardSpec("fc.warning", r["warning"], highlight=True, hover=False),
        ]

    def draw_forecasts(self, area):
        ui, r, pad = self.ui, self.rects, self.pad
        if "empty" in r:
            ui.text(r["empty"][0] + pad, r["empty"][1] + pad, "No forecasts yet.", size="h3", fill="muted")
            return
        fc, metrics = self.d["forecasts"], self.d["metrics"]
        skills = sorted(fc["skill"].unique())
        skill = self.skill(skills)
        cx0, cy0, cx1, cy1 = r["chart"]
        PillField(ui, self.app.root, cx0 + pad, cy0 + pad * 0.8, min(ui.px(460), (cx1 - cx0) * 0.6), "Skill", skill, skills,
                  lambda s: self.set("skill", s))
        fut = fc[(fc["skill"] == skill) & (fc["model"] != "observed")]
        if len(fut):
            Chip.draw(ui, cx1 - pad, cy0 + pad * 0.8 + ui.px(22), f"Best model: {fut['model'].iloc[0]}", tone="accent", anchor="e")
            ui.text(cx1 - pad, cy1 - pad * 0.6, f"Next month: {num(fut['forecast'].iloc[0])} adverts "
                    f"(95% interval {num(fut['lower'].iloc[0])}–{num(fut['upper'].iloc[0])})", size="small", fill="muted", anchor="se")
        mx0, my0, mx1, my1 = r["metrics"]
        y = self.card_title(r["metrics"], "Rolling-origin accuracy")
        m = metrics[metrics["skill"] == skill] if not metrics.empty else metrics
        rows = m.assign(best=m["best"].map({True: "Best", False: ""})).to_dict("records") if len(m) else []
        cols = [("model", "Model", 1.4), ("MAE", "MAE", 1, lambda v: f"{v:,.1f}", "e"), ("RMSE", "RMSE", 1, lambda v: f"{v:,.1f}", "e"),
                ("SMAPE", "SMAPE", 1, lambda v: f"{v:.1f}%", "e"), ("best", "", 1, "chip", "e")]
        Table(ui, (mx0 + pad, y, mx1 - pad, my1 - pad), cols, rows, key=f"fc:{skill}", row_h=38)
        wx0, wy0, wx1, wy1 = r["warning"]
        y = self.card_title(r["warning"], "Read with care", dark=True, icon="calendar-clock")
        ui.text(wx0 + pad, y, "Adverts are grouped by posting date. With only one or two collection snapshots, older months "
                "hold only the adverts still live on the collection day, so the series rises artificially towards the "
                "snapshot. Treat forecasts as a method demonstration until weekly snapshots have built up.",
                size="small", fill="highlight_text", width=wx1 - wx0 - pad * 2)
