"""Build analysis tables for the Zippto Night Owl margin audit.

Reads raw files from --data, writes tables to --out:
  dashboard_summary.csv   city x hour_band x week x experiment_group (since launch)
  experiment_weekly.csv   per-week and overall night-order lift with CIs and p-values
  experiment_summary.csv  M4 metrics: conversion, frequency, AOV, margin per user
  customer_night.csv      per-customer city, night order counts & margin
  answers.csv             the 12 business answers with the query used for each
  cleaning_log.json       M1 audit counts and cost-sheet parameters

Run:  python build_data.py --data data --out .
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

LAUNCH = pd.Timestamp("2026-09-28")
LAST_DAY = pd.Timestamp("2026-11-22")
NIGHT_HOURS = range(0, 4)  # 00:00-03:59 IST
CITY_MAP = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
CANONICAL_CITIES = {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}


def load(data: Path):
    cost = json.loads((data / "cost_sheet.json").read_text())
    rider = pd.read_csv(data / "cost_rider_by_hour.csv").set_index("hour")["rider_cost_per_order"]
    stores = pd.read_csv(data / "stores.csv")
    exp = pd.read_csv(data / "experiment_assignment.csv")
    customers = pd.read_csv(data / "customers.csv")
    raw = pd.read_csv(data / "orders.csv", dtype={"created_at": str})
    return cost, rider, stores, exp, customers, raw


def clean(raw: pd.DataFrame, cost: dict, rider: pd.Series, stores: pd.DataFrame, exp: pd.DataFrame):
    log = {"raw_rows": len(raw), "utc_rows": int(raw.created_at.str.endswith("Z").sum())}

    raw = raw.copy()
    log["city_spelling_rows_fixed"] = int((~raw.city.isin(CANONICAL_CITIES)).sum())
    raw["city"] = raw.city.str.strip().str.lower().map(CITY_MAP)
    assert raw.city.notna().all(), "unmapped city spelling"

    # Normalise timestamps to IST. legacy_pos rows end in Z (UTC); app rows are already IST.
    is_utc = raw.created_at.str.endswith("Z")
    naive_ts = pd.to_datetime(raw.created_at.str.replace("Z", "", regex=False).str.replace("T", " "))
    naive_band = np.where(naive_ts.dt.hour.isin(NIGHT_HOURS), "Night", "Day")
    ts = naive_ts.copy()
    ts[is_utc] = ts[is_utc] + pd.Timedelta(hours=5, minutes=30)
    raw["ts"] = ts
    raw["hour"] = raw.ts.dt.hour
    raw["band"] = np.where(raw.hour.isin(NIGHT_HOURS), "Night", "Day")
    log["utc_rows_band_flipped"] = int((is_utc & (naive_band != raw["band"])).sum())

    t = raw[~raw.is_test.astype(bool)].copy()
    log["test_rows_removed"] = int(raw.is_test.astype(bool).sum())
    log["duplicate_rows_removed"] = int(t.duplicated("order_id").sum())
    c = (t.sort_values(["order_id", "ts"])
           .drop_duplicates("order_id", keep="first")
           .copy())
    log["clean_rows"] = len(c)

    # Refund rows carry an "-R" suffix. Link them to the original order.
    c["base_id"] = c.order_id.str.replace(r"-R$", "", regex=True)
    base = c[c.status != "REFUNDED"].set_index("order_id")
    refunds = c[c.status == "REFUNDED"].copy()
    refunds["base_ts"] = refunds.base_id.map(base.ts)
    refunds["band"] = refunds.base_id.map(base.band)
    refunds["city"] = refunds.base_id.map(base.city)
    refunds["hour"] = refunds.base_id.map(base.hour)
    refunds["base_customer"] = refunds.base_id.map(base.customer_id)
    assert refunds.base_ts.notna().all(), "refund without a base order"
    assert (refunds.customer_id == refunds.base_customer).all(), "refund customer mismatch"
    refunds = refunds[refunds.base_ts >= LAUNCH]  # attribute by ORIGINAL order date
    log["refund_rows_since_launch"] = len(refunds)

    delivered = c[c.status == "DELIVERED"].copy()
    delivered = delivered[delivered.ts >= LAUNCH].copy()
    delivered["day"] = delivered.ts.dt.normalize()
    delivered["week_num"] = (delivered.day - LAUNCH).dt.days // 7 + 1
    delivered["net_rev"] = cost["gross_margin_on_goods"] * (delivered.gmv - delivered.discount) + delivered.delivery_fee
    delivered["rider_cost"] = delivered.hour.map(rider)
    delivered["pkg_cost"] = cost["packaging_cost_per_order"]
    delivered["on_time"] = delivered.delivered_minutes <= delivered.promised_minutes

    # Store-night cost: spread the nightly cost of each night-enabled store over that store-night's delivered night orders.
    night_stores = set(stores.loc[stores.night_enabled.astype(bool), "store_id"])
    store_night_cost = cost["night_store_cost_per_store_per_night_inr"]
    nights = delivered[delivered.band == "Night"].copy()
    counts = nights.groupby(["store_id", "day"]).order_id.transform("size")
    delivered["store_cost"] = 0.0
    delivered.loc[nights.index, "store_cost"] = store_night_cost / counts
    total_store_nights = len(night_stores) * ((LAST_DAY - LAUNCH).days + 1)
    total_store_cost = total_store_nights * store_night_cost
    log["night_stores"] = len(night_stores)
    log["night_store_nights"] = total_store_nights
    log["night_store_cost_per_store_night"] = store_night_cost
    log["gross_margin_on_goods"] = cost["gross_margin_on_goods"]
    log["packaging_cost_per_order"] = cost["packaging_cost_per_order"]
    log["store_night_cost_total"] = total_store_cost
    log["store_night_cost_allocated"] = float(delivered.store_cost.sum())
    log["night_orders_at_non_night_stores"] = int((~nights.store_id.isin(night_stores)).sum())
    delivered["cm"] = delivered.net_rev - delivered.rider_cost - delivered.pkg_cost - delivered.store_cost

    grp = exp.set_index("customer_id").experiment_group
    delivered["experiment_group"] = delivered.customer_id.map(grp)
    refunds["experiment_group"] = refunds.customer_id.map(grp)
    log["delivered_without_assignment"] = int(delivered.experiment_group.isna().sum())
    delivered = delivered.dropna(subset=["experiment_group"])
    refunds = refunds.dropna(subset=["experiment_group"])
    refunds["week_num"] = (refunds.base_ts.dt.normalize() - LAUNCH).dt.days // 7 + 1
    return delivered, refunds, c, log


def dashboard(delivered, refunds, gross_margin=0.22):
    keys = ["city", "hour_band", "week_num", "experiment_group"]
    d = delivered.assign(hour_band=delivered.band).groupby(keys).agg(
        orders=("order_id", "size"),
        unique_users=("customer_id", "nunique"),
        gmv=("gmv", "sum"),
        net_rev=("net_rev", "sum"),
        rider_cost=("rider_cost", "sum"),
        pkg_cost=("pkg_cost", "sum"),
        store_cost=("store_cost", "sum"),
        cm_total=("cm", "sum"),
        on_time_orders=("on_time", "sum"),
    )
    r = refunds.rename(columns={"band": "hour_band"}).groupby(
        ["city", "hour_band", "week_num", "experiment_group"]).agg(
        refund_gmv=("gmv", lambda s: -s.sum()), refund_orders=("order_id", "size"))
    out = d.join(r, how="outer").fillna(0).reset_index()
    out["net_gmv"] = out.gmv - out.refund_gmv
    out["cm_per_order"] = out.cm_total / out.orders.replace(0, np.nan)
    # Refund sensitivity columns (G1): headline cm_per_order excludes refunds to match Q6
    out["cm_after_refund_22"] = out.cm_total - gross_margin * out.refund_gmv
    out["cm_after_refund_22_per_order"] = out.cm_after_refund_22 / out.orders.replace(0, np.nan)
    out["cm_after_refund_100"] = out.cm_total - out.refund_gmv
    out["cm_after_refund_100_per_order"] = out.cm_after_refund_100 / out.orders.replace(0, np.nan)
    out["week_num"] = out.week_num.astype(int)
    return out.round(2)

def night_counts(delivered, exp, customers=None):
    n = delivered[delivered.band == "Night"]
    per_user = n.groupby("customer_id").size().rename("night_orders")
    cm_user = n.groupby("customer_id").cm.sum().rename("night_cm")
    var_user = (n.net_rev - n.rider_cost - n.pkg_cost).groupby(n.customer_id).sum().rename("night_var_cm")
    u = exp[["customer_id", "experiment_group"]].set_index("customer_id")
    if customers is not None:
        cmap = customers.assign(
            city=customers.city.str.strip().str.lower().map(CITY_MAP)
        ).set_index("customer_id")["city"]
        u["city"] = u.index.map(cmap)
        assert u["city"].notna().all(), "assigned user missing city"
        u = u.join(per_user).join(cm_user).join(var_user).fillna(0)
    return u.reset_index()


def welch(a, b):
    t = stats.ttest_ind(a, b, equal_var=False)
    diff = a.mean() - b.mean()
    se = np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    return diff, diff - 1.96 * se, diff + 1.96 * se, t.pvalue


def experiment(delivered, exp, customers=None):
    users = night_counts(delivered, exp, customers)
    rows = []
    # Per-week lift on orders per assigned user
    n_cnt = delivered[delivered.band == "Night"].copy()
    weekly_counts = n_cnt.groupby(["customer_id", "week_num"]).size().unstack(fill_value=0)
    grp = users.set_index("customer_id").experiment_group
    for w in list(range(1, 9)) + ["overall"]:
        if w == "overall":
            cnts = users.set_index("customer_id").night_orders
        else:
            cnts = weekly_counts[w].reindex(users.customer_id, fill_value=0).set_axis(users.customer_id)
        treat = cnts[grp == "free_delivery"]
        ctrl = cnts[grp == "control"]
        diff, lo, hi, p = welch(treat, ctrl)
        rows.append({
            "week": w,
            "control_per_user": round(ctrl.mean(), 4),
            "free_per_user": round(treat.mean(), 4),
            "lift_pct": round(diff / ctrl.mean() * 100, 2),
            "lift_ci_low_pct": round(lo / ctrl.mean() * 100, 2),
            "lift_ci_high_pct": round(hi / ctrl.mean() * 100, 2),
            "p_value": float(f"{p:.3g}"),
        })
    weekly = pd.DataFrame(rows)

    # M4 summary: conversion, frequency, AOV, margin per user (night, since launch)
    conv = (users.night_orders > 0).groupby(users.experiment_group).mean()
    d_conv = conv["free_delivery"] - conv["control"]
    se_conv = np.sqrt(
        conv["free_delivery"] * (1 - conv["free_delivery"]) / (users.experiment_group == "free_delivery").sum()
        + conv["control"] * (1 - conv["control"]) / (users.experiment_group == "control").sum()
    )
    n_orders = delivered[delivered.band == "Night"].copy()
    n_orders["experiment_group"] = n_orders.customer_id.map(grp)
    aov_d = welch(n_orders[n_orders.experiment_group == "free_delivery"].gmv,
                  n_orders[n_orders.experiment_group == "control"].gmv)
    cm_t = users[users.experiment_group == "free_delivery"].night_cm
    cm_c = users[users.experiment_group == "control"].night_cm
    cm_d = welch(cm_t, cm_c)
    fr_t = users[(users.experiment_group == "free_delivery") & (users.night_orders > 0)].night_orders
    fr_c = users[(users.experiment_group == "control") & (users.night_orders > 0)].night_orders
    fr_d = welch(fr_t, fr_c)
    summ = pd.DataFrame([
        {"metric": "Conversion (share with >=1 night order)", "control": round(conv["control"], 4),
         "free_delivery": round(conv["free_delivery"], 4), "diff": round(d_conv, 4),
         "ci_low": round(d_conv - 1.96 * se_conv, 4), "ci_high": round(d_conv + 1.96 * se_conv, 4)},
        {"metric": "Frequency (orders per converting user)", "control": round(fr_c.mean(), 3),
         "free_delivery": round(fr_t.mean(), 3), "diff": round(fr_d[0], 3),
         "ci_low": round(fr_d[1], 3), "ci_high": round(fr_d[2], 3)},
        {"metric": "Night AOV (GMV per order, INR)", "control": round(n_orders[n_orders.experiment_group == "control"].gmv.mean(), 2),
         "free_delivery": round(n_orders[n_orders.experiment_group == "free_delivery"].gmv.mean(), 2),
         "diff": round(aov_d[0], 2), "ci_low": round(aov_d[1], 2), "ci_high": round(aov_d[2], 2)},
        {"metric": "Night CM per assigned user (INR)", "control": round(cm_c.mean(), 2),
         "free_delivery": round(cm_t.mean(), 2), "diff": round(cm_d[0], 2),
         "ci_low": round(cm_d[1], 2), "ci_high": round(cm_d[2], 2)},
    ])

    vt = users[users.experiment_group == "free_delivery"].night_var_cm
    vc = users[users.experiment_group == "control"].night_var_cm
    vd = welch(vt, vc)
    summ = pd.concat([summ, pd.DataFrame([{
        "metric": "Night variable CM per assigned user (INR, excl. fixed store cost)",
        "control": round(vc.mean(), 2), "free_delivery": round(vt.mean(), 2),
        "diff": round(vd[0], 2), "ci_low": round(vd[1], 2), "ci_high": round(vd[2], 2),
    }])], ignore_index=True)
    return weekly, summ, users


def answers(c, delivered, refunds, log, exp, users, weekly):
    rows = []
    rows.append(dict(n=1, question="Delivered orders after cleaning (all 16 weeks)",
        answer=f"{int((c.status == 'DELIVERED').sum()):,}",
        query="COUNT(*) WHERE status='DELIVERED' after removing test rows and duplicate order_ids"))
    since = delivered
    gross = since.groupby("city").gmv.sum()
    refd = refunds.groupby("city").gmv.sum().abs().reindex(gross.index).fillna(0)
    net = (gross - refd).sort_values(ascending=False)
    rows.append(dict(n=2, question="Net GMV by city since launch (ranked)",
        answer="; ".join(f"{k} INR {v/1e7:.2f} Cr" for k, v in net.items()),
        query="SUM(gmv) delivered since launch - SUM(|refund gmv|) by original order city, ORDER BY net DESC"))
    nb = since.band.value_counts()
    rows.append(dict(n=3, question="Night share of orders since launch",
        answer=f"{nb.get('Night', 0)/nb.sum()*100:.2f}%",
        query="COUNT(night)/COUNT(*) delivered since launch; night = hour 0-3 IST"))
    g = since.groupby("band").agg(gmv=("gmv", "mean"), on=("on_time", "mean"), cm=("cm", "sum"), n=("order_id", "size"))
    rows.append(dict(n=4, question="Average order value night vs day since launch",
        answer=f"Night INR {g.loc['Night', 'gmv']:.2f}; Day INR {g.loc['Day', 'gmv']:.2f}",
        query="AVG(gmv) GROUP BY band, delivered since launch"))
    rows.append(dict(n=5, question="On-time % night vs day since launch",
        answer=f"Night {g.loc['Night', 'on']*100:.2f}%; Day {g.loc['Day', 'on']*100:.2f}%",
        query="AVG(delivered_minutes <= promised_minutes) GROUP BY band, delivered since launch"))
    cmo = g.cm / g.n
    rows.append(dict(n=6, question="Contribution margin per order night vs day since launch",
        answer=f"Night INR {cmo['Night']:.2f}; Day INR {cmo['Day']:.2f}",
        query="SUM(net_rev - rider - pkg - store_cost) / COUNT(*) GROUP BY band; store_cost = 2300 per night-enabled store per night, spread over that store-night's delivered orders"))
    ncity = since[since.band == "Night"].groupby("city").agg(cm=("cm", "sum"), n=("order_id", "size"))
    ncity["cpo"] = ncity.cm / ncity.n
    worst = ncity.cpo.idxmin()
    rows.append(dict(n=7, question="City with most negative CM per night order",
        answer=f"{worst} (INR {ncity.cpo.min():.2f} per order; " + ", ".join(f"{k} {v:.2f}" for k, v in ncity.cpo.sort_values().items() if k != worst) + ")",
        query="SUM(cm)/COUNT(*) WHERE band='Night' GROUP BY city, ORDER BY cm_per_order ASC"))
    nights_c = since[since.band == "Night"].groupby("customer_id").size()
    rows.append(dict(n=8, question="Night repeat rate (customers with >=1 night order, share with >=2)",
        answer=f"{(nights_c >= 2).mean()*100:.2f}% ({(nights_c >= 2).sum():,} of {len(nights_c):,})",
        query="customers with COUNT(night delivered since launch) >= 1; share with count >= 2"))
    rr = refunds.groupby("band").gmv.sum().abs() / since.groupby("band").gmv.sum() * 100
    rows.append(dict(n=9, question="Refund rate night vs day since launch (refund GMV / GMV)",
        answer=f"Night {rr['Night']:.2f}%; Day {rr['Day']:.2f}%",
        query="SUM(|refund gmv|) / SUM(gmv) GROUP BY original order band, since launch"))
    rows.append(dict(n=10, question="Duplicate order rows removed",
        answer=f"{log['duplicate_rows_removed']:,}",
        query="COUNT(*) - COUNT(DISTINCT order_id) after removing test rows"))
    rows.append(dict(n=11, question="Raw rows with UTC timestamps",
        answer=f"{log['utc_rows']:,} of {log['raw_rows']:,}",
        query="COUNT(*) WHERE created_at LIKE '%Z'"))
    o = weekly[weekly.week == "overall"].iloc[0]
    rows.append(dict(n=12, question="Night orders per assigned user: free delivery vs control, lift",
        answer=f"Free {o.free_per_user:.4f}; Control {o.control_per_user:.4f}; Lift {o.lift_pct:+.2f}% (95% CI {o.lift_ci_low_pct:+.1f}% to {o.lift_ci_high_pct:+.1f}%; p={o.p_value:.1e})",
        query="delivered night orders since launch per assigned user per group; lift = (free - control) / control; Welch t-test"))
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default=".")
    a = ap.parse_args()
    data, out = Path(a.data), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    cost, rider, stores, exp, customers, raw = load(data)
    delivered, refunds, c, log = clean(raw, cost, rider, stores, exp)
    dash = dashboard(delivered, refunds, cost["gross_margin_on_goods"])
    weekly, summ, users = experiment(delivered, exp, customers)
    ans = answers(c, delivered, refunds, log, exp, users, weekly)

    dash.to_csv(out / "dashboard_summary.csv", index=False)
    weekly.to_csv(out / "experiment_weekly.csv", index=False)
    summ.to_csv(out / "experiment_summary.csv", index=False)
    users.to_csv(out / "customer_night.csv", index=False)
    ans.to_csv(out / "answers.csv", index=False)
    (out / "cleaning_log.json").write_text(json.dumps(log, indent=2, default=int))
    print(json.dumps(log, indent=2, default=int))
    print(ans.to_string())
    print(weekly.to_string())
    print(summ.to_string())


if __name__ == "__main__":
    main()
