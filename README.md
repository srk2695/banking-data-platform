# Banking Data Platform

End-to-end data engineering project on synthetic banking data, built with a medallion architecture (bronze, silver, gold). The same pipeline is implemented twice: in SQL on PostgreSQL, and in PySpark. Fraud rules in SQL are measured against known, planted fraud.

## Architecture
- **Bronze:** raw synthetic customers, accounts and transactions, with deliberate quality issues (nulls, duplicates, negative amounts, inconsistent casing, orphan account IDs)
- **Silver:** cleaned data: duplicates removed, text standardised, types cast. Invalid rows go to `transactions_rejected` with a reason instead of being deleted
- **Gold:** star schema (`dim_customer`, `dim_account`, `fact_transactions`) plus reporting tables (`daily_txn_summary`, `customer_summary`) and `fraud_flags`

## Star schema
![Star schema](docs/star_schema.png)

Reporting amounts are kept per currency (AED, USD, EUR) and never added across currencies.

## Project structure
- `src/generate_data.py`: generates the bronze CSVs (`--plant-fraud` adds known fraud and writes an answer key)
- `src/bronze_to_silver.py`: PySpark silver layer
- `src/silver_to_gold.py`: PySpark gold layer
- `src/run_sql_pipeline.py`: rebuilds the PostgreSQL silver, gold and fraud layers in one transaction and checks the row counts
- `sql/`: the same layers in PostgreSQL SQL (quality checks, silver, gold, fraud rules); `sql/analysis/` holds the threshold test for the amount-spike rule
- `notebooks/bronze_to_silver_pyspark.ipynb`: Colab notebook used to develop and validate the silver logic
- `notebooks/pipeline_check.ipynb`: runs the full pipeline on Colab, then reconciles layers (silver = fact rows, no duplicate keys, no orphans)
- `docs/`: star schema diagram and `fraud_rules.md`

## How to run (PySpark)
Needs Java 17 and Python. Easiest on Google Colab:

```
pip install faker pyspark
python src/generate_data.py
python src/bronze_to_silver.py
python src/silver_to_gold.py
```

Output is written to `data/bronze`, `data/silver` and `data/gold`.

## How to run (PostgreSQL)
1. Run `python src/generate_data.py --plant-fraud`. The flag adds 175 known fraud cases and writes an answer key to `data/truth/fraud_truth.csv`; leave it out for plain data.
2. Load the CSVs from `data/bronze` into schema `bronze` in a database, and the answer key into table `eval.fraud_truth`.
3. Set the login in your terminal (nothing secret is stored in the repo):
   ```
   export PGHOST=localhost PGPORT=5432 PGDATABASE=bank_dw PGUSER=postgres
   read -s PGPASSWORD
   export PGPASSWORD
   ```
4. Run `pip install psycopg2-binary`, then `python src/run_sql_pipeline.py`.

The runner executes `sql/03_silver_layer.sql`, `sql/04_gold_layer.sql` and `sql/05_fraud_rules.sql` in order, inside one transaction: if any step or check fails, nothing changes. It checks that silver rows + rejected rows = unique bronze ids and that gold fact rows = silver rows, then prints the fraud flag counts. It is safe to run twice: the counts stay the same.

## Data quality rules (silver)
- Duplicate IDs removed
- Names, emails and statuses standardised
- Negative amounts and balances flagged, then made positive
- Null amounts and orphan account IDs moved to `transactions_rejected`
- Check: good rows + rejected rows = unique bronze IDs

## Fraud detection
Two SQL rules write suspicious transactions to `gold.fraud_flags`:
- **AMOUNT_SPIKE:** amount more than 20x the account's earlier average
- **VELOCITY:** 3 or more completed transactions in one hour

Natural synthetic data has almost no fraud, so known fraud is planted and each rule is measured against the answer key:

| Rule | Flags | Planted cases caught | False alarms |
|---|---|---|---|
| AMOUNT_SPIKE (20x) | 63 | 15 of 15 spikes | 38 |
| VELOCITY (3 per hour) | 90 | 15 of 15 bursts | 0 |

Thresholds, the multiplier test and limitations are in [docs/fraud_rules.md](docs/fraud_rules.md).

## Cloud mapping
| This project | Production equivalent |
|---|---|
| Local CSV / Parquet folders | Data lake (S3, ADLS) with Parquet or Delta |
| PySpark scripts | Databricks jobs, AWS EMR / Glue |
| PostgreSQL | Cloud warehouse (Synapse, Redshift, Snowflake) |
| Airflow (planned) | Managed Airflow, Azure Data Factory |

## Roadmap
Data tests, Airflow orchestration, Power BI dashboard on the gold layer.