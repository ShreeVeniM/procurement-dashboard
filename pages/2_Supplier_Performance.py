import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC_DIR = os.path.join(BASE_DIR, "data", "processed")

@st.cache_data
def load_data():
    fact_po = pd.read_csv(os.path.join(PROC_DIR, "fact_purchase_orders.csv"), parse_dates=["po_issue_date"])
    dim_sup = pd.read_csv(os.path.join(PROC_DIR, "dim_supplier.csv"))
    dim_cat = pd.read_csv(os.path.join(PROC_DIR, "dim_category.csv"))
    return fact_po, dim_sup, dim_cat

fact_po, dim_sup, dim_cat = load_data()

fact_po = fact_po.merge(dim_sup[["supplier_id","supplier_name","supplier_tier","on_time_delivery_rate","defect_rate","province","preferred_supplier"]], on="supplier_id", how="left")
fact_po = fact_po.merge(dim_cat[["category_id","category_name"]], on="category_id", how="left")

# Sidebar
with st.sidebar:
    st.markdown("### Filters")
    years = sorted(fact_po["fiscal_year"].unique())
    sel_years = st.multiselect("Fiscal Year", years, default=years)
    districts = sorted(fact_po["district"].unique())
    sel_districts = st.multiselect("District", districts, default=districts)
    tiers = sorted(dim_sup["supplier_tier"].dropna().unique())
    sel_tiers = st.multiselect("Supplier Tier", tiers, default=tiers)
    st.markdown("---")
    st.caption("Procurement Spend Analytics Dashboard\nShree Veni Muralitharan")

df = fact_po[
    fact_po["fiscal_year"].isin(sel_years) &
    fact_po["district"].isin(sel_districts) &
    fact_po["supplier_tier"].isin(sel_tiers)
]

# Header 
st.title("🏭 Supplier Performance")
st.caption("PCL Constructors Inc. — Corporate Procurement | 2023–2024")
st.markdown("---")

# KPI Cards 
otd_rate      = df["on_time_flag"].mean() * 100
late_count    = (df["on_time_flag"] == 0).sum()
avg_delay     = df[df["delay_days"] > 0]["delay_days"].mean()
strategic     = (dim_sup["supplier_tier"] == "A - Strategic").sum()
at_risk       = (dim_sup["supplier_tier"] == "D - At Risk").sum()
top_supplier  = df.groupby("supplier_name")["actual_amount_cad"].sum().idxmax()
top_pct       = df.groupby("supplier_name")["actual_amount_cad"].sum().max() / df["actual_amount_cad"].sum() * 100

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("On-Time Delivery",   f"{otd_rate:.1f}%",        "Target: 85%")
col2.metric("Late Deliveries",    f"{late_count:,}",         f"Avg {avg_delay:.0f} days late")
col3.metric("Strategic Suppliers",f"{strategic}",            "Tier A")
col4.metric("At-Risk Suppliers",  f"{at_risk}",              "Tier D — needs review")
col5.metric("Top Supplier Spend", f"{top_pct:.1f}%",         top_supplier)

st.markdown("---")

#Scatter - OTD vs Spend
st.subheader("Supplier Performance Map - OTD Rate vs Spend Volume")
st.caption("Bubble size = number of POs. Ideal suppliers: top-right quadrant.")

sup_summary = (
    df.groupby(["supplier_name","supplier_tier","province"])
    .agg(
        total_spend=("actual_amount_cad","sum"),
        po_count=("po_number","count"),
        otd_rate=("on_time_flag","mean"),
        avg_delay=("delay_days","mean")
    )
    .reset_index()
)
sup_summary["otd_pct"] = sup_summary["otd_rate"] * 100

tier_colors = {
    "A - Strategic":  "#1D9E75",
    "B - Preferred":  "#378ADD",
    "C - Developing": "#EF9F27",
    "D - At Risk":    "#E24B4A"
}

fig = px.scatter(
    sup_summary,
    x="total_spend", y="otd_pct",
    size="po_count", color="supplier_tier",
    hover_name="supplier_name",
    hover_data={"total_spend":":.0f", "otd_pct":":.1f", "po_count":True, "province":True},
    color_discrete_map=tier_colors,
    labels={"total_spend":"Total Spend (CAD)", "otd_pct":"On-Time Delivery Rate (%)", "supplier_tier":"Tier"},
    size_max=40
)
fig.add_hline(y=85, line_dash="dash", line_color="gray", annotation_text="85% target", annotation_position="top right")
fig.update_layout(
    height=420, margin=dict(t=10,b=10,l=0,r=0),
    plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
    legend=dict(orientation="h", y=1.08)
)
fig.update_xaxes(tickprefix="$", tickformat=",.0f")
st.plotly_chart(fig, use_container_width=True)

st.markdown("---")

#  Bar - OTD by Supplier 
col_l, col_r = st.columns(2)

with col_l:
    st.subheader("On-Time Delivery Rate by Supplier")
    otd_bar = sup_summary.sort_values("otd_pct")
    colors  = [tier_colors.get(t, "#888") for t in otd_bar["supplier_tier"]]
    fig2 = go.Figure(go.Bar(
        x=otd_bar["otd_pct"], y=otd_bar["supplier_name"],
        orientation="h", marker_color=colors,
        text=otd_bar["otd_pct"].map("{:.1f}%".format), textposition="outside"
    ))
    fig2.add_vline(x=85, line_dash="dash", line_color="gray")
    fig2.update_layout(
        height=500, margin=dict(t=10,b=10,l=0,r=0),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(range=[0,110], ticksuffix="%")
    )
    st.plotly_chart(fig2, use_container_width=True)

with col_r:
    st.subheader("Spend Concentration by Supplier")
    spend_bar = sup_summary.sort_values("total_spend", ascending=False).head(10)
    fig3 = px.bar(
        spend_bar, x="total_spend", y="supplier_name",
        orientation="h", color="supplier_tier",
        color_discrete_map=tier_colors,
        labels={"total_spend":"Total Spend (CAD)", "supplier_name":""}
    )
    fig3.update_layout(
        height=500, margin=dict(t=10,b=10,l=0,r=0),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", y=1.08),
        xaxis=dict(tickprefix="$", tickformat=",.0f")
    )
    st.plotly_chart(fig3, use_container_width=True)

st.markdown("---")

# Supplier Detail Table
st.subheader("Supplier Scorecard")
scorecard = dim_sup.merge(
    df.groupby("supplier_id").agg(
        total_spend=("actual_amount_cad","sum"),
        po_count=("po_number","count"),
        otd_rate=("on_time_flag","mean"),
        avg_delay=("delay_days","mean")
    ).reset_index(),
    on="supplier_id", how="left"
)
scorecard["otd_rate"]  = (scorecard["otd_rate"] * 100).round(1)
scorecard["avg_delay"] = scorecard["avg_delay"].round(1)
scorecard["total_spend"] = scorecard["total_spend"].round(0)

st.dataframe(
    scorecard[[
        "supplier_name","supplier_tier","province",
        "total_spend","po_count","otd_rate","avg_delay",
        "defect_rate","preferred_supplier","contract_expiry"
    ]].sort_values("total_spend", ascending=False).rename(columns={
        "supplier_name":"Supplier", "supplier_tier":"Tier",
        "province":"Province", "total_spend":"Total Spend (CAD)",
        "po_count":"PO Count", "otd_rate":"OTD Rate (%)",
        "avg_delay":"Avg Delay (days)", "defect_rate":"Defect Rate",
        "preferred_supplier":"Preferred", "contract_expiry":"Contract Expiry"
    }),
    use_container_width=True, hide_index=True
)