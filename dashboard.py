import pandas as pd
import streamlit as st

from data import load_all, load_config, region_map_frame

st.set_page_config(page_title="Scotland Skill-Gap Dashboard", layout="wide")
cfg = load_config()
d = load_all(cfg)

st.title("Regional skill gaps in Scotland")
st.caption(
    f"Sources: Adzuna job adverts (demand) and public curriculum descriptors (supply), mapped to ESCO. "
    f"Version {cfg['version']} · last updated {d['updated']}. "
    "A gap is a skill's share of job-advert demand minus its share of taught supply in the same region. "
    "It is a relative indicator, not a count of vacancies.")
if d["gap_sample"]:
    st.warning("Showing sample data. Run the Gap-Analysis component to see real results.")

gaps = d["gaps"]
if gaps.empty:
    st.error("No gap data found. Run the earlier components first.")
    st.stop()

tabs = st.tabs(["Regional gaps", "Skill groups", "Trends", "Forecasts", "Validation and quality", "Project governance"])

with tabs[0]:
    left, right = st.columns([2, 1])
    regions = sorted(gaps["rsa_region"].unique(), key=lambda r: (r != "All Scotland", r))
    with left:
        region = st.selectbox("Region", regions)
        sub = gaps[gaps["rsa_region"] == region]
        if sub["small_cell"].all():
            st.warning("Few adverts in this region: read these results with caution.")
        if not sub["has_supply_data"].any():
            st.info("No curriculum data for this region yet, so supply is shown as zero.")
        n = st.slider("Skills to show", 5, 25, 10)
        st.subheader("Skills most in demand compared with what is taught")
        st.bar_chart(sub.nlargest(n, "gap").set_index("skill")["gap"], horizontal=True)
        st.subheader("Skills taught more than adverts ask for")
        st.bar_chart(sub.nsmallest(n, "gap").set_index("skill")["gap"], horizontal=True)
    with right:
        st.subheader("Adverts by region")
        frame = region_map_frame(gaps)
        st.map(frame, latitude="lat", longitude="lon", size="size")
        st.dataframe(frame[["rsa_region", "postings", "top_gap_skill"]], hide_index=True, width="stretch")
    with st.expander("Full table"):
        st.dataframe(sub[["skill", "skill_group", "postings", "demand_share", "supply_share", "gap", "small_cell"]],
                     hide_index=True, width="stretch")

with tabs[1]:
    groups = d["groups"]
    if not groups.empty:
        pivot = groups.pivot_table(index="skill_group", columns="rsa_region", values="gap").round(3)
        st.subheader("Gap by skill group and region")
        st.dataframe(pivot, width="stretch")

with tabs[2]:
    trends, monthly = d["trends"], d["monthly"]
    if trends.empty:
        st.info("No trend results yet.")
    else:
        region = st.selectbox("Region ", sorted(trends["rsa_region"].unique(), key=lambda r: (r != "All Scotland", r)))
        t = trends[trends["rsa_region"] == region]
        c1, c2, c3 = st.columns(3)
        c1.metric("Emerging skills", int((t["trend"] == "emerging").sum()))
        c2.metric("Declining skills", int((t["trend"] == "declining").sum()))
        c3.metric("Stable skills", int((t["trend"] == "stable").sum()))
        skill = st.selectbox("Skill", sorted(t["skill"].unique()))
        series = monthly[(monthly["rsa_region"] == region) & (monthly["skill"] == skill)]
        st.line_chart(series.set_index("month")["share"])
        st.caption("Share of adverts mentioning the skill each month. Mann-Kendall test on a 3-month moving average.")
        st.dataframe(t[t["trend"].isin(["emerging", "declining"])].sort_values("tau", ascending=False),
                     hide_index=True, width="stretch")

with tabs[3]:
    fc, metrics = d["forecasts"], d["metrics"]
    if fc.empty:
        st.info("No forecasts yet.")
    else:
        skill = st.selectbox("Skill ", sorted(fc["skill"].unique()))
        f = fc[fc["skill"] == skill]
        observed = f[f["model"] == "observed"].set_index("month")["forecast"].rename("observed")
        future = f[f["model"] != "observed"].set_index("month")
        chart = pd.concat([observed, future["forecast"].rename("forecast"), future["lower"], future["upper"]], axis=1)
        st.line_chart(chart)
        model = future["model"].iloc[0] if not future.empty else ""
        st.caption(f"Monthly adverts mentioning the skill, with a 12-month forecast ({model}) and 95% interval.")
        st.warning("Adverts are grouped by posting date. With only one or two collection snapshots, older months hold "
                   "only the adverts still live on the collection day, so the series rises artificially towards the "
                   "snapshot. Treat forecasts as a method demonstration until weekly snapshots have built up.")
        st.dataframe(metrics[metrics["skill"] == skill], hide_index=True, width="stretch")

with tabs[4]:
    st.subheader("Agreement with official benchmarks")
    v = d["validation"]
    if v.empty:
        st.info("Run run_validation.py to produce validation results.")
    else:
        if v["benchmark_file"].astype(str).str.contains("ILLUSTRATIVE").any():
            st.warning("Validation uses placeholder benchmark values. Add input/benchmark.csv with real survey figures.")
        st.dataframe(v, hide_index=True, width="stretch")
    st.subheader("Data quality: Definition of Done")
    st.dataframe(d["quality_gate"], hide_index=True, width="stretch")

with tabs[5]:
    st.subheader("Risk register")
    st.dataframe(d["risks"], hide_index=True, width="stretch")
    st.subheader("RACI matrix")
    st.dataframe(d["raci"], hide_index=True, width="stretch")
