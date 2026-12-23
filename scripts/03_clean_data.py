
import pandas as pd
import numpy as np
import json
from pathlib import Path

# =====================================================
# 1. CONFIGURATION
# =====================================================

ROOT = Path(__file__).resolve().parents[1]

RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
OUTPUT_DIR = ROOT / "outputs"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

START_DATE = pd.Timestamp("2026-08-03")
LAUNCH_DATE = pd.Timestamp("2026-09-28")
END_DATE = pd.Timestamp("2026-11-23")

audit = []


def log_issue(issue, before, after, action):
    audit.append({
        "issue": issue,
        "before": int(before),
        "after": int(after),
        "action": action
    })


def section(title):
    print("\n" + "=" * 65)
    print(title)
    print("=" * 65)


# =====================================================
# 2. LOAD DATASETS
# =====================================================

section("LOADING DATASETS")

orders = pd.read_csv(RAW_DIR / "orders.csv")
customers = pd.read_csv(RAW_DIR / "customers.csv")
stores = pd.read_csv(RAW_DIR / "stores.csv")
riders = pd.read_csv(RAW_DIR / "riders.csv")

experiment = pd.read_csv(
    RAW_DIR / "experiment_assignment.csv"
)

raw_count = len(orders)

raw_utc_count = int(
    orders["created_at"].str.endswith("Z").sum()
)

raw_city_count = orders["city"].nunique()

print("Raw order rows:", raw_count)
print("Raw UTC rows:", raw_utc_count)


# =====================================================
# 3. REMOVE DUPLICATES
# =====================================================

section("REMOVING DUPLICATES")

exact_mask = orders.duplicated(keep="first")

exact_duplicates = orders.loc[exact_mask].copy()
exact_duplicates["removal_reason"] = "exact_duplicate"

orders = orders.loc[~exact_mask].copy()

exact_count = len(exact_duplicates)

print("Exact duplicates removed:", exact_count)

log_issue(
    "Exact duplicate rows",
    exact_count,
    0,
    "Retained first occurrence"
)

# Identify remaining conflicting duplicate IDs
id_mask = orders.duplicated(
    subset=["order_id"],
    keep="first"
)

id_duplicates = orders.loc[id_mask].copy()
id_duplicates["removal_reason"] = "duplicate_order_id"

# Preserve all conflicting versions for inspection
conflicting_versions = orders.loc[
    orders["order_id"].duplicated(keep=False)
].copy()

conflicting_versions.to_csv(
    OUTPUT_DIR / "conflicting_order_versions.csv",
    index=False
)

orders = orders.loc[~id_mask].copy()

id_duplicate_count = len(id_duplicates)

total_duplicates = exact_count + id_duplicate_count

removed_duplicates = pd.concat(
    [exact_duplicates, id_duplicates],
    ignore_index=True
)

removed_duplicates.to_csv(
    OUTPUT_DIR / "removed_duplicates.csv",
    index=False
)

print("Additional duplicate IDs removed:",
      id_duplicate_count)

print("Total duplicates removed:", total_duplicates)

print("Rows after deduplication:", len(orders))

log_issue(
    "Additional duplicate order IDs",
    id_duplicate_count,
    0,
    "Retained first occurrence in original file order"
)


# =====================================================
# 4. REMOVE TEST ORDERS
# =====================================================

section("REMOVING TEST ORDERS")

test_orders = orders.loc[orders["is_test"]].copy()

test_count = len(test_orders)

test_orders.to_csv(
    OUTPUT_DIR / "removed_test_orders.csv",
    index=False
)

orders = orders.loc[~orders["is_test"]].copy()

print("Test orders removed:", test_count)
print("Remaining rows:", len(orders))

log_issue(
    "Test orders",
    test_count,
    0,
    "Excluded is_test=True"
)


# =====================================================
# 5. STANDARDISE CITY NAMES
# =====================================================

section("STANDARDISING CITY NAMES")

city_map = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad"
}

orders["city_original"] = orders["city"]

orders["city"] = (
    orders["city"]
    .str.strip()
    .str.lower()
    .map(city_map)
)

assert orders["city"].notna().all(), (
    "Unrecognised city labels detected"
)

city_changed = int(
    (orders["city_original"] != orders["city"]).sum()
)

# Validate city against store master
store_city = stores.set_index("store_id")["city"]

expected_city = orders["store_id"].map(store_city)

city_mismatches = int(
    (orders["city"] != expected_city).sum()
)

print("Raw city labels:", raw_city_count)
print("Standardised city labels:",
      orders["city"].nunique())

print("City spelling corrections:", city_changed)
print("Store-city mismatches:", city_mismatches)

assert city_mismatches == 0, (
    "City and store master mismatch"
)

log_issue(
    "Inconsistent city spellings",
    city_changed,
    0,
    "Mapped aliases to canonical city names"
)


# =====================================================
# 6. CONVERT TIMESTAMPS TO IST
# =====================================================

section("NORMALISING TIMESTAMPS")

orders["created_at_original"] = orders["created_at"]

utc_mask = orders["created_at"].str.endswith("Z")

utc_clean_count = int(utc_mask.sum())

assert (
    utc_mask == orders["source_system"].eq("legacy_pos")
).all(), "Unexpected source-system timestamp format"

orders["created_at_ist"] = pd.NaT

# UTC timestamps: convert to IST
orders.loc[utc_mask, "created_at_ist"] = (
    pd.to_datetime(
        orders.loc[utc_mask, "created_at"],
        format="%Y-%m-%dT%H:%M:%SZ",
        utc=True
    )
    .dt.tz_convert("Asia/Kolkata")
    .dt.tz_localize(None)
)

# App timestamps are already in IST
orders.loc[~utc_mask, "created_at_ist"] = (
    pd.to_datetime(
        orders.loc[~utc_mask, "created_at"],
        format="%Y-%m-%d %H:%M:%S"
    )
)

orders["created_at_ist"] = pd.to_datetime(
    orders["created_at_ist"]
)

invalid_timestamps = int(
    orders["created_at_ist"].isna().sum()
)

assert invalid_timestamps == 0, (
    "Invalid timestamps detected"
)

print("UTC rows in raw dataset:", raw_utc_count)
print("UTC rows converted after exclusions:",
      utc_clean_count)

print("Invalid timestamps:", invalid_timestamps)

log_issue(
    "UTC timestamps requiring conversion",
    utc_clean_count,
    0,
    "Converted UTC to Asia/Kolkata"
)


# =====================================================
# 7. SEPARATE REFUNDS AND DELIVERED ORDERS
# =====================================================

section("RECONCILING REFUNDS")

refunds = orders.loc[
    orders["status"].eq("REFUNDED")
].copy()

cancelled = orders.loc[
    orders["status"].eq("CANCELLED")
].copy()

delivered = orders.loc[
    orders["status"].eq("DELIVERED")
].copy()

assert len(orders) == (
    len(refunds) + len(cancelled) + len(delivered)
), "Unexpected order status detected"

assert refunds["gmv"].lt(0).all()
assert delivered["gmv"].gt(0).all()

refund_count = len(refunds)
cancelled_count = len(cancelled)

# Remove refund suffix to obtain original order ID
assert refunds["order_id"].str.endswith("-R").all()

refunds["original_order_id"] = (
    refunds["order_id"]
    .str.replace(r"-R$", "", regex=True)
)

refunds["refund_amount"] = -refunds["gmv"]

refunds["matched"] = (
    refunds["original_order_id"]
    .isin(delivered["order_id"])
)

unmatched_refunds = refunds.loc[
    ~refunds["matched"]
].copy()

unmatched_refunds.to_csv(
    OUTPUT_DIR / "unmatched_refunds.csv",
    index=False
)

print("Refund records:", refund_count)
print("Matched refunds:", refunds["matched"].sum())
print("Unmatched refunds:", len(unmatched_refunds))

assert len(unmatched_refunds) == 0, (
    "Unmatched refunds require investigation"
)

# Aggregate refunds by original order
refund_summary = (
    refunds.groupby("original_order_id")
    ["refund_amount"]
    .sum()
    .reset_index()
    .rename(columns={
        "original_order_id": "order_id"
    })
)

delivered = delivered.merge(
    refund_summary,
    on="order_id",
    how="left",
    validate="one_to_one"
)

delivered["refund_amount"] = (
    delivered["refund_amount"].fillna(0)
)

delivered["net_gmv"] = (
    delivered["gmv"] -
    delivered["refund_amount"]
).round(2)

refunds.to_csv(
    OUTPUT_DIR / "refunds_reconciled.csv",
    index=False
)

assert np.isclose(
    delivered["refund_amount"].sum(),
    refunds["refund_amount"].sum(),
    atol=0.01,
    rtol=0
), "Refund reconciliation totals do not match"

print("Total reconciled refund amount:",
      round(delivered["refund_amount"].sum(), 2))

print("Cancelled orders excluded:", cancelled_count)
print("Delivered orders:", len(delivered))

log_issue(
    "Standalone refund rows",
    refund_count,
    0,
    "Reconciled with original delivered orders"
)

log_issue(
    "Cancelled orders",
    cancelled_count,
    0,
    "Excluded from delivered-order analysis"
)


# =====================================================
# 8. HANDLE MISSING VALUES
# =====================================================

section("HANDLING MISSING VALUES")

missing_promo = int(
    delivered["promo_code"].isna().sum()
)

delivered["promo_code"] = (
    delivered["promo_code"].fillna("NO_PROMO")
)

missing_delivery = int(
    delivered["delivered_minutes"].isna().sum()
)

print("Missing promo codes filled:", missing_promo)
print("Missing delivered minutes:", missing_delivery)

assert missing_delivery == 0

log_issue(
    "Missing promo codes",
    missing_promo,
    0,
    "Replaced missing labels with NO_PROMO"
)

# Flag rather than modify unusual discounts
delivered["discount_exceeds_gmv"] = (
    delivered["discount"] > delivered["gmv"]
)

discount_anomalies = int(
    delivered["discount_exceeds_gmv"].sum()
)

print("Discount exceeds GMV:", discount_anomalies)

delivered.loc[
    delivered["discount_exceeds_gmv"]
].to_csv(
    OUTPUT_DIR / "discount_anomalies.csv",
    index=False
)

log_issue(
    "Discount exceeds GMV",
    discount_anomalies,
    discount_anomalies,
    "Flagged and retained; no documented correction"
)


# =====================================================
# 9. FEATURE ENGINEERING
# =====================================================

section("FEATURE ENGINEERING")

delivered["order_date"] = (
    delivered["created_at_ist"].dt.normalize()
)

delivered["hour"] = (
    delivered["created_at_ist"].dt.hour
)

delivered["is_night"] = (
    delivered["hour"].between(0, 3)
)

delivered["hour_band"] = np.where(
    delivered["is_night"],
    "Night",
    "Day"
)

delivered["since_launch"] = (
    delivered["created_at_ist"] >= LAUNCH_DATE
)

delivered["period"] = np.where(
    delivered["since_launch"],
    "Post-launch",
    "Pre-launch"
)

delivered["week_number"] = (
    (delivered["order_date"] - START_DATE)
    .dt.days // 7 + 1
)

delivered["launch_week"] = (
    (delivered["order_date"] - LAUNCH_DATE)
    .dt.days // 7 + 1
)

delivered["day_of_week"] = (
    delivered["created_at_ist"].dt.day_name()
)

delivered["on_time"] = (
    delivered["delivered_minutes"] <=
    delivered["promised_minutes"]
)

delivered["has_refund"] = (
    delivered["refund_amount"] > 0
)

print("Night and day distribution:")

print(
    delivered["hour_band"].value_counts()
)

print("\nPre-launch and post-launch distribution:")

print(
    delivered["period"].value_counts()
)

print("\nDate range:")

print(delivered["created_at_ist"].min())
print(delivered["created_at_ist"].max())


# =====================================================
# 10. INTEGRATE EXPERIMENT AND STORE DATA
# =====================================================

section("INTEGRATING MASTER DATA")

delivered = delivered.merge(
    experiment[[
        "customer_id",
        "experiment_group",
        "assigned_at"
    ]],
    on="customer_id",
    how="left",
    validate="many_to_one"
)

delivered = delivered.merge(
    stores[[
        "store_id",
        "night_enabled"
    ]],
    on="store_id",
    how="left",
    validate="many_to_one"
)

print("Experiment distribution:")

print(
    delivered["experiment_group"].value_counts()
)


# =====================================================
# 11. FINAL DATA VALIDATION
# =====================================================

section("FINAL DATA VALIDATION")

assert delivered["order_id"].is_unique

assert delivered["status"].eq("DELIVERED").all()

assert not delivered["is_test"].any()

assert delivered["city"].nunique() == 4

assert delivered["created_at_ist"].notna().all()

assert delivered["experiment_group"].notna().all()

assert delivered["night_enabled"].notna().all()

assert delivered["customer_id"].isin(
    customers["customer_id"]
).all()

assert delivered["store_id"].isin(
    stores["store_id"]
).all()

assert delivered["rider_id"].isin(
    riders["rider_id"]
).all()

assert delivered["created_at_ist"].ge(
    START_DATE
).all()

assert delivered["created_at_ist"].lt(
    END_DATE
).all()

assert (
    raw_count
    - total_duplicates
    - test_count
    - refund_count
    - cancelled_count
    == len(delivered)
), "Row reconciliation failed"

print("All validation checks passed.")


# =====================================================
# 12. EXPORT CLEANED DATA
# =====================================================

section("EXPORTING RESULTS")

delivered = delivered.sort_values(
    "created_at_ist"
).reset_index(drop=True)

delivered.to_parquet(
    PROCESSED_DIR / "cleaned_orders.parquet",
    index=False
)

audit_df = pd.DataFrame(audit)

audit_df.to_csv(
    OUTPUT_DIR / "data_quality_report.csv",
    index=False
)

summary = {
    "raw_rows": raw_count,
    "exact_duplicates_removed": exact_count,
    "additional_duplicate_ids_removed": id_duplicate_count,
    "total_duplicates_removed": total_duplicates,
    "raw_utc_rows": raw_utc_count,
    "utc_rows_converted": utc_clean_count,
    "test_orders_removed": test_count,
    "city_spellings_corrected": city_changed,
    "refund_rows_reconciled": refund_count,
    "cancelled_orders_removed": cancelled_count,
    "discount_anomalies_retained": discount_anomalies,
    "cleaned_delivered_orders": len(delivered),
    "post_launch_orders": int(
        delivered["since_launch"].sum()
    ),
    "post_launch_night_orders": int(
        (
            delivered["since_launch"] &
            delivered["is_night"]
        ).sum()
    ),
    "total_gmv": round(
        float(delivered["gmv"].sum()), 2
    ),
    "total_refunds": round(
        float(delivered["refund_amount"].sum()), 2
    ),
    "total_net_gmv": round(
        float(delivered["net_gmv"].sum()), 2
    ),
    "validation_status": "PASSED"
}

with open(
    OUTPUT_DIR / "cleaning_summary.json", "w"
) as file:
    json.dump(summary, file, indent=4)

section("FINAL CLEANING SUMMARY")

print(json.dumps(summary, indent=4))

print("\nDATA QUALITY REPORT")

print(audit_df.to_string(index=False))

print("\nDATA CLEANING COMPLETED SUCCESSFULLY")
