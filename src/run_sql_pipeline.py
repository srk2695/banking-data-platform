"""Rebuild silver, gold and fraud flags in Postgres, in order, and check the counts.

Usage: python src/run_sql_pipeline.py
Needs PGHOST, PGPORT, PGDATABASE, PGUSER and PGPASSWORD in the environment.
All steps run in ONE transaction: if any step or check fails, nothing changes.
"""
import logging
from pathlib import Path

import psycopg2

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger("run_sql_pipeline")

SQL_DIR = Path(__file__).resolve().parent.parent / "sql"
STEPS = ["03_silver_layer.sql", "04_gold_layer.sql", "05_fraud_rules.sql"]
# Each test is a query that counts BAD rows. A test passes when the count is 0.
TESTS = [
    ("dim_customer: customer_id is unique",
     "SELECT COUNT(*) - COUNT(DISTINCT customer_id) FROM gold.dim_customer"),
    ("dim_account: account_id is unique",
     "SELECT COUNT(*) - COUNT(DISTINCT account_id) FROM gold.dim_account"),
    ("fact_transactions: transaction_id is unique",
     "SELECT COUNT(*) - COUNT(DISTINCT transaction_id) FROM gold.fact_transactions"),
    ("fact_transactions: keys, timestamp and amount are not null",
     "SELECT COUNT(*) FROM gold.fact_transactions WHERE txn_key IS NULL OR transaction_id IS NULL "
     "OR account_key IS NULL OR customer_key IS NULL OR txn_timestamp IS NULL OR amount IS NULL"),
    ("fact_transactions: every account_key exists in dim_account",
     "SELECT COUNT(*) FROM gold.fact_transactions f "
     "LEFT JOIN gold.dim_account a ON a.account_key = f.account_key WHERE a.account_key IS NULL"),
    ("fact_transactions: every customer_key exists in dim_customer",
     "SELECT COUNT(*) FROM gold.fact_transactions f "
     "LEFT JOIN gold.dim_customer c ON c.customer_key = f.customer_key WHERE c.customer_key IS NULL"),
    ("fact_transactions: amount is not negative",
     "SELECT COUNT(*) FROM gold.fact_transactions WHERE amount < 0"),
    ("fact_transactions: currency is AED, USD or EUR",
     "SELECT COUNT(*) FROM gold.fact_transactions WHERE currency IS NULL OR currency NOT IN ('AED', 'USD', 'EUR')"),
    ("fraud_flags: every flag points to a real transaction",
     "SELECT COUNT(*) FROM gold.fraud_flags ff "
     "LEFT JOIN gold.fact_transactions f ON f.txn_key = ff.txn_key WHERE f.txn_key IS NULL"),
    ("fraud_rules: every planted AMOUNT_SPIKE transaction is flagged",
     "SELECT COUNT(*) FROM eval.fraud_truth t WHERE t.pattern = 'AMOUNT_SPIKE' "
     "AND NOT EXISTS (SELECT 1 FROM gold.fraud_flags ff "
     "WHERE ff.transaction_id = t.transaction_id AND ff.rule_name = 'AMOUNT_SPIKE')"),
    ("fraud_rules: every planted VELOCITY_BURST account has at least one flag",
     "SELECT COUNT(*) FROM (SELECT account_id FROM eval.fraud_truth "
     "WHERE pattern = 'VELOCITY_BURST' GROUP BY account_id "
     "HAVING COUNT(*) FILTER (WHERE transaction_id IN "
     "(SELECT transaction_id FROM gold.fraud_flags WHERE rule_name = 'VELOCITY')) = 0) missed"),  
]


def connect():
    # Reads the login from the PG* environment variables, so nothing secret is in this file.
    return psycopg2.connect()


def count(cur, query):
    cur.execute(query)
    return cur.fetchone()[0]


def run_file(cur, name):
    sql = (SQL_DIR / name).read_text(encoding="utf-8-sig")
    cur.execute(sql)
    log.info("ran %s", name)


def check(ok, message):
    if not ok:
        raise RuntimeError("CHECK FAILED: " + message)
    log.info("check ok: %s", message)

def run_tests(cur):
    for name, query in TESTS:
        bad = count(cur, query)
        check(bad == 0, f"{name} ({bad} bad rows)")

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
            log.info("bronze unique ids %s, silver %s, rejected %s, gold fact %s",
                     bronze_ids, silver, rejected, gold_fact)
            
            check(silver + rejected == bronze_ids, "silver + rejected = unique bronze ids")
            check(gold_fact == silver, "gold fact rows = silver rows")
            run_tests(cur)

            cur.execute("SELECT rule_name, COUNT(*) FROM gold.fraud_flags GROUP BY rule_name ORDER BY rule_name")
            for rule, n in cur.fetchall():
                log.info("fraud flags %s: %s", rule, n)
    except Exception:
        log.error("pipeline failed: all changes rolled back")
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()