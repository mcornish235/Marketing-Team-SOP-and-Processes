from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from calendar import monthrange
from typing import Optional

import pandas as pd
import streamlit as st

MONEY_PLACES = Decimal("0.01")


def to_decimal(v) -> Decimal:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return Decimal("0.00")
    return Decimal(str(v)).quantize(MONEY_PLACES, rounding=ROUND_HALF_UP)


def calc_remaining_days(today: date, month_start: date, start_date: date, end_date: date) -> int:
    year, month = month_start.year, month_start.month
    month_end = date(year, month, monthrange(year, month)[1])
    active_start = max(today, start_date, month_start)
    active_end = min(end_date, month_end)
    if active_end < active_start:
        return 1
    return max(1, (active_end - active_start).days + 1)


def month_start_from_string(s: str) -> date:
    return datetime.strptime(s, "%Y-%m").date().replace(day=1)


def compute_row(row: pd.Series, month_start: date, today: date) -> pd.Series:
    budgeted = to_decimal(row["Budgeted Ad Spend"])
    prev_adj = to_decimal(row["Previous ADJ Month"])
    prev_actual = to_decimal(row["Previous Month Actual"])
    mtd = to_decimal(row["MTD Spend"])

    roll_remove = (prev_adj - prev_actual).quantize(MONEY_PLACES, rounding=ROUND_HALF_UP)
    total_adjusted = (budgeted + roll_remove).quantize(MONEY_PLACES, rounding=ROUND_HALF_UP)
    remaining = (total_adjusted - mtd).quantize(MONEY_PLACES, rounding=ROUND_HALF_UP)

    start = pd.to_datetime(row["Start"]).date()
    end = pd.to_datetime(row["End"]).date()
    budget_mode = row["Budget Mode"]

    if budget_mode == "lifetime_flighted":
        daily = None
    else:
        remaining_days = calc_remaining_days(today, month_start, start, end)
        daily = (remaining / Decimal(remaining_days)).quantize(MONEY_PLACES, rounding=ROUND_HALF_UP)

    if total_adjusted == Decimal("0.00"):
        variance_pct = Decimal("0.00")
    else:
        variance_pct = ((mtd - total_adjusted) / total_adjusted).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

    if variance_pct > Decimal("0.10"):
        status = "Overspend Risk"
    elif variance_pct < Decimal("-0.10"):
        status = "Underspend Risk"
    elif abs(variance_pct) > Decimal("0.05"):
        status = "At Risk"
    else:
        status = "On Track"

    row["Roll • Remove"] = float(roll_remove)
    row["Total Adj Spend"] = float(total_adjusted)
    row["Remaining Budget"] = float(remaining)
    row["Daily Spend"] = None if daily is None else float(daily)
    row["Pacing Status"] = status
    return row


def default_data() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "Campaign ID": "CAMP-001",
                "Client": "AAPL",
                "Campaign": "Site Retargeting",
                "Platform": "Meta",
                "Tactic": "Display",
                "CSM": "Morgan",
                "Owner": "Alex",
                "Start": "2026-04-01",
                "End": "2026-06-20",
                "Budget Mode": "lifetime_flighted",
                "Budgeted Ad Spend": 135.00,
                "Previous ADJ Month": 135.00,
                "Previous Month Actual": 129.57,
                "MTD Spend": 134.98,
                "Paced": True,
            },
            {
                "Campaign ID": "CAMP-002",
                "Client": "AAPL",
                "Campaign": "May Events - California",
                "Platform": "Google Ads",
                "Tactic": "Search",
                "CSM": "Morgan",
                "Owner": "Alex",
                "Start": "2026-05-01",
                "End": "2026-05-31",
                "Budget Mode": "monthly",
                "Budgeted Ad Spend": 5000.00,
                "Previous ADJ Month": 4800.00,
                "Previous Month Actual": 4500.00,
                "MTD Spend": 1200.00,
                "Paced": False,
            },
        ]
    )


def apply_calcs(df: pd.DataFrame, selected_month: str) -> pd.DataFrame:
    month_start = month_start_from_string(selected_month)
    today = date.today()
    out = df.copy()
    for idx in out.index:
        out.loc[idx] = compute_row(out.loc[idx], month_start=month_start, today=today)
    return out


st.set_page_config(page_title="Agency Budget Pacing Tool", layout="wide")
st.title("Agency Budget Management Tool")
st.caption("Interactive pacing workspace with auto-calculations, role filters, alerts, and export.")

with st.sidebar:
    st.header("Controls")
    month = st.text_input("Month (YYYY-MM)", value=f"{date.today().year}-{date.today().month:02d}")
    csm_filter = st.text_input("Filter by CSM", value="")
    owner_filter = st.text_input("Filter by Owner", value="")

if "campaign_df" not in st.session_state:
    st.session_state.campaign_df = default_data()

uploaded = st.file_uploader("Upload campaign CSV", type=["csv"])
if uploaded is not None:
    st.session_state.campaign_df = pd.read_csv(uploaded)

editable_columns = [
    "Campaign ID",
    "Client",
    "Campaign",
    "Platform",
    "Tactic",
    "CSM",
    "Owner",
    "Start",
    "End",
    "Budget Mode",
    "Budgeted Ad Spend",
    "Previous ADJ Month",
    "Previous Month Actual",
    "MTD Spend",
    "Paced",
]

st.subheader("Campaign Pacing Grid")
editor_df = st.data_editor(
    st.session_state.campaign_df[editable_columns],
    num_rows="dynamic",
    use_container_width=True,
    column_config={
        "Budget Mode": st.column_config.SelectboxColumn(options=["monthly", "lifetime_flighted"]),
        "Paced": st.column_config.CheckboxColumn(),
    },
)

calculated = apply_calcs(editor_df, month)
if csm_filter:
    calculated = calculated[calculated["CSM"].str.contains(csm_filter, case=False, na=False)]
if owner_filter:
    calculated = calculated[calculated["Owner"].str.contains(owner_filter, case=False, na=False)]

st.dataframe(
    calculated,
    use_container_width=True,
)

st.subheader("Portfolio Dashboard")
col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Adjusted Budget", f"${calculated['Total Adj Spend'].sum():,.2f}")
col2.metric("Total MTD Spend", f"${calculated['MTD Spend'].sum():,.2f}")
col3.metric("# At Risk/Overspend", int(calculated[calculated["Pacing Status"].isin(["At Risk", "Overspend Risk", "Underspend Risk"])].shape[0]))
col4.metric("# Paced", int(calculated[calculated["Paced"] == True].shape[0]))

alerts = calculated[calculated["Pacing Status"].isin(["At Risk", "Overspend Risk", "Underspend Risk"])][
    ["Campaign ID", "Campaign", "CSM", "Owner", "Pacing Status", "Remaining Budget", "Daily Spend"]
]
st.subheader("Alerts")
if alerts.empty:
    st.success("No pacing alerts.")
else:
    st.warning("Campaigns needing attention:")
    st.dataframe(alerts, use_container_width=True)

csv_out = calculated.to_csv(index=False).encode("utf-8")
st.download_button("Download current month snapshot CSV", data=csv_out, file_name=f"pacing_snapshot_{month}.csv", mime="text/csv")

st.markdown("---")
st.subheader("Natural Language Query (Prototype)")
query = st.text_input("Ask e.g. 'Show overspend risks for Morgan'")
if query:
    q = query.lower()
    filtered = calculated.copy()
    if "overspend" in q:
        filtered = filtered[filtered["Pacing Status"] == "Overspend Risk"]
    elif "risk" in q:
        filtered = filtered[filtered["Pacing Status"].isin(["At Risk", "Overspend Risk", "Underspend Risk"])]
    if "morgan" in q:
        filtered = filtered[filtered["CSM"].str.lower().eq("morgan")]
    if "alex" in q:
        filtered = filtered[filtered["Owner"].str.lower().eq("alex")]

    st.write(f"Matched {len(filtered)} campaigns")
    st.dataframe(filtered, use_container_width=True)
