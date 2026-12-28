"""Rebuild silver, gold and fraud flags in Postgres, in order, and check the counts.

Usage: python src/run_sql_pipeline.py
Needs PGHOST, PGPORT, PGDATABASE, PGUSER and PGPASSWORD in the environment.
All steps run in ONE transaction: if any step or check fails, nothing changes.
"""
from pathlib import Path

import psycopg2

SQL_DIR = Path(__file__).resolve().parent.parent / "sql"
STEPS = ["03_silver_layer.sql", "04_gold_layer.sql", "05_fraud_rules.sql"]


def connect():
    # Reads the login from the PG* environment variables, so nothing secret is in this file.
    return psycopg2.connect()


def count(cur, query):
    cur.execute(query)
    return cur.fetchone()[0]


def run_file(cur, name):
    sql = (SQL_DIR / name).read_text(encoding="utf-8-sig")
    cur.execute(sql)
    print(f"ran {name}")


def check(ok, message):
    if not ok:
        raise RuntimeError("CHECK FAILED: " + message)
    print("check ok:", message)


def main():
    conn = connect()
    try:
        # "with conn" commits if the block succeeds and rolls back if it raises an error.
        with conn, conn.cursor() as cur:
            for name in STEPS:
                run_file(cur, name)

            bronze_ids = count(cur, "SELECT COUNT(DISTINCT transaction_id) FROM bronze.transactions")
            silver = count(cur, "SELECT COUNT(*) FROM silver.transactions")
            rejected = count(cur, "SELECT COUNT(*) FROM silver.transactions_rejected")
            gold_fact = count(cur, "SELECT COUNT(*) FROM gold.fact_transactions")
            print(f"bronze unique ids {bronze_ids}, silver {silver}, rejected {rejected}, gold fact {gold_fact}")

            check(silver + rejected == bronze_ids, "silver + rejected = unique bronze ids")
            check(gold_fact == silver, "gold fact rows = silver rows")

            cur.execute("SELECT rule_name, COUNT(*) FROM gold.fraud_flags GROUP BY rule_name ORDER BY rule_name")
            for rule, n in cur.fetchall():
                print(f"fraud flags {rule}: {n}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()