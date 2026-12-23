
import pandas as pd
from pathlib import Path

DATA_DIR = Path("data/raw")

orders = pd.read_csv(DATA_DIR / "orders.csv")
customers = pd.read_csv(DATA_DIR / "customers.csv")
stores = pd.read_csv(DATA_DIR / "stores.csv")
riders = pd.read_csv(DATA_DIR / "riders.csv")
experiment = pd.read_csv(
    DATA_DIR / "experiment_assignment.csv"
)

def section(title):
    print("\n" + "=" * 65)
    print(title)
    print("=" * 65)


# 1. Raw records and duplicates
section("1. DUPLICATE ANALYSIS")

print("Total raw rows:", len(orders))
print("Exact duplicate rows:", orders.duplicated().sum())
print("Unique order IDs:", orders["order_id"].nunique())
print("Repeated order IDs:",
      orders["order_id"].duplicated().sum())

dedup = orders.drop_duplicates().copy()

repeated = dedup[
    dedup["order_id"].duplicated(keep=False)
]

print("\nRepeated IDs after exact deduplication:")
print(repeated.head(20).to_string(index=False))


# 2. City spelling inconsistencies
section("2. CITY ANALYSIS")

print("Raw city values:")
print(orders["city"].value_counts().to_string())

print("\nCanonical cities from stores:")
print(stores["city"].unique())


# 3. Timestamp analysis
section("3. TIMESTAMP ANALYSIS")

utc_mask = orders["created_at"].str.endswith(
    "Z", na=False
)

print("UTC timestamp rows:", utc_mask.sum())
print("Non-Z timestamp rows:", (~utc_mask).sum())

print("\nSource system distribution:")
print(orders["source_system"].value_counts())

print("\nSource system vs UTC marker:")
print(pd.crosstab(orders["source_system"], utc_mask))

print("\nUTC timestamp samples:")
print(orders.loc[utc_mask, "created_at"].head())

print("\nNon-Z timestamp samples:")
print(orders.loc[~utc_mask, "created_at"].head())


# 4. Order status analysis
section("4. ORDER STATUS ANALYSIS")

print(orders["status"].value_counts())

print("\nMissing delivery times by status:")
print(
    orders.groupby("status")["delivered_minutes"]
    .apply(lambda x: x.isna().sum())
)


# 5. Refund analysis
section("5. REFUND ANALYSIS")

refunds = orders[orders["gmv"] < 0]

print("Negative GMV rows:", len(refunds))
print("Total negative GMV:", refunds["gmv"].sum())

print("\nRefund status distribution:")
print(refunds["status"].value_counts())

print("\nRefund samples:")
print(refunds.head(10).to_string(index=False))

print("\nRefund IDs also found in positive GMV rows:")
positive_ids = set(
    orders.loc[orders["gmv"] > 0, "order_id"]
)

print(refunds["order_id"].isin(positive_ids).sum())


# 6. Test orders
section("6. TEST ORDER ANALYSIS")

print(orders["is_test"].value_counts())

print("\nTest orders by status:")
print(
    orders.loc[orders["is_test"], "status"]
    .value_counts()
)


# 7. Numerical anomalies
section("7. NUMERICAL ANOMALIES")

print("Zero GMV rows:",
      (orders["gmv"] == 0).sum())

print("Negative discounts:",
      (orders["discount"] < 0).sum())

print("Negative delivery fees:",
      (orders["delivery_fee"] < 0).sum())

print("Negative delivery times:",
      (orders["delivered_minutes"] < 0).sum())

print("Non-positive promised minutes:",
      (orders["promised_minutes"] <= 0).sum())

print("Discount exceeds positive GMV:",
      ((orders["gmv"] > 0) &
       (orders["discount"] > orders["gmv"])).sum())


# 8. Referential integrity
section("8. REFERENTIAL INTEGRITY")

print("Invalid customer IDs:",
      (~orders["customer_id"].isin(
          customers["customer_id"]
      )).sum())

print("Invalid store IDs:",
      (~orders["store_id"].isin(
          stores["store_id"]
      )).sum())

print("Invalid rider IDs:",
      (~orders["rider_id"].isin(
          riders["rider_id"]
      )).sum())

print("Orders without experiment assignment:",
      (~orders["customer_id"].isin(
          experiment["customer_id"]
      )).sum())

print("\nDuplicate master table keys:")
print("Customers:", customers["customer_id"].duplicated().sum())
print("Stores:", stores["store_id"].duplicated().sum())
print("Riders:", riders["rider_id"].duplicated().sum())
print("Experiment:", experiment["customer_id"].duplicated().sum())


# 9. Experiment assignment
section("9. EXPERIMENT ASSIGNMENT")

print(experiment["experiment_group"].value_counts())

print("\nAssignment dates:")
print(experiment["assigned_at"].value_counts())


# 10. Night-enabled stores
section("10. NIGHT-ENABLED STORES")

print(stores["night_enabled"].value_counts())

print("\nNight-enabled stores by city:")
print(
    stores[stores["night_enabled"]]
    .groupby("city")["store_id"].count()
)

print("\nDATA QUALITY AUDIT COMPLETED")
