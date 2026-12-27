"""Zippto Night Owl Margin Audit: compact Streamlit dashboard.

Reads the CSVs written by build_data.py from this folder.
Run:  streamlit run app.py
"""
import math
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

HERE = Path(__file__).parent
CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
BANDS = ["Day", "Night"]
GROUPS = ["control", "free_delivery"]
C_DAY, C_NIGHT, C_POS, C_NEG = "#3B82F6", "#F59E0B", "#22C55E", "#EF4444"
REFUND_MARGIN = 0.22          # goods margin lost on refunded GMV (cost_sheet.json)
STORE_NIGHT_COST = 2300       # INR per night-enabled store per night (cost_sheet.json)

st.set_page_config(page_title="Zippto · Night Owl Audit", page_icon="🌙", layout="wide")


@st.cache_data
def load():
    return (pd.read_csv(HERE / "dashboard_summary.csv"),
            pd.read_csv(HERE / "experiment_weekly.csv"),
            pd.read_csv(HERE / "experiment_summary.csv"),
            pd.read_csv(HERE / "customer_night.csv"),
            pd.read_csv(HERE / "answers.csv"))


dash, weekly, summary, users, answers = load()
lift = weekly[weekly.week != "overall"].assign(week=lambda d: d.week.astype(int)).sort_values("week")
overall = weekly[weekly.week == "overall"].iloc[0]
last_week = lift.iloc[-1]


def metric_row(prefix):
    rows = summary[summary.metric.str.startswith(prefix)]
    if rows.empty:
        st.error(f"experiment_summary.csv has no row starting with '{prefix}'. Re-run build_data.py.")
        st.stop()
    return rows.iloc[0]


var_cm = metric_row("Night variable CM")   # excludes fixed store cost
loaded_cm = metric_row("Night CM per")     # includes allocated store cost
conv = metric_row("Conversion")
freq = metric_row("Frequency")


def inr(x, signed=False):
    sign = "-" if x < 0 else ("+" if signed and x > 0 else "")
    return f"{sign}₹{abs(x):,.2f}"


def show(fig):
    """Full-width chart on both old and new Streamlit versions."""
    try:
        st.plotly_chart(fig, width="stretch")
    except TypeError:
        st.plotly_chart(fig, use_container_width=True)


# ---------- sidebar ----------
st.sidebar.title("🌙 Filters")
cities = st.sidebar.multiselect("City", CITIES, default=CITIES)
bands = st.sidebar.multiselect("Hour band", BANDS, default=BANDS)
weeks = st.sidebar.slider("Week since launch", 1, 8, (1, 8))
groups = st.sidebar.multiselect("Experiment group", GROUPS, default=GROUPS,
                                format_func=lambda g: "Control" if g == "control" else "Free delivery")
st.sidebar.caption("Night = 00:00–03:59 IST. Window: 28 Sep – 22 Nov 2026.")

f = dash[dash.city.isin(cities) & dash.hour_band.isin(bands)
         & dash.week_num.between(*weeks) & dash.experiment_group.isin(groups)]

# ---------- banner: whole-business figures, not affected by sidebar filters ----------
night_all = dash[dash.hour_band == "Night"]
night_orders_all = night_all.orders.sum()
night_cm = night_all.cm_total.sum() / night_orders_all
night_cm_after_ref = (night_all.cm_total.sum() - REFUND_MARGIN * night_all.refund_gmv.sum()) / night_orders_all

# Significance: the run of significant weeks ends at the first non-significant week.
sig_weeks = lift.loc[lift.p_value < 0.05, "week"].tolist()
first_ns = next((int(w) for w in lift.week if w not in sig_weeks), None)
if not sig_weeks:
    sig_text = "not significant in any week"
elif first_ns is None:
    sig_text = "significant in every week"
else:
    sig_text = f"significant through week {first_ns - 1}"

st.title("🌙 Night Owl Margin Audit")
if night_cm < 0:
    st.error(
        f"**Night orders lose {inr(abs(night_cm))} each** (all costs, 8 weeks). "
        f"Free delivery adds {overall.lift_pct:+.2f}% night orders per user, but costs "
        f"**{inr(abs(var_cm['diff']))} per user in variable margin** "
        f"(95% CI {inr(var_cm.ci_low)} to {inr(var_cm.ci_high)}). "
        "The extra orders come from existing night buyers ordering more often. "
        f"Lift is {sig_text}; week {int(last_week.week)} lift is {last_week.lift_pct:+.2f}%."
    )
else:
    st.success(f"**Night orders earn {inr(night_cm)} each.** Margin-positive after store cost.")
st.caption(
    f"Store cost is fixed per store-night (₹{STORE_NIGHT_COST:,}, from the cost sheet) and does not change with the offer. "
    f"Fully loaded CM incl. allocated store cost: {inr(loaded_cm['diff'], signed=True)} per user. "
    f"Headline excludes refunds to match brief Q6; after a {REFUND_MARGIN:.0%} refund reversal, "
    f"night CM is {inr(night_cm_after_ref, signed=True)}."
)

if f.empty:
    st.warning("No data for these filters. Select at least one option in each filter.")
    st.stop()

# ---------- KPIs (all filtered) ----------
orders = int(f.orders.sum())
gmv = f.gmv.sum()
refund = f.refund_gmv.sum()
f_day = f[f.hour_band == "Day"]
f_night = f[f.hour_band == "Night"]


def band_cm(df):
    o = df.orders.sum()
    return df.cm_total.sum() / o if o else float("nan")


day_cm_f = band_cm(f_day)
night_cm_f = band_cm(f_night)

k = st.columns(6)
k[0].metric("Orders", f"{orders:,}")
k[1].metric("Net GMV", f"₹{(gmv - refund) / 1e7:.2f} Cr")
k[2].metric("AOV", f"₹{gmv / orders:,.0f}")
k[3].metric("Day CM / order", inr(day_cm_f, signed=True) if pd.notna(day_cm_f) else "—")
k[4].metric("Night CM / order", inr(night_cm_f, signed=True) if pd.notna(night_cm_f) else "—")
k[5].metric("Refund rate", f"{refund / gmv * 100:.2f}%")
st.caption("All-orders CM is not shown because it averages day profit with night loss. Compare the two bands above.")

tab_ov, tab_exp, tab_dd, tab_ans = st.tabs(["Overview", "Experiment", "Drill-down", "12 answers"])

# ---------- Overview ----------
with tab_ov:
    st.subheader("Contribution margin per order by city and hour band")
    st.caption("Per city, filtered. The all-cities figures are in the banner above.")
    ca = f.groupby(["city", "hour_band"], as_index=False).agg(orders=("orders", "sum"), cm=("cm_total", "sum"))
    ca["cm_po"] = ca.cm / ca.orders
    fig = go.Figure()
    for band, color in [("Day", C_DAY), ("Night", C_NIGHT)]:
        s = ca[ca.hour_band == band].set_index("city").reindex(CITIES).dropna(subset=["cm_po"])
        fig.add_bar(name=band, x=s.index, y=s.cm_po, marker_color=color,
                    text=[inr(v, signed=True) for v in s.cm_po], textposition="outside")
    fig.add_hline(y=0, line_color="#64748B")
    fig.update_layout(barmode="group", height=380, margin=dict(t=10, b=0), yaxis_title="₹ per order")
    show(fig)

    st.subheader("Orders per week")
    wk = f.groupby(["week_num", "hour_band"], as_index=False).orders.sum()
    fig = go.Figure()
    for band, color in [("Day", C_DAY), ("Night", C_NIGHT)]:
        s = wk[wk.hour_band == band]
        fig.add_scatter(name=band, x=s.week_num, y=s.orders, mode="lines+markers", line_color=color)
    fig.update_layout(height=300, margin=dict(t=10, b=0), xaxis=dict(dtick=1, title="Week since launch"),
                      yaxis=dict(rangemode="tozero", title="Orders"))
    show(fig)

# ---------- Experiment ----------
with tab_exp:
    st.subheader("Free delivery vs control, night orders per assigned user")
    c = st.columns(3)
    c[0].metric("Lift in night orders", f"{overall.lift_pct:+.2f}%",
                f"95% CI {overall.lift_ci_low_pct:+.1f}% to {overall.lift_ci_high_pct:+.1f}%")
    c[1].metric("Variable CM per user (excl. store cost)", inr(var_cm["diff"], signed=True),
                f"95% CI {inr(var_cm.ci_low, True)} to {inr(var_cm.ci_high, True)}")
    c[2].metric("Fully loaded CM per user (incl. store cost)", inr(loaded_cm["diff"], signed=True),
                "Store cost is fixed and does not change with the offer")

    fig = go.Figure()
    sig = lift.p_value < 0.05
    fig.add_scatter(x=lift.week, y=lift.lift_pct, mode="markers+lines", line_color=C_POS,
                    error_y=dict(type="data", symmetric=False,
                                 array=lift.lift_ci_high_pct - lift.lift_pct,
                                 arrayminus=lift.lift_pct - lift.lift_ci_low_pct),
                    marker=dict(size=10, color=[C_POS if s_ else "#94A3B8" for s_ in sig]),
                    text=[f"{v:+.1f}%" for v in lift.lift_pct], textposition="top center",
                    hovertemplate="Week %{x}: %{y:+.1f}%<extra></extra>")
    fig.add_hline(y=0, line_dash="dash", line_color="#64748B")
    fig.update_layout(height=360, margin=dict(t=10, b=0),
                      xaxis=dict(dtick=1, title="Week since launch"), yaxis_title="Lift (%)")
    show(fig)
    st.caption("Green = significant at p < 0.05; grey = not significant. Error bars are 95% CIs (Welch t-test).")
    st.info(f"Lift is {sig_text}. Week {int(last_week.week)}: {last_week.lift_pct:+.2f}% "
            f"(p = {last_week.p_value:.2f}).")

    st.subheader("Experiment readout")
    rows = []
    for _, r in summary.iterrows():
        pct = r.metric.startswith("Conversion")
        fmt = (lambda v: f"{v * 100:.1f}%") if pct else (lambda v: f"{v:,.2f}")
        rows.append({"Metric": r.metric, "Control": fmt(r.control), "Free delivery": fmt(r.free_delivery),
                     "Diff": f"{r['diff'] * 100:+.2f} pts" if pct else f"{r['diff']:+,.2f}",
                     "95% CI": f"{r.ci_low * 100:+.2f} to {r.ci_high * 100:+.2f} pts" if pct
                     else f"{r.ci_low:+,.2f} to {r.ci_high:+,.2f}"})
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    st.caption(
        f"Conversion (share of users placing ≥1 night order): {conv['diff'] * 100:+.2f} pts, "
        f"CI {conv.ci_low * 100:+.2f} to {conv.ci_high * 100:+.2f}"
        f"{' (not significant)' if conv.ci_low <= 0 <= conv.ci_high else ''}. "
        f"Frequency among buyers: {freq['diff']:+.2f} orders. "
        "The lift comes mainly from existing night buyers ordering more often."
    )

    # Randomisation check (SRM): exact 50/50 chi-square, df = 1
    n_c = users[users.experiment_group == "control"].customer_id.nunique()
    n_f = users[users.experiment_group == "free_delivery"].customer_id.nunique()
    exp_n = (n_c + n_f) / 2
    chi2 = ((n_c - exp_n) ** 2 + (n_f - exp_n) ** 2) / exp_n
    p_srm = math.erfc(math.sqrt(chi2 / 2))
    st.caption(f"Randomisation check: {n_c:,} control vs {n_f:,} free delivery, "
               f"χ² = {chi2:.2f}, p = {p_srm:.2f} ({'balanced' if p_srm >= 0.05 else 'imbalanced'}).")

# ---------- Drill-down ----------
with tab_dd:
    st.subheader("Filtered rows")
    view = f.assign(aov=(f.gmv / f.orders).round(2), cm_per_order=(f.cm_total / f.orders).round(2),
                    on_time_pct=(f.on_time_orders / f.orders * 100).round(1))
    cols = ["city", "hour_band", "week_num", "experiment_group", "orders", "gmv", "refund_gmv",
            "net_gmv", "aov", "cm_per_order", "on_time_pct"]
    st.dataframe(view[cols], hide_index=True)
    st.download_button("Download filtered rows (CSV)", view[cols].to_csv(index=False).encode(),
                       file_name="night_owl_filtered.csv", mime="text/csv")

# ---------- 12 answers ----------
with tab_ans:
    st.subheader("The 12 business questions, with the query used for each")
    st.dataframe(answers.rename(columns={"n": "#", "question": "Question", "answer": "Answer", "query": "Query"}),
                 hide_index=True)