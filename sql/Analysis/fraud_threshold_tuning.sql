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