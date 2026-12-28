-- fraud_threshold_tuning.sql
-- Purpose: choose the multiplier for fraud rule 1 (amount spike) by measuring it
-- against known fraud, instead of picking a number by feel.
-- For each multiplier it shows: flags raised, planted spikes caught (out of 15),
-- and false alarms (flags on transactions that were not planted).
-- Needs: gold.fact_transactions and eval.fraud_truth (the planted-fraud answer key,
-- loaded from data/truth/fraud_truth.csv). Read-only: it changes no tables.
-- Results (flags / planted spikes caught of 15 / false alarms):
--   3x: 1,351 / 15 / 1,297
--   5x:   654 / 15 /   616
--  10x:   194 / 15 /   166   <- currently used in 05_fraud_rules.sql
--  20x:    63 / 15 /    38
--  50x:    24 / 13 /     5
-- Flags also include other planted fraud (structuring, bursts) hit by accident.
-- Caveat: planted spikes are very large, so this favours high multipliers.
WITH history AS (
    SELECT f.txn_key, f.transaction_id, f.amount,
           COUNT(*)      OVER w AS prior_txn_count,
           AVG(f.amount) OVER w AS prior_avg_amount
    FROM gold.fact_transactions f
    WHERE f.status = 'COMPLETED'
    WINDOW w AS (PARTITION BY f.account_key
                 ORDER BY f.txn_timestamp, f.txn_key
                 ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)
),
multipliers(mult) AS (VALUES (3), (5), (10), (20), (50))
SELECT mu.mult                                              AS multiplier,
       COUNT(*)                                             AS flags,
       COUNT(*) FILTER (WHERE t.pattern = 'AMOUNT_SPIKE')   AS spikes_caught,
       COUNT(*) FILTER (WHERE t.transaction_id IS NULL)     AS false_alarms
FROM history h
CROSS JOIN multipliers mu
LEFT JOIN eval.fraud_truth t ON t.transaction_id = h.transaction_id
WHERE h.prior_txn_count >= 3
  AND h.amount > mu.mult * h.prior_avg_amount
GROUP BY mu.mult
ORDER BY mu.mult;