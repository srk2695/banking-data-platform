
# Fraud rules

The rules live in `sql/05_fraud_rules.sql` and write suspicious transactions to `gold.fraud_flags`.
Each flag stores the rule name and a plain-language reason.

## How the rules were tested

Natural synthetic data has almost no fraud, so a rule cannot be measured on it.
`src/generate_data.py --plant-fraud` adds 175 known fraudulent transactions in three patterns
(velocity bursts, amount spikes, structuring) and writes an answer key to `data/truth/fraud_truth.csv`.
The key is loaded into Postgres as `eval.fraud_truth`. Each rule is measured against it:
how many planted cases it catches, and how many flags are false alarms (not planted).

## Rule 1: AMOUNT_SPIKE

Flags a completed transaction whose amount is more than 20x the average of the same account's
earlier completed transactions (needs at least 3 earlier ones).

Multiplier test (`sql/analysis/fraud_threshold_tuning.sql`):

| Multiplier | Flags | Spikes caught (of 15) | False alarms |
|---|---|---|---|
| 3x | 1,351 | 15 | 1,297 |
| 5x | 654 | 15 | 616 |
| 10x | 194 | 15 | 166 |
| 20x | 63 | 15 | 38 |
| 50x | 24 | 13 | 5 |

Chosen: 20x.
Why: Why: 20x still caught all 15 planted spikes but raised only 38 false alarms, against 166 at 10x.
At 50x the rule starts missing real spikes (13 of 15), so 20x is where false alarms fall sharply
without losing any spike.

## Rule 2: VELOCITY

Flags a completed transaction when its account has 3 or more completed transactions
in the hour up to and including it.

Result: 90 flags, all planted bursts, 0 false alarms. 15 of 15 bursts caught.
Normal accounts reach at most 2 transactions in an hour in the test data.
Why 3: it is the first count that separates a burst from normal behaviour. A threshold of 2 would
flag about 43 normal transactions by mistake. A threshold of 5 would still catch every burst but
flag only 60 rows instead of 90, so it is the fallback if the data grows and 3 becomes too noisy.


## Limitations

The planted spikes are very large (thousands, against an account average of about 165), so the
  multiplier test favours high multipliers. Subtler real fraud, such as 12x the average, could be
  missed at 20x. The test should be repeated on real or more varied data.
- The velocity threshold was chosen on about 20,000 transactions. With 200,000 or more, more normal
  accounts will reach 3 in an hour and false alarms may rise, so 3 versus 5 needs re-checking.
- The rules were measured only against fraud generated for this project. The numbers show how the
  rules behave on test data, not how accurate they would be in a real bank.
