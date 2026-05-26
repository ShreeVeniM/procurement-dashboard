import pandas as pd
import numpy as np
from datetime import datetime, date
import os

# Path
BASE        = os.path.join(os.path.dirname(__file__), "..")
RAW_DIR     = r"C:\Users\mshre\procurement dashboard\data\raw"
PROC_DIR    = r"C:\Users\mshre\procurement dashboard\data\processed"
os.makedirs(PROC_DIR, exist_ok=True)


# Load raw tables

print("STEP 1 -> Loading raw data...")

df_po  = pd.read_csv(os.path.join(RAW_DIR, "purchase_orders.csv"),  parse_dates=["po_issue_date","required_date","actual_delivery_date"])
df_sup = pd.read_csv(os.path.join(RAW_DIR, "suppliers.csv"),         parse_dates=["contract_expiry"])
df_cat = pd.read_csv(os.path.join(RAW_DIR, "spend_categories.csv"))
df_inv = pd.read_csv(os.path.join(RAW_DIR, "invoices.csv"),          parse_dates=["invoice_date","due_date","paid_date"])

print(f"  POs: {len(df_po):,}  |  Suppliers: {len(df_sup)}  |  Categories: {len(df_cat)}  |  Invoices: {len(df_inv):,}")


# Validate & cleanse

print("STEP 2 -> Validating and cleansing...")

issues = []

# a. Nulls check
for df, name in [(df_po, "purchase_orders"), (df_sup, "suppliers"), (df_cat, "spend_categories"), (df_inv, "invoices")]:
    null_counts = df.isnull().sum()
    if null_counts.any():
        issues.append(f"  ⚠  Nulls in {name}: {null_counts[null_counts > 0].to_dict()}")

# b. Referential integrity
orphan_po_sup = df_po[~df_po["supplier_id"].isin(df_sup["supplier_id"])]
orphan_po_cat = df_po[~df_po["category_id"].isin(df_cat["category_id"])]
orphan_inv_po = df_inv[~df_inv["po_number"].isin(df_po["po_number"])]

if len(orphan_po_sup): issues.append(f"  X  {len(orphan_po_sup)} POs with unknown supplier_id")
if len(orphan_po_cat): issues.append(f"  X  {len(orphan_po_cat)} POs with unknown category_id")
if len(orphan_inv_po): issues.append(f"  X  {len(orphan_inv_po)} Invoices with no matching PO")

# c. Business rule checks
neg_amounts   = df_po[df_po["po_amount_cad"] <= 0]
future_issues = df_po[df_po["po_issue_date"] > pd.Timestamp(datetime.today())]
if len(neg_amounts):   issues.append(f"  X  {len(neg_amounts)} POs with non-positive amount")
if len(future_issues): issues.append(f"  X  {len(future_issues)} POs with future issue dates")

if issues:
    for i in issues:
        print(i)
else:
    print("   All validation checks passed — no data quality issues found")

# d. Derive on_time_flag from dates (authoritative recalc)
df_po["on_time_flag"] = (df_po["actual_delivery_date"] <= df_po["required_date"]).astype(int)

# e. Normalise text fields
df_po["district"]     = df_po["district"].str.strip().str.title()
df_po["project_name"] = df_po["project_name"].str.strip()
df_sup["supplier_name"] = df_sup["supplier_name"].str.strip()


# calculated columns

print("STEP 3 -> Enriching and deriving columns...")

# Join supplier + category onto POs
df_po = df_po.merge(
    df_sup[["supplier_id","supplier_name","province","preferred_supplier","payment_terms_days"]],
    on="supplier_id", how="left"
).merge(
    df_cat[["category_id","category_name","annual_budget_cad"]],
    on="category_id", how="left"
)

# Fiscal year / quarter (PCL fiscal = calendar year)
df_po["fiscal_year"]    = df_po["po_issue_date"].dt.year
df_po["fiscal_quarter"] = "Q" + df_po["po_issue_date"].dt.quarter.astype(str)
df_po["month_key"]      = df_po["po_issue_date"].dt.to_period("M").astype(str)

# Lead time and delay
df_po["lead_time_days"] = (df_po["actual_delivery_date"] - df_po["po_issue_date"]).dt.days
df_po["delay_days"]     = (df_po["actual_delivery_date"] - df_po["required_date"]).dt.days.clip(lower=0)

# Spend variance in dollars
df_po["spend_variance_cad"] = df_po["actual_amount_cad"] - df_po["po_amount_cad"]

# Savings flag: variance < -2%  →  cost saving
df_po["savings_flag"] = df_po["price_variance_pct"] < -0.02

# Invoice enrichment
df_inv["days_overdue"] = ((df_inv["paid_date"] - df_inv["due_date"]).dt.days).clip(lower=0)
df_inv["fiscal_year"]  = df_inv["invoice_date"].dt.year
df_inv["month_key"]    = df_inv["invoice_date"].dt.to_period("M").astype(str)

print("   Calculated columns added")


#  dimension tables

print("STEP 4 -> Building dimension tables...")

# dim_supplier
dim_supplier = df_sup[[
    "supplier_id","supplier_name","primary_category_id","province",
    "preferred_supplier","on_time_delivery_rate","defect_rate",
    "payment_terms_days","contract_expiry"
]].copy()
dim_supplier["preferred_supplier"] = dim_supplier["preferred_supplier"].astype(bool)
dim_supplier["supplier_tier"] = pd.cut(
    dim_supplier["on_time_delivery_rate"],
    bins=[0, 0.80, 0.88, 0.93, 1.01],
    labels=["D - At Risk", "C - Developing", "B - Preferred", "A - Strategic"]
)
dim_supplier.to_csv(os.path.join(PROC_DIR, "dim_supplier.csv"), index=False)
print(f"  dim_supplier.csv         ({len(dim_supplier)} rows)")

# dim_category
dim_category = df_cat.copy()
dim_category.to_csv(os.path.join(PROC_DIR, "dim_category.csv"), index=False)
print(f"   dim_category.csv         ({len(dim_category)} rows)")

# dim_date — continuous date spine 2023-01-01 to 2024-12-31
date_range = pd.date_range(start="2023-01-01", end="2024-12-31", freq="D")
dim_date = pd.DataFrame({
    "date":          date_range,
    "year":          date_range.year,
    "quarter":       "Q" + date_range.quarter.astype(str),
    "month_num":     date_range.month,
    "month_name":    date_range.strftime("%B"),
    "month_short":   date_range.strftime("%b"),
    "month_key":     date_range.to_period("M").astype(str),
    "week_num":      date_range.isocalendar().week.values,
    "day_of_week":   date_range.strftime("%A"),
    "is_weekday":    (date_range.weekday < 5).astype(int),
    "fiscal_year":   date_range.year,
    "fiscal_quarter":"Q" + date_range.quarter.astype(str),
    "sort_key":      date_range.strftime("%Y%m%d").astype(int),
})
dim_date.to_csv(os.path.join(PROC_DIR, "dim_date.csv"), index=False)
print(f"   dim_date.csv             ({len(dim_date)} rows)")


#  fact tables

print("STEP 5 -> Building fact tables...")

FACT_PO_COLS = [
    "po_number","supplier_id","category_id","district","project_name",
    "po_issue_date","required_date","actual_delivery_date",
    "on_time_flag","delay_days","lead_time_days",
    "po_amount_cad","actual_amount_cad","spend_variance_cad","price_variance_pct",
    "approval_days","approved_by","maverick_spend","savings_flag","status",
    "fiscal_year","fiscal_quarter","month_key",
]
fact_po = df_po[FACT_PO_COLS].copy()
fact_po["maverick_spend"] = fact_po["maverick_spend"].astype(bool)
fact_po["savings_flag"]   = fact_po["savings_flag"].astype(bool)
fact_po.to_csv(os.path.join(PROC_DIR, "fact_purchase_orders.csv"), index=False)
print(f"  fact_purchase_orders.csv ({len(fact_po):,} rows)")

FACT_INV_COLS = [
    "invoice_id","po_number","supplier_id",
    "invoice_date","due_date","paid_date",
    "invoice_amount_cad","payment_status","days_to_pay","days_overdue",
    "fiscal_year","month_key",
]
fact_inv = df_inv[FACT_INV_COLS].copy()
fact_inv.to_csv(os.path.join(PROC_DIR, "fact_invoices.csv"), index=False)
print(f"  fact_invoices.csv        ({len(fact_inv):,} rows)")


#KPI Summary 

print("STEP 6 -> Generating KPI summary...")

total_po_spend_budget = fact_po["po_amount_cad"].sum()
total_po_spend_actual = fact_po["actual_amount_cad"].sum()
on_time_rate          = fact_po["on_time_flag"].mean()
maverick_rate         = fact_po["maverick_spend"].mean()
savings_pct           = (fact_po.loc[fact_po["savings_flag"],"spend_variance_cad"].sum()
                         / total_po_spend_budget) * -1
late_inv_rate         = (fact_inv["payment_status"] == "Late").mean()
avg_approval_days     = fact_po["approval_days"].mean()

top_supplier = (
    fact_po.groupby("supplier_id")["actual_amount_cad"]
    .sum().idxmax()
)
top_supplier_name = dim_supplier.loc[
    dim_supplier["supplier_id"] == top_supplier, "supplier_name"
].values[0]
top_supplier_spend_pct = (
    fact_po.groupby("supplier_id")["actual_amount_cad"].sum()[top_supplier]
    / total_po_spend_actual
)

kpis = pd.DataFrame([{
    "kpi":   "Total PO Spend (Budget)",
    "value": f"${total_po_spend_budget:,.0f}",
    "note":  "Sum of PO amounts at issue"
},{
    "kpi":   "Total PO Spend (Actual)",
    "value": f"${total_po_spend_actual:,.0f}",
    "note":  "Sum of invoiced amounts"
},{
    "kpi":   "Spend Variance",
    "value": f"${total_po_spend_actual - total_po_spend_budget:+,.0f}",
    "note":  "+ = overspend, - = saving"
},{
    "kpi":   "On-Time Delivery Rate",
    "value": f"{on_time_rate:.1%}",
    "note":  "Deliveries meeting required date"
},{
    "kpi":   "Maverick Spend Rate",
    "value": f"{maverick_rate:.1%}",
    "note":  "% POs raised off-contract"
},{
    "kpi":   "Savings Captured",
    "value": f"{savings_pct:.2%} of budget",
    "note":  "From favourable price variances"
},{
    "kpi":   "Late Invoice Rate",
    "value": f"{late_inv_rate:.1%}",
    "note":  "% invoices paid after due date"
},{
    "kpi":   "Avg Approval Cycle",
    "value": f"{avg_approval_days:.1f} days",
    "note":  "PO issue to approval"
},{
    "kpi":   "Top Supplier by Spend",
    "value": top_supplier_name,
    "note":  f"{top_supplier_spend_pct:.1%} of total actual spend"
}])
kpis.to_csv(os.path.join(PROC_DIR, "summary_kpis.csv"), index=False)
print(f"   summary_kpis.csv         ({len(kpis)} KPIs)")


# summary

print(f"\n{'═'*54}")
print("  PROCUREMENT ETL PIPELINE — COMPLETE")
print(f"{'─'*54}")
for _, row in kpis.iterrows():
    print(f"  {row['kpi']:<30}  {row['value']}")
print(f"{'═'*54}")
print("  Processed tables written to data/processed/")
print("  Ready to connect to Power BI Desktop.\n")
