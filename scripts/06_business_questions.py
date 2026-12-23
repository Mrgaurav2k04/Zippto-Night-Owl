
import duckdb
import pandas as pd
from pathlib import Path

# =====================================================
# 1. CONFIGURATION
# =====================================================

ROOT = Path(__file__).resolve().parents[1]

RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
OUTPUT_DIR = ROOT / "outputs"
SQL_DIR = ROOT / "sql"

DB_PATH = PROCESSED_DIR / "zippto.duckdb"

con = duckdb.connect(str(DB_PATH))


# =====================================================
# 2. IMPORT RAW AUDIT TABLES
# =====================================================

con.execute("""
    CREATE OR REPLACE TABLE raw_orders AS

    SELECT *
    FROM read_csv_auto(
        ?,
        all_varchar = true
    )
""", [str(RAW_DIR / "orders.csv")])


con.execute("""
    CREATE OR REPLACE TABLE removed_duplicates AS

    SELECT *
    FROM read_csv_auto(?)
""", [str(OUTPUT_DIR / "removed_duplicates.csv")])

print("Raw audit tables created successfully")


# =====================================================
# 3. READ SQL FILE
# =====================================================

sql_file = SQL_DIR / "business_questions.sql"

sql_text = sql_file.read_text(encoding="utf-8")

queries = [
    query.strip()
    for query in sql_text.split(";")
    if query.strip()
]

assert len(queries) == 12, (
    f"Expected 12 queries, found {len(queries)}"
)


# =====================================================
# 4. QUESTION DESCRIPTIONS
# =====================================================

questions = [
    "Total cleaned delivered orders",
    "Net GMV by city since launch",
    "Night order share since launch",
    "Average order value by hour band",
    "On-time delivery percentage",
    "Contribution margin per order",
    "Lowest-margin night city",
    "Night customer repeat rate",
    "Refund rate by hour band",
    "Duplicate order rows removed",
    "Raw UTC timestamp rows",
    "Night orders per assigned user and lift"
]


# =====================================================
# 5. EXECUTE ALL QUERIES
# =====================================================

results_dir = OUTPUT_DIR / "business_questions"

results_dir.mkdir(parents=True, exist_ok=True)

answer_records = []

report_lines = [
    "# Zippto Night Owl",
    "## Business Questions and SQL Answers",
    ""
]

for i, query in enumerate(queries, start=1):

    question = questions[i - 1]

    print("\n" + "=" * 70)
    print(f"Q{i}: {question}")
    print("=" * 70)

    result = con.execute(query).df()

    print(result.to_string(index=False))

    result.to_csv(
        results_dir / f"Q{i:02d}_result.csv",
        index=False
    )

    # Remove comments for the consolidated query field
    clean_query = "\n".join(
        line
        for line in query.splitlines()
        if not line.strip().startswith("--")
    ).strip()

    answer_records.append({
        "question_number": i,
        "question": question,
        "answer": result.to_json(
            orient="records"
        ),
        "sql_query": clean_query
    })

    report_lines.extend([
        f"### Q{i}: {question}",
        "",
        "**SQL Query:**",
        "",
        "```sql",
        clean_query,
        "```",
        "",
        "**Result:**",
        "",
        "```text",
        result.to_string(index=False),
        "```",
        ""
    ])


# =====================================================
# 6. EXPORT CONSOLIDATED ANSWERS
# =====================================================

answers = pd.DataFrame(answer_records)

answers.to_csv(
    OUTPUT_DIR / "business_answers.csv",
    index=False
)

report_path = OUTPUT_DIR / "business_answers.md"

report_path.write_text(
    "\n".join(report_lines),
    encoding="utf-8"
)

assert len(answers) == 12

con.close()

print("\n" + "=" * 70)
print("ALL 12 BUSINESS QUESTIONS ANSWERED")
print("=" * 70)

print("Consolidated CSV:", OUTPUT_DIR / "business_answers.csv")
print("Markdown report:", report_path)
print("Individual results:", results_dir)
