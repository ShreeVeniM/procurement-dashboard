import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import os
from datetime import timedelta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC_DIR = os.path.join(BASE_DIR, "data", "processed")

@st.cache_data
def load_data():
    fact_po = pd.read_csv(os.path.join(PROC_DIR, "fact_purchase_orders.csv"), parse_dates=["po_issue_date"])
    dim_cat = pd.read_csv(os.path.join(PROC_DIR, "dim_category.csv"))
    return fact_po, dim_cat

fact_po, dim_cat = load_data()
fact_po = fact_po.merge(dim_cat[["category_id","category_name"]], on="category_id", how="left")

# Sidebar
with st.sidebar:
    st.markdown("### Filters")
    districts = sorted(fact_po["district"].unique())
    sel_district = st.selectbox("District", ["All Districts"] + districts)
    categories = sorted(fact_po["category_name"].dropna().unique())
    sel_cat = st.selectbox("Category", ["All Categories"] + list(categories))
    forecast_months = st.slider("Forecast Horizon (months)", min_value=1, max_value=6, value=3)
    st.markdown("---")
    st.caption("Procurement Spend Analytics Dashboard\nShree Veni Muralitharan")

# Filter
df = fact_po.copy()
if sel_district != "All Districts":
    df = df[df["district"] == sel_district]
if sel_cat != "All Categories":
    df = df[df["category_name"] == sel_cat]

#  Header 
st.title("📈 Spend Forecast")
st.caption("PCL Constructors Inc. — Corporate Procurement | 2023–2024")
st.markdown("---")

#  monthly time series
monthly = (
    df.groupby("month_key")["actual_amount_cad"]
    .sum()
    .reset_index()
    .sort_values("month_key")
)
monthly["month_dt"] = pd.to_datetime(monthly["month_key"] + "-01")
monthly = monthly.set_index("month_dt").asfreq("MS")["actual_amount_cad"].fillna(0)

#  Forecast - weighted moving average 
window = min(6, len(monthly))
weights = np.arange(1, window + 1)

forecast_values = []
forecast_dates  = []
history = list(monthly.values)

for i in range(forecast_months):
    last_n = history[-window:]
    w = weights[-len(last_n):]
    next_val = np.average(last_n, weights=w)
# adding slight trend
    trend = (history[-1] - history[-window]) / window if len(history) >= window else 0
    next_val = next_val + trend * 0.3
    next_val = max(0, next_val)
    forecast_values.append(round(next_val, 2))
    history.append(next_val)
    last_date = monthly.index[-1] if i == 0 else forecast_dates[-1]
    forecast_dates.append(last_date + pd.DateOffset(months=1))

# Confidence bands (±12%)
upper = [v * 1.12 for v in forecast_values]
lower = [v * 0.88 for v in forecast_values]

# KPI Cards 
avg_actual    = monthly.mean()
avg_forecast  = np.mean(forecast_values)
pct_change    = (avg_forecast - avg_actual) / avg_actual * 100
total_forecast = sum(forecast_values)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Avg Monthly Spend (Actual)",   f"${avg_actual/1e3:.0f}K")
col2.metric("Avg Monthly Spend (Forecast)", f"${avg_forecast/1e3:.0f}K", f"{pct_change:+.1f}% vs historical")
col3.metric(f"Total Forecast ({forecast_months}mo)",  f"${total_forecast/1e6:.2f}M")
col4.metric("Forecast Method", "Weighted Moving Avg", "With trend adjustment")

st.markdown("---")

#  Forecast Chart 
st.subheader(f"Spend Forecast — Next {forecast_months} Months")
st.caption("Shaded area = ±12% confidence band. Dashed line = forecasted spend.")

fig = go.Figure()

# Confidence band
fig.add_trace(go.Scatter(
    x=forecast_dates + forecast_dates[::-1],
    y=upper + lower[::-1],
    fill="toself", fillcolor="rgba(55,138,221,0.12)",
    line=dict(color="rgba(255,255,255,0)"),
    name="Confidence band", showlegend=True
))

# Historical
fig.add_trace(go.Scatter(
    x=monthly.index, y=monthly.values,
    mode="lines+markers",
    name="Actual spend",
    line=dict(color="#185FA5", width=2.5),
    marker=dict(size=5)
))

# Forecast line
fig.add_trace(go.Scatter(
    x=[monthly.index[-1]] + forecast_dates,
    y=[monthly.values[-1]] + forecast_values,
    mode="lines+markers",
    name="Forecast",
    line=dict(color="#E24B4A", width=2.5, dash="dash"),
    marker=dict(size=7, symbol="diamond")
))

# Divider line
fig.add_vline(
    x=monthly.index[-1].timestamp() * 1000,
    line_dash="dot", line_color="gray",
    annotation_text="Forecast starts",
    annotation_position="top"
)

fig.update_layout(
    height=420, margin=dict(t=30,b=10,l=0,r=0),
    plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
    legend=dict(orientation="h", y=1.08),
    yaxis=dict(tickprefix="$", tickformat=",.0f"),
    hovermode="x unified"
)
st.plotly_chart(fig, use_container_width=True)

st.markdown("---")

# Forecast Table + Category Breakdown
col_l, col_r = st.columns([1, 2])

with col_l:
    st.subheader("Forecast Detail")
    forecast_df = pd.DataFrame({
        "Month":    [d.strftime("%b %Y") for d in forecast_dates],
        "Forecast": [f"${v/1e3:.0f}K" for v in forecast_values],
        "Lower":    [f"${v/1e3:.0f}K" for v in lower],
        "Upper":    [f"${v/1e3:.0f}K" for v in upper],
    })
    st.dataframe(forecast_df, use_container_width=True, hide_index=True)

with col_r:
    st.subheader("Historical Spend by Category")
    cat_monthly = (
        df.groupby(["month_key","category_name"])["actual_amount_cad"]
        .sum().reset_index().sort_values("month_key")
    )
    fig2 = go.Figure()
    for cat in cat_monthly["category_name"].unique():
        cat_data = cat_monthly[cat_monthly["category_name"] == cat]
        fig2.add_trace(go.Scatter(
            x=cat_data["month_key"], y=cat_data["actual_amount_cad"],
            mode="lines", name=cat, stackgroup="one"
        ))
    fig2.update_layout(
        height=320, margin=dict(t=10,b=10,l=0,r=0),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", y=1.08, font=dict(size=10)),
        yaxis=dict(tickprefix="$", tickformat=",.0f"),
        xaxis=dict(tickangle=45, tickfont=dict(size=9))
    )
    st.plotly_chart(fig2, use_container_width=True)

st.markdown("---")

#  method i used
with st.expander("Forecast Methodology"):
    st.markdown("""
    **Weighted Moving Average with Trend Adjustment**

    - Uses the last 6 months of actual spend as the base window
    - Recent months are weighted more heavily than older months
    - A trend component (30% weight) is added to capture directional movement
    - Confidence band of ±12% reflects typical procurement spend volatility
    - Filters for district and category apply to both historical and forecast values

    *This model is designed for short-term operational planning (1–6 months).
    For strategic multi-year forecasting, a full time series model (ARIMA, Prophet) would be applied.*
    """)