-- The monthly return of each lender against its own loan records.
CREATE OR REPLACE TABLE reconciliation AS
WITH records AS (
    SELECT lender, strftime(paid_on, '%Y-%m') AS month, count(*) AS loans_in_records, sum(amount) AS amount_in_records
    FROM loans GROUP BY ALL
)
SELECT
    r.lender, r.month, r.loans_reported, coalesce(b.loans_in_records, 0) AS loans_in_records,
    r.amount_reported, coalesce(b.amount_in_records, 0) AS amount_in_records,
    r.amount_reported - coalesce(b.amount_in_records, 0) AS difference,
    CASE WHEN b.amount_in_records > 0 THEN (r.amount_reported - b.amount_in_records) / b.amount_in_records
         WHEN r.amount_reported > 0 THEN 1 ELSE 0 END AS difference_rate,
    date_diff('day', last_day(CAST(r.month || '-01' AS DATE)) + 10, CAST(r.sent_on AS DATE)) AS days_late
FROM lender_returns r LEFT JOIN records b USING (lender, month);
