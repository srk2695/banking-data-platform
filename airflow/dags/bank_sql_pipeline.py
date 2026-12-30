"""Airflow DAG: check bronze has data, then rebuild silver, gold and fraud flags and run the data tests.

The rebuild itself is src/run_sql_pipeline.py: one transaction, so a failing check rolls everything back.
Airflow adds scheduling, retries and a visible run history around it.
The Postgres login comes from the PG* environment variables of the Airflow container.
"""
from datetime import datetime, timedelta

import psycopg2
from airflow.providers.standard.operators.bash import BashOperator
from airflow.providers.standard.operators.python import PythonOperator
from airflow.sdk import DAG


def check_bronze_has_rows():
    conn = psycopg2.connect()  # reads PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM bronze.transactions")
            rows = cur.fetchone()[0]
    finally:
        conn.close()
    if rows == 0:
        raise ValueError("bronze.transactions is empty: load the bronze data first")
    print(f"bronze.transactions has {rows} rows")


with DAG(
    dag_id="bank_sql_pipeline",
    description="Rebuild silver, gold and fraud flags in Postgres, then run the data tests",
    start_date=datetime(2026, 12, 1),
    schedule="@daily",
    catchup=False,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=1)},
    tags=["banking", "postgres"],
) as dag:
    check_bronze = PythonOperator(
        task_id="check_bronze",
        python_callable=check_bronze_has_rows,
    )

    rebuild_and_test = BashOperator(
        task_id="rebuild_and_test",
        bash_command="python /opt/airflow/project/src/run_sql_pipeline.py",
    )

    check_bronze >> rebuild_and_test