import pandas as pd
import json
from pathlib import Path

DATA_DIR = Path("data/raw")

csv_files = [
    "orders.csv",
    "customers.csv",
    "stores.csv",
    "riders.csv",
    "experiment_assignment.csv",
    "cost_rider_by_hour.csv"
]

for file in csv_files:

    df = pd.read_csv(DATA_DIR / file)

    print("\n" + "=" * 60)
    print(f"DATASET: {file}")
    print("=" * 60)

    print(f"Total Rows: {df.shape[0]}")
    print(f"Total Columns: {df.shape[1]}")

    print("\nColumn Names:")
    print(df.columns.tolist())

    print("\nData Types:")
    print(df.dtypes)

    print("\nMissing Values:")
    print(df.isnull().sum())

    print("\nExact Duplicate Rows:")
    print(df.duplicated().sum())

    print("\nFirst 5 Records:")
    print(df.head().to_string())


# Read operational costs
with open(DATA_DIR / "cost_sheet.json") as file:
    costs = json.load(file)

print("\n" + "=" * 60)
print("OPERATIONAL COST SHEET")
print("=" * 60)

print(json.dumps(costs, indent=4))