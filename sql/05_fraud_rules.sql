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
-- Flag a completed transaction whose amount is more than 10x the average of the
-- same account's earlier completed transactions (needs at least 3 earlier ones).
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
  AND amount > 10 * prior_avg_amount;

-- Check
SELECT rule_name, COUNT(*) FROM gold.fraud_flags GROUP BY rule_name;
