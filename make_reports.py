import numpy as np
import pandas as pd

from data import ROOT, gap_dir, load_config, pick
from report_style import PALETTE, Reporter, hbar


def main():
    cfg = load_config()
    out = ROOT / cfg["output_dir"]
    if not (out / "validation.csv").exists():
        raise SystemExit("Run python run_validation.py first.")
    _, bench_sample = pick(cfg, "benchmark_input", "benchmark_sample")
    _, gap_sample = gap_dir(cfg)
    sample = bench_sample or gap_sample
    v = pd.read_csv(out / "validation.csv")
    pairs = pd.read_csv(out / "validation_pairs.csv")
    gate = pd.read_csv(out / "quality_gate.csv")
    risks = pd.read_csv(out / "risk_register_scored.csv")
    raci = pd.read_csv(ROOT / cfg["governance_dir"] / "raci.csv")
    r = Reporter(ROOT, "Dashboard")
    note = "Benchmark is an ILLUSTRATIVE placeholder." if bench_sample else None

    nat = pairs[pairs["rsa_region"] == "All Scotland"]
    if len(nat):
        row = v[v["rsa_region"] == "All Scotland"]
        rho = row["spearman_rho"].iloc[0] if len(row) else float("nan")
        p = row["p_value"].iloc[0] if len(row) else float("nan")
        fig, ax = r.figure(7, 5)
        ax.scatter(nat["benchmark_score"], nat["gap"] * 100, s=60, color=PALETTE["coral"], edgecolor="white", zorder=3)
        for _, rr in nat.iterrows():
            ax.annotate(rr["skill_group"], (rr["benchmark_score"], rr["gap"] * 100), fontsize=8, xytext=(5, 3),
                        textcoords="offset points", color=PALETTE["brown"])
        ax.axhline(0, color=PALETTE["muted"], linewidth=0.8)
        ax.set_xlabel("Benchmark shortage score")
        ax.set_ylabel("Gap index (percentage points)")
        ax.set_title(f"Gap index against benchmark, All Scotland (Spearman ρ = {rho:+.2f}, p = {p:.3f})")
        r.save(fig, "validation_scatter", "Validation scatter", "Gap per skill group against the benchmark score", sample, note)

    vv = v.dropna(subset=["spearman_rho"])
    if len(vv):
        fig, ax = r.figure(8, 4.2)
        colours = [PALETTE["sage"] if t == "agrees" else PALETTE["coral"] if t == "disagrees" else PALETTE["sand"] for t in vv["verdict"]]
        hbar(ax, vv["rsa_region"].tolist(), vv["spearman_rho"].tolist(), colour=colours, fmt="{:+.2f}")
        ax.axvline(0, color=PALETTE["brown"], linewidth=0.8)
        ax.set_xlim(-1, 1)
        ax.set_xlabel("Spearman rank correlation with benchmark")
        ax.set_title("Agreement with benchmark by region (green: significant agreement)")
        r.save(fig, "validation_by_region", "Validation by region", "Spearman correlation per region with its verdict", sample, note)

    if len(gate):
        latest = gate[gate["snapshot"] == gate["snapshot"].max()]
        fig, ax = r.figure(7, 3.6)
        colours = [PALETTE["sage"] if x == "PASS" else PALETTE["coral"] for x in latest["result"]]
        ratio = [min(1.0, float(val) / float(lim)) if float(lim) else (0 if float(val) == 0 else 1)
                 for val, lim in zip(latest["value"], latest["limit"])]
        hbar(ax, latest["check"].str.replace("_", " ").tolist(), ratio, colour=colours, fmt="{:.0%}")
        ax.set_xlim(0, 1.15)
        ax.xaxis.set_major_formatter(lambda x, _: f"{x:.0%}")
        ax.set_xlabel("Value as a share of the allowed limit (100% = at the limit)")
        passed = int((gate["result"] == "PASS").sum())
        ax.set_title(f"Definition of Done checks, snapshot {latest['snapshot'].iloc[0]} ({passed} of {len(gate)} passed overall)")
        r.save(fig, "quality_gate", "Definition of Done", "Each data-quality check against its threshold", gap_sample)

    fig, ax = r.figure(6.5, 5.5)
    grid = np.zeros((5, 5))
    for l in range(1, 6):
        for i in range(1, 6):
            grid[5 - l, i - 1] = l * i
    from matplotlib.colors import LinearSegmentedColormap
    ax.imshow(grid, cmap=LinearSegmentedColormap.from_list("risk", ["#eef3ea", PALETTE["amber"], PALETTE["coral"]]),
              extent=(0.5, 5.5, 0.5, 5.5), alpha=0.75)
    jitter = {}
    for _, rr in risks.iterrows():
        k = (rr["impact"], rr["likelihood"])
        n = jitter.get(k, 0)
        jitter[k] = n + 1
        ax.text(rr["impact"] - 0.3 + 0.3 * (n % 3), rr["likelihood"] + 0.25 - 0.25 * (n // 3), rr["risk_id"], fontsize=8,
                ha="center", va="center", color=PALETTE["brown"], fontweight="medium")
    ax.set_xticks(range(1, 6))
    ax.set_yticks(range(1, 6))
    ax.set_xlabel("Impact")
    ax.set_ylabel("Likelihood")
    ax.grid(False)
    ax.set_title("Risk matrix (likelihood × impact)")
    r.save(fig, "risk_matrix", "Risk matrix", "Each risk placed by likelihood and impact")

    people = raci.columns[1:]
    counts = pd.DataFrame({k: [int(raci[p].astype(str).str.contains(k).sum()) for p in people] for k in "RACI"}, index=people)
    fig, ax = r.figure(8, 4)
    left = np.zeros(len(people))
    for k, colour in zip("RACI", [PALETTE["coral"], PALETTE["brown"], PALETTE["amber"], PALETTE["sand"]]):
        ax.barh(people, counts[k], left=left, color=colour, label={"R": "Responsible", "A": "Accountable", "C": "Consulted", "I": "Informed"}[k],
                height=0.6)
        left += counts[k].to_numpy()
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Deliverables")
    ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.14))
    ax.set_title("RACI roles per team member")
    r.save(fig, "raci_roles", "RACI roles", "Count of responsible, accountable, consulted and informed roles per person")

    r.table(v, "validation", "Validation results", "Spearman correlation per region", sample)
    r.table(gate, "quality_gate", "Quality gate", "Definition of Done checks", gap_sample)
    r.table(risks, "risk_register_scored", "Risk register", "Risks with score and rating")
    r.tests()
    r.finish()


if __name__ == "__main__":
    main()
