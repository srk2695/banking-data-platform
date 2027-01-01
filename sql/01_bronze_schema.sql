-- Bronze layer: raw tables, loaded from the generated CSV files.
-- Everything is TEXT (as delivered) except the money columns.
-- Safe to run more than once.

CREATE SCHEMA IF NOT EXISTS bronze;
CREATE SCHEMA IF NOT EXISTS eval;

CREATE TABLE IF NOT EXISTS bronze.customers (
    customer_id    TEXT,
    first_name     TEXT,
    last_name      TEXT,
    email          TEXT,
    phone          TEXT,
    date_of_birth  TEXT,
    city           TEXT,
    country        TEXT,
    segment        TEXT,
    created_at     TEXT
);

CREATE TABLE IF NOT EXISTS bronze.accounts (
    account_id     TEXT,
    customer_id    TEXT,
    account_type   TEXT,
    currency       TEXT,
    opened_date    TEXT,
    status         TEXT,
    balance        NUMERIC
);

CREATE TABLE IF NOT EXISTS bronze.transactions (
    transaction_id    TEXT,
    account_id        TEXT,
    txn_timestamp     TEXT,
    txn_type          TEXT,
    amount            NUMERIC,
    currency          TEXT,
    merchant_category TEXT,
    channel           TEXT,
    status            TEXT
);

-- Answer key for the planted fraud (used to measure the fraud rules).
CREATE TABLE IF NOT EXISTS eval.fraud_truth (
    transaction_id TEXT,
    account_id     TEXT,
    txn_timestamp  TEXT,
    pattern        TEXT
);