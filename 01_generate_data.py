
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import random
import os

random.seed(50)
np.random.seed(50)


RAW_DIR = r"C:\Users\mshre\procurement dashboard\data\raw"
os.makedirs(RAW_DIR, exist_ok=True)


CATEGORIES = {
    "C001": {"name": "Concrete & Masonry",    "budget": 4_200_000},
    "C002": {"name": "Structural Steel",       "budget": 6_800_000},
    "C003": {"name": "Electrical",             "budget": 3_100_000},
    "C004": {"name": "Mechanical & HVAC",      "budget": 2_900_000},
    "C005": {"name": "Lumber & Framing",       "budget": 2_400_000},
    "C006": {"name": "Safety Equipment",       "budget": 800_000},
    "C007": {"name": "IT & Technology",        "budget": 1_200_000},
    "C008": {"name": "Professional Services",  "budget": 1_600_000},
    "C009": {"name": "Site Equipment Rental",  "budget": 3_500_000},
    "C010": {"name": "Environmental Services", "budget": 700_000},
}

SUPPLIERS = [
    ("S001", "Summit Steel Works",         "C002", "Alberta",        0.91, 0.015),
    ("S002", "Prairie Concrete Co.",        "C001", "Alberta",        0.88, 0.025),
    ("S003", "Northern Electrical Ltd.",    "C003", "British Columbia",0.94, 0.010),
    ("S004", "Apex Mechanical Solutions",   "C004", "Alberta",        0.85, 0.030),
    ("S005", "Rocky Mountain Lumber",       "C005", "British Columbia",0.90, 0.018),
    ("S006", "SafeGuard Equipment Inc.",    "C006", "Alberta",        0.97, 0.005),
    ("S007", "TechBuild Systems",           "C007", "Ontario",        0.89, 0.020),
    ("S008", "Horizon Consulting Group",    "C008", "Alberta",        0.93, 0.008),
    ("S009", "Atlas Equipment Rentals",     "C009", "Alberta",        0.82, 0.035),
    ("S010", "GreenSite Environmental",     "C010", "Alberta",        0.96, 0.006),
    ("S011", "Ironclad Steel Fabricators",  "C002", "Saskatchewan",   0.87, 0.022),
    ("S012", "Western Ready Mix",           "C001", "Alberta",        0.84, 0.028),
    ("S013", "Capital Electrical Services", "C003", "Alberta",        0.91, 0.012),
    ("S014", "Northern HVAC Specialists",   "C004", "Alberta",        0.88, 0.020),
    ("S015", "Timber Pro Supplies",         "C005", "Alberta",        0.86, 0.024),
    ("S016", "ProSafety Direct",            "C006", "Ontario",        0.95, 0.007),
    ("S017", "CloudBuild Technologies",     "C007", "British Columbia",0.90, 0.015),
    ("S018", "Strategic Advisory Partners", "C008", "Alberta",        0.92, 0.009),
    ("S019", "Prairie Equipment Corp.",     "C009", "Saskatchewan",   0.79, 0.040),
    ("S020", "EcoServ Solutions",           "C010", "Alberta",        0.94, 0.007),
]

DISTRICTS = ["Edmonton", "Calgary", "Fort McMurray", "Red Deer", "Lethbridge"]
PROJECTS   = {
    "Edmonton":    ["Copper Hills Arena",   "Riverview Tower",    "West Edmonton Transit Hub"],
    "Calgary":     ["Alpine Corporate Park","Bow River Bridge",   "South Health Campus Ext."],
    "Fort McMurray":["Oilsands Camp A",     "Energy Centre Phase 2"],
    "Red Deer":    ["Central AB Convention","Red Deer Bypass"],
    "Lethbridge":  ["University Expansion", "Lethbridge Civic Centre"],
}
APPROVERS = ["J. MacLeod",  "R. Sandhu",  "A. Kowalski",
             "D. Tremblay", "N. Olusegun", "P. Chen"]

def random_date(start: datetime, end: datetime) -> datetime:
    return start + timedelta(days=random.randint(0, (end - start).days))

#  1.Spend 
cat_rows = [
    {"category_id": k, "category_name": v["name"], "annual_budget_cad": v["budget"]}
    for k, v in CATEGORIES.items()
]
df_cat = pd.DataFrame(cat_rows)
df_cat.to_csv(os.path.join(RAW_DIR, "spend_categories.csv"), index=False)
print(f"[✓] spend_categories.csv  ({len(df_cat)} rows)")

# 2.Suppliers
sup_rows = []
for s in SUPPLIERS:
    s_id, name, cat, province, otd_base, defect_base = s
    sup_rows.append({
        "supplier_id":          s_id,
        "supplier_name":        name,
        "primary_category_id":  cat,
        "province":             province,
        "preferred_supplier":   otd_base >= 0.90,
        "on_time_delivery_rate":round(otd_base + np.random.uniform(-0.03, 0.03), 3),
        "defect_rate":          round(defect_base + np.random.uniform(-0.002, 0.003), 4),
        "payment_terms_days":   random.choice([15, 30, 30, 45, 60]),
        "contract_expiry":      random_date(
                                    datetime(2025, 1, 1),
                                    datetime(2027, 12, 31)
                                ).strftime("%Y-%m-%d"),
    })
df_sup = pd.DataFrame(sup_rows)
df_sup.to_csv(os.path.join(RAW_DIR, "suppliers.csv"), index=False)
print(f"[*] suppliers.csv         ({len(df_sup)} rows)")

# 3.Purchase Orders 
START = datetime(2023, 1, 1)
END   = datetime(2025, 4, 30)

po_rows = []
po_id   = 1000

for _ in range(1_800):
    supplier    = random.choice(SUPPLIERS)
    s_id, s_name, cat_id, *_ = supplier
    otd         = supplier[4]   # on-time delivery base rate
    district    = random.choice(DISTRICTS)
    project     = random.choice(PROJECTS[district])
    issue_date  = random_date(START, END)
    lead_days   = random.randint(7, 60)
    req_date    = issue_date + timedelta(days=lead_days)

    # Actual delivery: some late, some early
    if random.random() < otd:
        actual_date = req_date + timedelta(days=random.randint(-3, 2))
    else:
        actual_date = req_date + timedelta(days=random.randint(3, 25))

    budget_amt  = CATEGORIES[cat_id]["budget"] / 12
    amount      = round(np.random.lognormal(
                      mean  = np.log(budget_amt * 0.04),
                      sigma = 0.6
                  ), 2)
    amount      = max(500, min(amount, budget_amt * 0.35))

    # Price variance (positive = overspend)
    variance_pct = round(np.random.normal(0, 0.05), 4)
    actual_amt   = round(amount * (1 + variance_pct), 2)

    status = "Closed"
    if actual_date > END:
        status = "Open"
    elif actual_date > datetime(2024, 11, 1):
        status = random.choice(["Open", "Closed"])

    po_rows.append({
        "po_number":         f"PO-{po_id}",
        "supplier_id":       s_id,
        "category_id":       cat_id,
        "district":          district,
        "project_name":      project,
        "po_issue_date":     issue_date.strftime("%Y-%m-%d"),
        "required_date":     req_date.strftime("%Y-%m-%d"),
        "actual_delivery_date": actual_date.strftime("%Y-%m-%d"),
        "on_time_flag":      1 if actual_date <= req_date else 0,
        "po_amount_cad":     amount,
        "actual_amount_cad": actual_amt,
        "price_variance_pct":variance_pct,
        "approval_days":     random.randint(1, 10),
        "approved_by":       random.choice(APPROVERS),
        "maverick_spend":    random.random() < 0.07,   # ~7% off-contract
        "status":            status,
    })
    po_id += 1

df_po = pd.DataFrame(po_rows)
df_po.to_csv(os.path.join(RAW_DIR, "purchase_orders.csv"), index=False)
print(f"[✓] purchase_orders.csv   ({len(df_po)} rows)")

# 4.Invoices
inv_rows = []
inv_id   = 5000

for _, po in df_po[df_po["status"] == "Closed"].iterrows():
    delivery = datetime.strptime(po["actual_delivery_date"], "%Y-%m-%d")
    pay_terms = df_sup.loc[
        df_sup["supplier_id"] == po["supplier_id"], "payment_terms_days"
    ].values[0]

    inv_date = delivery + timedelta(days=random.randint(1, 5))
    due_date = inv_date  + timedelta(days=int(pay_terms))

    # ~12% of invoices paid late
    if random.random() < 0.12:
        paid_date = due_date + timedelta(days=random.randint(1, 30))
    else:
        paid_date = due_date - timedelta(days=random.randint(0, 5))

    inv_rows.append({
        "invoice_id":        f"INV-{inv_id}",
        "po_number":         po["po_number"],
        "supplier_id":       po["supplier_id"],
        "invoice_date":      inv_date.strftime("%Y-%m-%d"),
        "due_date":          due_date.strftime("%Y-%m-%d"),
        "paid_date":         paid_date.strftime("%Y-%m-%d"),
        "invoice_amount_cad":po["actual_amount_cad"],
        "payment_status":    "Late" if paid_date > due_date else "On Time",
        "days_to_pay":       (paid_date - inv_date).days,
    })
    inv_id += 1

df_inv = pd.DataFrame(inv_rows)
df_inv.to_csv(os.path.join(RAW_DIR, "invoices.csv"), index=False)
print(f"[✓] invoices.csv          ({len(df_inv)} rows)")

print(f"\n{'─'*50}")
print(f"  Total PO spend (budget):  ${df_po['po_amount_cad'].sum():>14,.2f}")
print(f"  Total PO spend (actual):  ${df_po['actual_amount_cad'].sum():>14,.2f}")
print(f"  Maverick spend POs:        {df_po['maverick_spend'].sum():>5}")
print(f"  On-time delivery rate:     {df_po['on_time_flag'].mean():.1%}")
print(f"  Invoices generated:        {len(df_inv):>5}")
print(f"  Late invoices:             {(df_inv['payment_status']=='Late').sum():>5}")
print(f"{'─'*50}")
print("  Raw data written to data/raw/")
