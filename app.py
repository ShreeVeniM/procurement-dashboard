import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import os

st.set_page_config(
    page_title="PCL Procurement Dashboard",
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="expanded"
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROC_DIR = os.path.join(BASE_DIR, "data", "processed")

@st.cache_data
def load_data():
    fact_po  = pd.read_csv(os.path.join(PROC_DIR, "fact_purchase_orders.csv"), parse_dates=["po_issue_date","required_date","actual_delivery_date"])
    fact_inv = pd.read_csv(os.path.join(PROC_DIR, "fact_invoices.csv"),        parse_dates=["invoice_date","due_date","paid_date"])
    dim_sup  = pd.read_csv(os.path.join(PROC_DIR, "dim_supplier.csv"))
    dim_cat  = pd.read_csv(os.path.join(PROC_DIR, "dim_category.csv"))
    return fact_po, fact_inv, dim_sup, dim_cat

fact_po, fact_inv, dim_sup, dim_cat = load_data()

fact_po = fact_po.merge(dim_sup[["supplier_id","supplier_name","supplier_tier"]], on="supplier_id", how="left")
fact_po = fact_po.merge(dim_cat[["category_id","category_name"]], on="category_id", how="left")

# Sidebar filters 
with st.sidebar:
    st.markdown("### 🏗️ PCL Constructors Inc.")
    st.markdown("### Filters")

    years = sorted(fact_po["fiscal_year"].unique())
    sel_years = st.multiselect("Fiscal Year", years, default=years)

    districts = sorted(fact_po["district"].unique())
    sel_districts = st.multiselect("District", districts, default=districts)

    categories = sorted(fact_po["category_name"].dropna().unique())
    sel_cats = st.multiselect("Category", categories, default=categories)

    st.markdown("---")
    st.caption("Procurement Spend Analytics Dashboard\nShree Veni Muralitharan")

df = fact_po[
    fact_po["fiscal_year"].isin(sel_years) &
    fact_po["district"].isin(sel_districts) &
    fact_po["category_name"].isin(sel_cats)
]

#  Page header 
st.title("🏗️ Procurement Spend Analytics")
st.caption("PCL Constructors Inc. — Corporate Procurement | 2023–2024")
st.markdown("---")

#  KPI Cards
total_spend   = df["actual_amount_cad"].sum()
total_budget  = df["po_amount_cad"].sum()
variance      = total_spend - total_budget
otd_rate      = df["on_time_flag"].mean() * 100
maverick_rate = df["maverick_spend"].mean() * 100
avg_approval  = df["approval_days"].mean()

col1, col2, col3, col4, col5 = st.columns(5)

col1.metric("Total Spend",        f"${total_spend/1e6:.2f}M",   f"${variance/1e3:+.0f}K vs budget")
col2.metric("On-Time Delivery",   f"{otd_rate:.1f}%",           "Target: 85%")
col3.metric("Maverick Spend",     f"{maverick_rate:.1f}%",      "Target: <5%")
col4.metric("Avg Approval Cycle", f"{avg_approval:.1f} days",   "Target: <5 days")
col5.metric("Total POs",          f"{len(df):,}",               f"{df['status'].eq('Open').sum()} open")

st.markdown("---")

#  Chart 1 
col_l, col_r = st.columns([3, 2])

with col_l:
    st.subheader("Monthly Spend Trend")
    monthly = (
        df.groupby("month_key")
        .agg(actual=("actual_amount_cad","sum"), budget=("po_amount_cad","sum"))
        .reset_index()
        .sort_values("month_key")
    )
    fig = go.Figure()
    fig.add_bar(x=monthly["month_key"], y=monthly["budget"], name="Budget", marker_color="#B5D4F4")
    fig.add_scatter(x=monthly["month_key"], y=monthly["actual"], name="Actual", line=dict(color="#185FA5", width=2), mode="lines+markers")
    fig.update_layout(margin=dict(t=10,b=10,l=0,r=0), height=300, legend=dict(orientation="h", y=1.1), plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
    fig.update_xaxes(tickangle=45, tickfont=dict(size=10))
    st.plotly_chart(fig, use_container_width=True)

with col_r:
    st.subheader("Spend by Category")
    cat_spend = df.groupby("category_name")["actual_amount_cad"].sum().sort_values(ascending=True)
    fig2 = px.bar(cat_spend, orientation="h", labels={"value":"Spend (CAD)","index":""},
                  color_discrete_sequence=["#378ADD"])
    fig2.update_layout(margin=dict(t=10,b=10,l=0,r=0), height=300, showlegend=False,
                       plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig2, use_container_width=True)

#  Chart 2 
col_l2, col_r2 = st.columns([2, 3])

with col_l2:
    st.subheader("Spend by District")
    dist_spend = df.groupby("district")["actual_amount_cad"].sum().reset_index()
    fig3 = px.pie(dist_spend, values="actual_amount_cad", names="district",
                  color_discrete_sequence=px.colors.sequential.Blues_r, hole=0.4)
    fig3.update_layout(margin=dict(t=10,b=10,l=0,r=0), height=300,
                       paper_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig3, use_container_width=True)

with col_r2:
    st.subheader("PO Status by District")
    dist_status = df.groupby(["district","status"]).size().reset_index(name="count")
    fig4 = px.bar(dist_status, x="district", y="count", color="status",
                  color_discrete_map={"Closed":"#1D9E75","Open":"#378ADD"},
                  barmode="group")
    fig4.update_layout(margin=dict(t=10,b=10,l=0,r=0), height=300,
                       plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                       legend=dict(orientation="h", y=1.1))
    st.plotly_chart(fig4, use_container_width=True)

st.markdown("---")
st.subheader("Purchase Order Detail")
st.dataframe(
    df[["po_number","po_issue_date","supplier_name","category_name","district","po_amount_cad","actual_amount_cad","on_time_flag","status","maverick_spend"]]
    .sort_values("po_issue_date", ascending=False)
    .head(50)
    .rename(columns={
        "po_number":"PO #", "po_issue_date":"Issue Date",
        "supplier_name":"Supplier", "category_name":"Category",
        "district":"District", "po_amount_cad":"Budget (CAD)",
        "actual_amount_cad":"Actual (CAD)", "on_time_flag":"On Time",
        "status":"Status", "maverick_spend":"Maverick"
    }),
    use_container_width=True, hide_index=True
)