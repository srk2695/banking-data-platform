"""Load the generated CSV files into the bronze tables.

Creates the schemas and tables (sql/01_bronze_schema.sql), empties them,
then bulk-loads each CSV with COPY. Everything runs in ONE transaction:
if any step fails, nothing is changed.

WARNING: this EMPTIES the bronze tables before loading. Point it at a
scratch database (for example bank_ci), never at data you want to keep.

The login comes from the PGHOST, PGPORT, PGDATABASE, PGUSER and
PGPASSWORD environment variables.
"""
import logging
from pathlib import Path

import psycopg2

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("load_bronze")

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_FILE = ROOT / "sql" / "01_bronze_schema.sql"

# (table, csv file, required). The fraud answer key only exists after
# generate_data.py --plant-fraud, so it is optional.
LOADS = [
    ("bronze.customers", ROOT / "data" / "bronze" / "customers.csv", True),
    ("bronze.accounts", ROOT / "data" / "bronze" / "accounts.csv", True),
    ("bronze.transactions", ROOT / "data" / "bronze" / "transactions.csv", True),
    ("eval.fraud_truth", ROOT / "data" / "truth" / "fraud_truth.csv", False),
]


def load_csv(cur, table, path):
    """Empty the table, then COPY the CSV into it."""
    cur.execute(f"TRUNCATE {table}")
    with open(path, encoding="utf-8", newline="") as f:
        columns = f.readline().strip().split(",")   # header line
        cur.copy_expert(
            f"COPY {table} ({', '.join(columns)}) FROM STDIN WITH (FORMAT csv)", f
        )
    cur.execute(f"SELECT COUNT(*) FROM {table}")
    log.info("loaded %s rows into %s", cur.fetchone()[0], table)


def main():
    conn = psycopg2.connect()
    try:
        with conn, conn.cursor() as cur:
            log.info("database: %s", conn.get_dsn_parameters()["dbname"])
            cur.execute(SCHEMA_FILE.read_text(encoding="utf-8-sig"))
            log.info("ran %s", SCHEMA_FILE.name)
            for table, path, required in LOADS:
                if not path.exists():
                    if required:
                        raise FileNotFoundError(path)
                    log.warning("skipped %s: %s not found", table, path.name)
                    continue
                load_csv(cur, table, path)
    except Exception:
        log.error("load failed: all changes rolled back")
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()