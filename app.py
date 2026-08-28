"""
Customer Churn Dashboard

Run with:  streamlit run app.py
"""

import json

import numpy as np
import pandas as pd
import streamlit as st
import altair as alt

st.set_page_config(page_title="Churn Analysis", layout="wide")

DATA_FILE = "customer_churn.csv"
REQUIRED_COLUMNS = ["contract_type", "tenure_months", "usage_hours", "churned"]

CHART_HEIGHT = 220
INTERVAL_COLOUR = "#898781"
MIN_SEGMENT_CUSTOMERS = 25


def inline(frame):
    return alt.Data(values=json.loads(frame.to_json(orient="records")))


def show_chart(chart):
    with alt.theme.enable("none"):
        spec = chart.to_dict()

    data = spec.pop("data", None)
    for layer in spec.get("layer", []):
        layer.setdefault("data", data)

    st.vega_lite_chart(spec=spec, width="stretch")


def make_sample_data(n=1200, seed=42):
    rng = np.random.default_rng(seed)

    contract = rng.choice(
        ["Month-to-month", "One year", "Two year"], n, p=[0.55, 0.25, 0.20]
    )
    tenure = np.where(
        contract == "Month-to-month",
        rng.integers(1, 30, n),
        rng.integers(6, 72, n),
    )
    usage = rng.normal(28, 11, n).clip(1, 80).round(1)

    contract_effect = pd.Series(contract).map({
        "Month-to-month": 2.0,
        "One year": 0.5,
        "Two year": 0.0,
    }).to_numpy()

    logit = 0.1 - 0.028 * tenure - 0.055 * usage + contract_effect
    churned = rng.random(n) < 1 / (1 + np.exp(-logit))

    return pd.DataFrame({
        "customer_id": np.arange(1, n + 1),
        "contract_type": contract,
        "tenure_months": tenure,
        "usage_hours": usage,
        "churned": churned.astype(int),
    })


@st.cache_data
def load_data():
    try:
        df = pd.read_csv(DATA_FILE)
        source = DATA_FILE
    except FileNotFoundError:
        df = make_sample_data()
        source = "generated sample data"

    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(
            f"{DATA_FILE} is missing required column(s): {', '.join(missing)}. "
            f"Expected: {', '.join(REQUIRED_COLUMNS)}."
        )

    df["churned"] = df["churned"].astype(int)
    return df, source


def confidence_interval(rate, customers):
    margin = 1.96 * np.sqrt(rate * (1 - rate) / customers)
    return np.clip(rate - margin, 0, 1), np.clip(rate + margin, 0, 1)


try:
    df, source = load_data()
except ValueError as err:
    st.error(str(err))
    st.stop()


st.sidebar.header("Assumptions")
arpu = st.sidebar.number_input(
    "Average revenue per customer (€/month)", 10, 500, 45, step=5
)
retention_cost = st.sidebar.number_input(
    "Cost of a retention offer (€/customer)", 0, 500, 60, step=10
)
success_rate = st.sidebar.slider(
    "Assumed offer success rate", 0.05, 0.60, 0.25, step=0.05
)
st.sidebar.caption(f"Data source: {source}")


st.title("Customer Churn Analysis")

total = len(df)
churned = int(df["churned"].sum())
annual_loss = churned * arpu * 12

c1, c2, c3, c4 = st.columns(4)
c1.metric("Customers", f"{total:,}")
c2.metric("Churned", f"{churned:,}")
c3.metric("Churn rate", f"{churned / total:.1%}")
c4.metric("Annual revenue lost", f"€{annual_loss:,.0f}")

st.divider()


bands = ["0-6m", "7-12m", "13-24m", "25-48m", "49m+"]
df["tenure_band"] = pd.cut(
    df["tenure_months"],
    bins=[0, 6, 12, 24, 48, np.inf],
    labels=bands,
    include_lowest=True,
)

left, right = st.columns(2)

with left:
    st.subheader("Churn rate by contract type")
    by_contract = (
        df.groupby("contract_type")
        .agg(customers=("churned", "size"), churn_rate=("churned", "mean"))
        .reset_index()
        .sort_values("churn_rate", ascending=False)
    )
    by_contract["lo"], by_contract["hi"] = confidence_interval(
        by_contract["churn_rate"], by_contract["customers"]
    )

    base = alt.Chart(inline(by_contract)).encode(
        y=alt.Y("contract_type:N", sort="-x", title=None)
    )
    bars = base.mark_bar(size=24).encode(
        x=alt.X("churn_rate:Q", axis=alt.Axis(format="%"), title="Churn rate"),
        tooltip=[
            alt.Tooltip("contract_type:N", title="Contract"),
            alt.Tooltip("customers:Q", title="Customers"),
            alt.Tooltip("churn_rate:Q", format=".1%", title="Churn rate"),
        ],
    )
    error_bars = base.mark_rule(strokeWidth=2, color=INTERVAL_COLOUR).encode(
        x=alt.X("lo:Q", title="Churn rate"), x2="hi:Q"
    )
    show_chart((bars + error_bars).properties(height=CHART_HEIGHT))

with right:
    st.subheader("Churn rate by tenure")
    by_tenure = (
        df.groupby("tenure_band", observed=True)
        .agg(customers=("churned", "size"), churn_rate=("churned", "mean"))
        .reset_index()
    )
    by_tenure["lo"], by_tenure["hi"] = confidence_interval(
        by_tenure["churn_rate"], by_tenure["customers"]
    )

    base2 = alt.Chart(inline(by_tenure)).encode(
        x=alt.X(
            "tenure_band:N",
            title="Tenure",
            sort=bands,
            axis=alt.Axis(labelAngle=0),
        )
    )
    band = base2.mark_area(opacity=0.25).encode(
        y=alt.Y("lo:Q", axis=alt.Axis(format="%"), title="Churn rate"),
        y2="hi:Q",
    )
    line = base2.mark_line(point=True).encode(
        y=alt.Y("churn_rate:Q", axis=alt.Axis(format="%"), title="Churn rate"),
        tooltip=[
            alt.Tooltip("tenure_band:N", title="Tenure"),
            alt.Tooltip("customers:Q", title="Customers"),
            alt.Tooltip("churn_rate:Q", format=".1%", title="Churn rate"),
        ],
    )
    show_chart((band + line).properties(height=CHART_HEIGHT))


st.divider()
st.subheader("Highest-risk segments")

usage_median = df["usage_hours"].median()
df["usage_band"] = np.where(df["usage_hours"] < usage_median, "Low usage", "High usage")

segments = (
    df.groupby(["contract_type", "tenure_band", "usage_band"], observed=True)
    .agg(customers=("churned", "size"), churn_rate=("churned", "mean"))
    .reset_index()
)

segments = segments[segments["customers"] >= MIN_SEGMENT_CUSTOMERS].copy()
segments["churn_lo"], segments["churn_hi"] = confidence_interval(
    segments["churn_rate"], segments["customers"]
)

segments["revenue_at_risk"] = segments["customers"] * segments["churn_rate"] * arpu * 12
segments["revenue_lo"] = segments["customers"] * segments["churn_lo"] * arpu * 12
segments = segments.sort_values("revenue_lo", ascending=False)

st.caption(
    f"Only segments with at least {MIN_SEGMENT_CUSTOMERS} customers are included. "
    "Eligible segments are ranked by the lower bound of the 95% interval, so a "
    "segment cannot reach the top on a small sample alone."
)

top_segments = segments.head(5)
table = pd.DataFrame({
    "Contract": top_segments["contract_type"],
    "Tenure": top_segments["tenure_band"],
    "Usage": top_segments["usage_band"],
    "Customers": top_segments["customers"].map("{:,}".format),
    "Churn rate (95% CI)": [
        f"{rate:.0%}  ({lo:.0%}–{hi:.0%})"
        for rate, lo, hi in zip(
            top_segments["churn_rate"],
            top_segments["churn_lo"],
            top_segments["churn_hi"],
        )
    ],
    "Revenue at risk": top_segments["revenue_at_risk"].map("€{:,.0f}".format),
})

TABLE_STYLE = """
<style>
.segment-table { width: 100%; border-collapse: collapse; font-size: 0.9rem; }
.segment-table th, .segment-table td {
    padding: 0.45rem 0.6rem;
    border-bottom: 1px solid rgba(128, 128, 128, 0.25);
    text-align: left;
    white-space: nowrap;
}
.segment-table th { font-weight: 600; border-bottom: 2px solid rgba(128, 128, 128, 0.5); }
.segment-table th:nth-child(n+4), .segment-table td:nth-child(n+4) { text-align: right; }
</style>
"""

st.markdown(
    TABLE_STYLE + table.to_html(index=False, classes="segment-table", border=0),
    unsafe_allow_html=True,
)


st.divider()
st.subheader("Recommendation")

if len(segments):
    top = segments.iloc[0]
    targeted = int(top["customers"])
    cost = targeted * retention_cost

    retained = targeted * top["churn_rate"] * success_rate
    protected = retained * arpu * 12
    net = protected - cost

    retained_lo = targeted * top["churn_lo"] * success_rate
    protected_lo = retained_lo * arpu * 12
    net_lo = protected_lo - cost

    st.markdown(
        f"""
**Target segment:** {top['contract_type']} customers, {top['tenure_band']} tenure,
{top['usage_band'].lower()} — {targeted:,} customers churning at
{top['churn_rate']:.0%} (95% interval {top['churn_lo']:.0%}–{top['churn_hi']:.0%}).

This segment accounts for **€{top['revenue_at_risk']:,.0f}** of annual revenue at
risk, or **€{top['revenue_lo']:,.0f}** if the true churn rate sits at the bottom
of that interval.

**Proposed action:** a targeted retention offer to all {targeted:,} customers in
this segment, at a {success_rate:.0%} assumed success rate.
"""
    )

    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"""
**Central estimate**

- Customers retained: **{retained:.0f}**
- Revenue protected: **€{protected:,.0f}**
- Campaign cost: **€{cost:,.0f}**
- **Net benefit: €{net:,.0f}**
""")
    with c2:
        st.markdown(f"""
**Conservative (95% lower bound)**

- Customers retained: **{retained_lo:.0f}**
- Revenue protected: **€{protected_lo:,.0f}**
- Campaign cost: **€{cost:,.0f}**
- **Net benefit: €{net_lo:,.0f}**
""")

    breakeven = cost / (targeted * top["churn_rate"] * arpu * 12)
    breakeven_lo = cost / (targeted * top["churn_lo"] * arpu * 12)
    st.caption(
        f"Break-even offer success rate: {breakeven:.0%} on the central estimate, "
        f"{breakeven_lo:.0%} on the conservative bound. You assumed "
        f"{success_rate:.0%}."
    )

    if net_lo > 0:
        st.success(
            f"The campaign clears its cost across the whole interval, from "
            f"€{net_lo:,.0f} to €{net:,.0f}. The case does not depend on having "
            f"measured this segment's churn rate precisely."
        )
    elif net > 0:
        st.warning(
            f"Positive on the central estimate (€{net:,.0f}) but negative at the "
            f"bottom of the interval (€{net_lo:,.0f}), so the result is not robust "
            f"to sampling error alone. Gather more data on this segment, or "
            f"negotiate the offer cost down until the lower bound also clears."
        )
    else:
        st.warning(
            "At these assumptions the campaign does not pay for itself even on the "
            "central estimate. Either the offer needs to cost less, or it should be "
            "aimed at a narrower, higher-risk group."
        )
else:
    st.info("No segments large enough to analyse. Try widening the bands.")

st.caption(
    "Revenue figures come from the assumptions in the sidebar, not billed data. "
    "Annual totals also assume the churn flag covers a 12-month window; if the "
    "export spans longer, they overstate the yearly loss."
)
