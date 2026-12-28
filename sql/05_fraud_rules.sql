
-- 05_fraud_rules.sql
-- Builds gold.fraud_flags and fills it with suspicious transactions.
-- Safe to re-run: the table is dropped and rebuilt each time.

DROP TABLE IF EXISTS gold.fraud_flags;
CREATE TABLE gold.fraud_flags (
    flag_id        BIGSERIAL PRIMARY KEY,
    txn_key        BIGINT    NOT NULL,
    transaction_id TEXT      NOT NULL,
    account_key    BIGINT    NOT NULL,
    rule_name      TEXT      NOT NULL,
    reason         TEXT,
    flagged_at     TIMESTAMP DEFAULT now()
);

-- Rule 1: amount spike
-- Flag a completed transaction whose amount is more than 20x the average of the
-- same account's earlier completed transactions (needs at least 3 earlier ones).
-- Multiplier 20 chosen by testing 3, 5, 10, 20, 50 against known fraud: see
-- sql/analysis/fraud_threshold_tuning.sql (20x caught 15 of 15 spikes with 38 false alarms).
INSERT INTO gold.fraud_flags (txn_key, transaction_id, account_key, rule_name, reason)
WITH history AS (
    SELECT txn_key, transaction_id, account_key, amount,
           COUNT(*)    OVER w AS prior_txn_count,
           AVG(amount) OVER w AS prior_avg_amount
    FROM gold.fact_transactions
    WHERE status = 'COMPLETED'
    WINDOW w AS (PARTITION BY account_key
                 ORDER BY txn_timestamp, txn_key
                 ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)
)
SELECT txn_key, transaction_id, account_key, 'AMOUNT_SPIKE',
       'amount ' || amount || ' is ' || ROUND(amount / prior_avg_amount, 1)
       || 'x the account average of ' || ROUND(prior_avg_amount, 2)
FROM history
WHERE prior_txn_count >= 3
  AND amount > 20 * prior_avg_amount;

-- Rule 2: velocity
-- Flag a completed transaction when its account has 3 or more completed
-- transactions in the hour up to and including it. Threshold chosen from the
-- test data: normal accounts reach at most 2 in an hour, the planted bursts go higher.
INSERT INTO gold.fraud_flags (txn_key, transaction_id, account_key, rule_name, reason)
WITH recent AS (
    SELECT txn_key, transaction_id, account_key,
           COUNT(*) OVER (PARTITION BY account_key
                          ORDER BY txn_timestamp
                          RANGE BETWEEN INTERVAL '1 hour' PRECEDING AND CURRENT ROW
                         ) AS txns_in_last_hour
    FROM gold.fact_transactions
    WHERE status = 'COMPLETED'
)
SELECT txn_key, transaction_id, account_key, 'VELOCITY',
       txns_in_last_hour || ' completed transactions in the last hour'
FROM recent
WHERE txns_in_last_hour >= 3;
-- Check
SELECT rule_name, COUNT(*) FROM gold.fraud_flags GROUP BY rule_name;
