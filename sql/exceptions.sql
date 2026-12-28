-- Every breach, one row each. Each block tests one rule on the whole population, not on a sample.
-- unit_id is the loan, the claim or the monthly return that broke the rule. value_at_risk is the money involved.
CREATE OR REPLACE TABLE exceptions AS

SELECT 'R01' AS rule_id, lender, loan_id AS unit_id, loan_id, amount - 50000 AS value_at_risk,
       'Loan of £' || format('{:,.0f}', amount) AS finding
FROM loans WHERE amount > 50000

UNION ALL
SELECT 'R02', lender, loan_id, loan_id, amount - 0.25 * turnover,
       'Loan is ' || format('{:.0f}', 100 * amount / turnover) || '% of turnover'
FROM loans WHERE amount > 0.25 * turnover + 1            -- £1 tolerance for rounding

UNION ALL
SELECT 'R03', lender, loan_id, loan_id, amount, 'Trading since ' || strftime(trading_since, '%d %b %Y')
FROM loans WHERE trading_since > DATE '2020-03-01'

UNION ALL
-- The first loan of a business is allowed. Every later one is a breach, at the lender that paid it.
SELECT 'R04', lender, loan_id, loan_id, amount, 'Loan number ' || n || ' for this business. First lender: ' || first_lender
FROM (SELECT *, row_number() OVER w AS n, first_value(lender) OVER w AS first_lender
      FROM loans WINDOW w AS (PARTITION BY business_no ORDER BY paid_on, loan_id)) WHERE n > 1

UNION ALL
SELECT 'R05', lender, loan_id, loan_id, amount * abs(interest_rate - 2.5) / 100 * term_months / 12,
       'Interest rate of ' || format('{:.2f}', interest_rate) || '%'
FROM loans WHERE abs(interest_rate - 2.5) > 0.001

UNION ALL
SELECT 'R06', lender, loan_id, loan_id, amount, 'Term of ' || term_months || ' months'
FROM loans WHERE term_months > 120

UNION ALL
SELECT 'R07', lender, loan_id, loan_id, amount, 'Paid ' || date_diff('day', paid_on, identity_checked_on) || ' days before the check'
FROM loans WHERE identity_checked_on > paid_on OR identity_checked_on IS NULL

UNION ALL
SELECT 'R08', l.lender, l.loan_id, l.loan_id, l.amount, 'Dissolved on ' || strftime(b.dissolved_on, '%d %b %Y')
FROM loans l JOIN business_register b USING (business_no) WHERE b.dissolved_on <= l.paid_on

UNION ALL
SELECT 'R09', l.lender, c.claim_id, c.loan_id, c.claim_amount, 'Claimed ' || date_diff('day', c.demand_on, c.claimed_on) || ' days after demand'
FROM claims c JOIN loans l USING (loan_id) WHERE date_diff('day', c.demand_on, c.claimed_on) < 60

UNION ALL
SELECT 'R10', l.lender, c.claim_id, c.loan_id, c.claim_amount - c.balance_owed,
       'Claimed £' || format('{:,.0f}', c.claim_amount - c.balance_owed) || ' more than owed'
FROM claims c JOIN loans l USING (loan_id) WHERE c.claim_amount > c.balance_owed + 1

UNION ALL
SELECT 'R11', lender, lender || ' ' || month, NULL, abs(difference), 'Return differs from records by ' || format('{:.1f}', 100 * difference_rate) || '%'
FROM reconciliation WHERE abs(difference_rate) > 0.005

UNION ALL
SELECT 'R12', lender, lender || ' ' || month, NULL, 0, 'Sent ' || days_late || ' days late'
FROM reconciliation WHERE days_late > 0;
