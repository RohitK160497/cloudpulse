"""CloudPulse dashboard: cloud cost intelligence on real FOCUS billing data.

Reads the Parquet files written by scripts/export_marts.py.
Run locally:  streamlit run app/streamlit_app.py
"""
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

DATA = Path(__file__).parent / "data"
REPO = "https://github.com/RohitK160497/cloudpulse"

# Validated categorical palette (fixed order, never cycled).
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
INK, MUTED, RULE = "#17324D", "#5B6770", "#D6D6CC"
ALERT = "#ec4647"

st.set_page_config(page_title="CloudPulse: cloud cost intelligence", layout="wide")


@st.cache_data
def load(name: str) -> pd.DataFrame:
    return pd.read_parquet(DATA / f"{name}.parquet")


daily = load("fct_daily_cost")
alloc = load("fct_cost_allocation")
anom = load("fct_cost_anomalies")
incidents = load("fct_anomaly_incidents")
savings = load("rpt_savings_opportunities")
dq = load("rpt_data_quality")


def money(v: float, decimals: int = 0) -> str:
    sign = "-" if v < 0 else ""
    return f"{sign}${abs(v):,.{decimals}f}"


def style_chart(chart: alt.Chart) -> alt.Chart:
    return (chart.configure_axis(labelColor=MUTED, titleColor=MUTED, gridColor="#ECEBE5",
                                 domainColor=RULE, tickColor=RULE, labelFontSize=12, titleFontSize=12)
                 .configure_legend(labelColor=INK, titleColor=MUTED, orient="top", labelFontSize=12)
                 .configure_view(strokeWidth=0))


# ---------- header ----------
st.title("CloudPulse")
st.markdown(
    "Cloud cost intelligence on **anonymized real billing data** in the FOCUS 1.0 standard: "
    "where the money goes, who owns it, what changed unexpectedly, and where to save. "
    f"September 2024, billed cost. [Code and method on GitHub]({REPO})"
)

with st.sidebar:
    st.header("Filters")
    providers = sorted(daily["provider_name"].unique())
    chosen = st.multiselect("Cloud provider", providers, default=providers,
                            help="AWS and Oracle are real anonymized billing. Microsoft rows are Microsoft's published sample.")
    st.caption("Filters apply to spend and allocation. Anomaly detection has its own selector.")
    st.divider()
    st.caption(
        "Data: [FinOps Foundation FOCUS sample](https://github.com/FinOps-Open-Cost-and-Usage-Spec/FOCUS-Sample-Data), "
        "CC BY 4.0. A 100,000-row sample, so totals are small: the point is the method."
    )

if not chosen:
    st.info("Select at least one cloud provider in the sidebar to see spend.")
    st.stop()

d = daily[daily["provider_name"].isin(chosen)]
a = alloc[alloc["provider_name"].isin(chosen)]
spend = d.loc[d["cost_type"] == "Spend", "billed_cost"].sum()
credits = d.loc[d["cost_type"] == "Credit", "billed_cost"].sum()
unowned = a.loc[a["environment"].isin(["Untagged", "Tagged, no environment"]), "billed_cost"].sum()
aws_total = incidents[(incidents["provider_name"] == "AWS") & (incidents["service_category"] == "All services")]

# ---------- KPIs ----------
k1, k2, k3, k4 = st.columns(4)
k1.metric("Spend", money(spend), help="Billed cost before credits.")
k2.metric("Credits", money(credits),
          help="Promotional credits, kept separate so a credit never hides spend.")
k3.metric("Unowned spend", f"{unowned / spend:.0%}" if spend else "n/a",
          help="Untagged, or tagged without an environment.")
k4.metric("AWS anomalies", f"{len(aws_total)}",
          help=f"{money(aws_total['excess_cost'].sum())} above the rolling 72-hour baseline, total AWS spend.")

tab_spend, tab_owner, tab_anom, tab_save, tab_health = st.tabs(
    ["Spend", "Who owns it", "Anomalies", "Savings", "Data health"])

# ---------- Spend ----------
with tab_spend:
    st.subheader("Daily spend by service")
    s = d[d["cost_type"] == "Spend"].copy()
    top = s.groupby("service_category")["billed_cost"].sum().nlargest(4).index.tolist()
    s["service"] = s["service_category"].where(s["service_category"].isin(top), "Everything else")
    order = top + ["Everything else"]
    by_day = s.groupby(["charge_date", "service"], as_index=False)["billed_cost"].sum()
    bars = alt.Chart(by_day).mark_bar(cornerRadiusTopLeft=2, cornerRadiusTopRight=2,
                                      width={"band": 0.75}).encode(
        x=alt.X("monthdate(charge_date):T", title=None, axis=alt.Axis(format="%b %d", labelAngle=0)),
        y=alt.Y("billed_cost:Q", title="Billed cost (USD)", stack="zero"),
        color=alt.Color("service:N", title=None, sort=order,
                        scale=alt.Scale(domain=order, range=SERIES)),
        order=alt.Order("service_order:Q"),
        tooltip=[alt.Tooltip("monthdate(charge_date):T", title="Date", format="%a %b %d"),
                 alt.Tooltip("service:N", title="Service"),
                 alt.Tooltip("billed_cost:Q", title="Billed cost", format="$,.2f")],
    ).transform_calculate(service_order=f"indexof({order}, datum.service)").properties(height=340)
    st.altair_chart(style_chart(bars), use_container_width=True)

    c1, c2 = st.columns(2)
    with c1:
        share = s.groupby("service", as_index=False)["billed_cost"].sum().sort_values("billed_cost", ascending=False)
        share["Share"] = share["billed_cost"] / share["billed_cost"].sum()
        st.dataframe(share.rename(columns={"service": "Service", "billed_cost": "Billed cost"}),
                     hide_index=True, use_container_width=True,
                     column_config={"Billed cost": st.column_config.NumberColumn(format="dollar"),
                                    "Share": st.column_config.NumberColumn(format="percent")})
    with c2:
        st.markdown(
            "**AWS spend grew about 6× during the month**, from an average of $22 a day in the first week "
            f"to $127 a day in the last. Credits of {money(credits)} are shown separately: netted in, "
            "they would make five days look like negative spending."
        )

# ---------- Who owns it ----------
with tab_owner:
    st.subheader("Spend by environment tag")
    env = a.groupby("environment", as_index=False)["billed_cost"].sum().sort_values("billed_cost", ascending=False)
    env["share"] = env["billed_cost"] / env["billed_cost"].sum()
    env["group"] = env["environment"].map(
        lambda e: "No owner" if e in ("Untagged", "Tagged, no environment") else "Owned")
    env_chart = alt.Chart(env).mark_bar(cornerRadiusTopRight=3, cornerRadiusBottomRight=3, height=26).encode(
        y=alt.Y("environment:N", sort=env["environment"].tolist(), title=None,
                axis=alt.Axis(labelLimit=220)),
        x=alt.X("billed_cost:Q", title="Billed cost (USD)"),
        color=alt.Color("group:N", title=None, scale=alt.Scale(domain=["Owned", "No owner"], range=[SERIES[0], SERIES[1]])),
        tooltip=[alt.Tooltip("environment:N", title="Environment"),
                 alt.Tooltip("billed_cost:Q", title="Billed cost", format="$,.2f"),
                 alt.Tooltip("share:Q", title="Share of spend", format=".1%")],
    )
    labels = env_chart.mark_text(align="left", dx=6, color=INK, fontSize=12).encode(
        text=alt.Text("share:Q", format=".1%"), color=alt.value(INK))
    st.altair_chart(style_chart((env_chart + labels).properties(height=230)), use_container_width=True)

    dev = env.loc[env["environment"] == "dev", "billed_cost"].sum()
    prod = env.loc[env["environment"] == "prod", "billed_cost"].sum()
    if dev and prod:
        st.markdown(f"**Dev costs {dev / prod:.1f}× more than prod** ({money(dev)} vs {money(prod)}).")
    st.subheader("Largest applications")
    apps = (a.groupby(["application", "environment"], as_index=False)["billed_cost"].sum()
              .sort_values("billed_cost", ascending=False).head(10))
    st.dataframe(apps.rename(columns={"application": "Application", "environment": "Environment",
                                      "billed_cost": "Billed cost"}),
                 hide_index=True, use_container_width=True,
                 column_config={"Billed cost": st.column_config.NumberColumn(format="dollar")})
    st.caption("Application and business-unit names are anonymized replacements, not real names.")

# ---------- Anomalies ----------
with tab_anom:
    st.subheader("Hourly cost anomalies")
    st.markdown(
        "Each hour is compared with the previous 72 hours of the same series. It is flagged when it is more than "
        "3 standard deviations **and** at least $1 above that baseline. Tested by planting spikes of known size: "
        "it catches 99.7% of $20 spikes, 77% of $10 spikes and 40% of $5 spikes."
    )
    series = anom[["provider_name", "service_category"]].drop_duplicates()
    c1, c2 = st.columns(2)
    prov = c1.selectbox("Provider", sorted(series["provider_name"].unique()),
                        index=sorted(series["provider_name"].unique()).index("AWS"))
    cats = sorted(series.loc[series["provider_name"] == prov, "service_category"].unique(),
                  key=lambda c: (c != "All services", c))
    cat = c2.selectbox("Service", cats)
    h = anom[(anom["provider_name"] == prov) & (anom["service_category"] == cat)].copy()
    h["upper"] = h["baseline_mean"] + 3 * h["baseline_sd"]
    base = alt.Chart(h).encode(x=alt.X("charge_hour:T", title=None, axis=alt.Axis(format="%b %d", labelAngle=0)))
    band = base.mark_area(color=SERIES[0], opacity=0.12).encode(
        y=alt.Y("baseline_mean:Q", title="Billed cost per hour (USD)"), y2="upper:Q")
    line = base.mark_line(color=INK, strokeWidth=1.2).encode(
        y="billed_cost:Q",
        tooltip=[alt.Tooltip("charge_hour:T", title="Hour", format="%b %d %H:00"),
                 alt.Tooltip("billed_cost:Q", title="Billed cost", format="$,.2f"),
                 alt.Tooltip("baseline_mean:Q", title="Baseline", format="$,.2f")])
    points = base.transform_filter("datum.is_anomaly").mark_point(
        color=ALERT, filled=True, size=70, stroke="white", strokeWidth=1.5).encode(
        y="billed_cost:Q",
        tooltip=[alt.Tooltip("charge_hour:T", title="Anomaly at", format="%b %d %H:00"),
                 alt.Tooltip("billed_cost:Q", title="Billed cost", format="$,.2f"),
                 alt.Tooltip("excess_cost:Q", title="Above baseline", format="$,.2f"),
                 alt.Tooltip("z_score:Q", title="Z-score", format=".1f")])
    st.altair_chart(style_chart((band + line + points).properties(height=320)), use_container_width=True)
    st.caption("Shaded band: baseline to 3 standard deviations above it. Red points: flagged hours.")

    inc = incidents[(incidents["provider_name"] == prov) & (incidents["service_category"] == cat)]
    st.markdown(f"**{len(inc)} incidents**, {money(inc['excess_cost'].sum(), 2)} above baseline")
    st.dataframe(
        inc.sort_values("excess_cost", ascending=False)[
            ["incident_start", "anomalous_hours", "billed_cost", "excess_cost", "peak_z_score"]]
        .rename(columns={"incident_start": "Start", "anomalous_hours": "Hours", "billed_cost": "Billed cost",
                         "excess_cost": "Above baseline", "peak_z_score": "Peak z-score"}),
        hide_index=True, use_container_width=True,
        column_config={"Start": st.column_config.DatetimeColumn(format="MMM D, HH:00"),
                       "Billed cost": st.column_config.NumberColumn(format="dollar"),
                       "Above baseline": st.column_config.NumberColumn(format="dollar")})

# ---------- Savings ----------
with tab_save:
    st.subheader("Savings and action list")
    st.markdown("Every amount is computed from the data. The method says how, so the assumption can be challenged.")
    for _, r in savings.sort_values("priority").iterrows():
        amount = "No estimate" if pd.isna(r["amount_usd"]) else money(r["amount_usd"], 0)
        with st.container(border=True):
            c1, c2 = st.columns([3, 1])
            c1.markdown(f"**{int(r['priority'])}. {r['opportunity']}**")
            c2.markdown(f"<div style='text-align:right'><b>{amount}</b><br>"
                        f"<span style='color:{MUTED};font-size:.85rem'>{r['amount_type']}</span></div>",
                        unsafe_allow_html=True)
            st.caption(r["method"])

# ---------- Data health ----------
with tab_health:
    st.subheader("Data-quality checks")
    st.markdown(
        "13 issues were found before and during modelling. "
        f"[Full list with how each is handled]({REPO}/blob/main/docs/data_issues.md). "
        "The most important: AWS effective cost is zero or rounded on most rows, so **billed cost** is used throughout."
    )
    st.dataframe(dq.rename(columns={"issue_no": "Issue", "check_name": "Check", "rows_affected": "Rows",
                                    "pct_of_rows": "% of rows", "billed_cost_affected": "Billed cost affected"}),
                 hide_index=True, use_container_width=True,
                 column_config={"Billed cost affected": st.column_config.NumberColumn(format="dollar"),
                                "% of rows": st.column_config.NumberColumn(format="%.2f%%")})
    st.caption("Every model is built and tested with dbt: 42 checks, including reconciliations of each mart back to the source.")
