
import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

st.set_page_config(layout="wide", page_title="Sales Digital Twin — v7")
st.title("Sales Digital Twin — Incremental Bookings (v7)")

df = pd.read_csv("data.csv")
segments = sorted(df["segment"].unique())

seg_select = st.sidebar.multiselect("Select Segment(s)", ["Select All"] + segments, default=segments[:1])
selected_segments = segments if "Select All" in seg_select else (seg_select if seg_select else segments[:1])
df_sel = df[df["segment"].isin(selected_segments)].reset_index(drop=True)

baseline_bookings = df_sel["booking_k"].sum()
baseline_mark = df_sel["marketing"].mean()
baseline_disc = df_sel["discount"].mean()
baseline_deal = df_sel["deal_size"].mean()
baseline_AMs = int(df_sel["has_AM"].sum())
baseline_SEs = 5

# Aggressive sensitivities and baseline win rates
sens = {
 "ENT":{"AM":0.08,"MKT":0.01,"DISC":0.02, "WIN":0.35},
 "PS":{"AM":0.04,"MKT":0.003,"DISC":0.01,"WIN":0.25},
 "COM":{"AM":0.05,"MKT":0.008,"DISC":0.024,"WIN":0.30},
 "Scale":{"AM":0.02,"MKT":0.015,"DISC":0.02,"WIN":0.25}
}

# Weighted sensitivities by segment booking share
tot = df_sel.groupby("segment")["booking_k"].sum()
T = tot.sum() or 1
eff = {"AM":0,"MKT":0,"DISC":0,"WIN":0}
for s in df_sel["segment"].unique():
    w = tot.get(s,0)/T
    spec = sens.get(s, {"AM":0.04,"MKT":0.005,"DISC":0.01,"WIN":0.25})
    for k in eff:
        eff[k] += spec.get(k,0) * w

AM_s, MK_s, DC_s, WR_base = eff["AM"], eff["MKT"], eff["DISC"], eff["WIN"]

# Sidebar grouped sliders
st.sidebar.header("Sales Capacity Levers")
new_AMs = st.sidebar.number_input("Total AMs", 0, 500, baseline_AMs)
new_SEs = st.sidebar.slider("SE Count", 0, 200, baseline_SEs)
prod_change = st.sidebar.slider("AM Productivity Change (%)", -50, 200, 0, help="Percent change in bookings per AM (segment-specific baseline used)")

st.sidebar.header("Commercial & Win-Rate Levers")
new_win = st.sidebar.slider("Competitive Win Rate (%)", 0, 100, int(WR_base*100), help="Higher competitive win rate increases bookings (sensitivity=1.0)")
new_discount = st.sidebar.slider("Discount (%)", 0.0, 80.0, float(baseline_disc))
new_deal = st.sidebar.slider("Avg Deal Size ($K)", 1.0, 5000.0, float(baseline_deal))

st.sidebar.header("Demand Generation Levers")
new_mark = st.sidebar.slider("Marketing per Account ($K)", 0.0, 20000.0, float(baseline_mark))

# Compute segment-wise productivity baseline (bookings per AM)
prod_baselines = {}
for s in df_sel["segment"].unique():
    seg_df = df_sel[df_sel["segment"]==s]
    am_count = int(seg_df["has_AM"].sum()) if "has_AM" in seg_df.columns else 1
    prod_baselines[s] = seg_df["booking_k"].sum() / am_count if am_count>0 else 0

# Impacts
AM_imp = (new_AMs - baseline_AMs) * AM_s * baseline_bookings
MK_imp = (((new_mark / baseline_mark) - 1) if baseline_mark>0 else 0) * MK_s * baseline_bookings
DISC_imp = (new_discount - baseline_disc) * DC_s * baseline_bookings
deal_imp = (((new_deal / baseline_deal) - 1) if baseline_deal>0 else 0) * baseline_bookings
SE_imp = (new_SEs - baseline_SEs) * 0.01 * baseline_bookings
WIN_imp = ((new_win / (WR_base*100)) - 1) * 1.0 * baseline_bookings

# AM productivity applied per-segment weight
# Convert prod_change (%) into bookings uplift based on segment AM productivity
prod_total_imp = 0.0
for s in df_sel["segment"].unique():
    seg_df = df_sel[df_sel["segment"]==s]
    seg_baseline = seg_df["booking_k"].sum()
    seg_am = int(seg_df["has_AM"].sum()) if "has_AM" in seg_df.columns else 1
    seg_prod_baseline = prod_baselines.get(s, 0)
    # percent change uplift on segment bookings (sensitivity 1.0)
    seg_imp = (prod_change/100.0) * seg_baseline
    prod_total_imp += seg_imp

scenario = baseline_bookings + AM_imp + MK_imp + DISC_imp + deal_imp + SE_imp + WIN_imp + prod_total_imp
incremental = scenario - baseline_bookings

# Metrics
c1, c2, c3 = st.columns(3)
c1.metric("Baseline (K USD)", f"{baseline_bookings:,.0f}")
c2.metric("Scenario (K USD)", f"{scenario:,.0f}")
c3.metric("Incremental (K USD)", f"{incremental:,.0f}")

# Small centered chart with value labels
plt.rcParams.update({"font.size":5, "axes.titlesize":5, "axes.labelsize":5, "xtick.labelsize":4, "ytick.labelsize":4})
fig, ax = plt.subplots(figsize=(3,2))
values = [baseline_bookings, scenario, incremental]
labels = ["Baseline", "Scenario", "Incremental"]
bars = ax.bar(labels, values, color=["#6c757d", "#2ca02c", "#1f77b4"])
for i, v in enumerate(values):
    ax.text(i, v + max(v*0.01, 50), f"{v:,.0f}", ha='center', fontsize=5)
ax.set_ylabel("Bookings (K USD)")
ax.set_title("Impact Chart")

colA, colB, colC = st.columns([1,2,1])
with colB:
    st.pyplot(fig, use_container_width=False, width=300)

# Download
out_df = pd.DataFrame({
    "segments": [", ".join(selected_segments)],
    "baseline_k": [baseline_bookings],
    "scenario_k": [scenario],
    "incremental_k": [incremental]
})
st.download_button("Download CSV", out_df.to_csv(index=False).encode(), file_name="v7_results.csv")
