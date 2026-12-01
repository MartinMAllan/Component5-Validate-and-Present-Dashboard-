from screens.base import Screen, grid, pct
from widgets import CardSpec, Chip, Gauge, Table


class QualityScreen(Screen):
    key = "quality"
    icon = "shield-check"
    title = "Validation and quality"

    def header_subtitle(self):
        return "Agreement of the gap index with official benchmarks, and the Definition of Done checks on the data."

    def placeholder(self):
        v = self.d["validation"]
        return not v.empty and v["benchmark_file"].astype(str).str.contains("ILLUSTRATIVE").any()

    def cards(self, area):
        g = grid(area, 3, 2, self.gap, col_weights=[0.8, 1.2, 1.2], row_weights=[1, 1])
        self.rects = r = {"ring": g(0, 0), "notice": g(0, 1), "validation": g(1, 0, 2), "gate": g(1, 1, 2)}
        gate = self.d["quality_gate"]
        rate = float((gate["result"] == "PASS").mean()) if not gate.empty else 0.0
        w, h = r["ring"][2] - r["ring"][0], r["ring"][3] - r["ring"][1]
        d = int(min(w * 0.7, h - self.pad * 4))
        return [
            CardSpec("q.ring", r["ring"], painter=Gauge.painter("ring", rate, (int((w - d) / 2), int(self.pad * 2.6), d)),
                     content=(round(rate, 4),), hover=False),
            CardSpec("q.notice", r["notice"], highlight=True, hover=False),
            CardSpec("q.validation", r["validation"], hover=False),
            CardSpec("q.gate", r["gate"], hover=False),
        ]

    def draw(self, area):
        ui, r, pad = self.ui, self.rects, self.pad
        gate, v = self.d["quality_gate"], self.d["validation"]
        x0, y0, x1, y1 = r["ring"]
        self.card_title(r["ring"], "Definition of Done", icon="shield-check")
        rate = float((gate["result"] == "PASS").mean()) if not gate.empty else 0.0
        w, h = x1 - x0, y1 - y0
        d = min(w * 0.7, h - pad * 4)
        Gauge.label(ui, (x0 + x1) / 2, y0 + pad * 2.6 + d / 2, pct(rate, 0), f"{int((gate['result'] == 'PASS').sum()) if not gate.empty else 0} of {len(gate)} checks passed", diameter=d)

        x0, y0, x1, y1 = r["notice"]
        y = self.card_title(r["notice"], "Benchmark status", dark=True)
        if v.empty:
            msg, tone, chip = "Run run_validation.py to produce validation results.", "medium", "Not run"
        elif self.placeholder():
            msg, tone, chip = ("Validation uses placeholder benchmark values. Add input/benchmark.csv with real survey "
                               "figures before reporting these results."), "accent", "Placeholder"
        else:
            msg, tone, chip = f"Validated against {v['benchmark_file'].iloc[0]}.", "pass", "Real benchmark"
        Chip.draw(ui, x0 + pad, y + ui.px(12), chip, tone=tone)
        ui.text(x0 + pad, y + ui.px(40), msg, size="label", fill="highlight_text", width=x1 - x0 - pad * 2)

        x0, y0, x1, y1 = r["validation"]
        y = self.card_title(r["validation"], "Agreement with official benchmarks", "Spearman rank correlation between gap and benchmark, per region.")
        cols = [("rsa_region", "Region", 3), ("pairs", "Pairs", 1, None, "e"),
                ("spearman_rho", "Rho", 1, lambda x: "–" if x != x else f"{x:+.2f}", "e"),
                ("p_value", "p", 1, lambda x: "–" if x != x else f"{x:.3f}", "e"), ("verdict", "Verdict", 2.4, "chip", "e")]
        Table(ui, (x0 + pad, y, x1 - pad, y1 - pad - ui.px(14)), cols, v.to_dict("records") if not v.empty else [],
              key="validation", row_h=38, empty="Run run_validation.py to produce validation results.")

        x0, y0, x1, y1 = r["gate"]
        y = self.card_title(r["gate"], "Data quality checks", "Component 1 quality report against the thresholds in config.yaml.")
        cols = [("snapshot", "Snapshot", 1.4), ("check", "Check", 3), ("value", "Value", 1.2, lambda x: f"{x:g}" if isinstance(x, float) else x, "e"),
                ("limit", "Limit", 1, None, "e"), ("result", "Result", 1.2, "chip", "e")]
        Table(ui, (x0 + pad, y, x1 - pad, y1 - pad - ui.px(14)), cols, gate.to_dict("records") if not gate.empty else [],
              key="gate", row_h=38)
