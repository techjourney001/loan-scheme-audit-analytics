-- Status of every lender for every rule. The limits come from rules.csv (Annex B of the agreement).
CREATE OR REPLACE TABLE status AS
WITH population AS (
    SELECT lender, 'loan' AS unit, count(*) AS checked FROM loans GROUP BY lender
    UNION ALL SELECT l.lender, 'claim', count(*) FROM claims c JOIN loans l USING (loan_id) GROUP BY l.lender
    UNION ALL SELECT lender, 'return', count(*) FROM lender_returns GROUP BY lender
), found AS (
    SELECT rule_id, lender, count(*) AS breaches, sum(value_at_risk) AS value_at_risk FROM exceptions GROUP BY ALL
)
SELECT
    p.lender, r.rule_id, r.clause, r.rule, r.critical = 1 AS critical, p.checked,
    coalesce(f.breaches, 0)                    AS breaches,
    coalesce(f.breaches, 0) / p.checked        AS breach_rate,
    coalesce(f.value_at_risk, 0)               AS value_at_risk,
    r.amber, r.red,
    CASE WHEN coalesce(f.breaches, 0) / p.checked >= r.red   THEN 'Red'
         WHEN coalesce(f.breaches, 0) / p.checked >= r.amber THEN 'Amber'
         ELSE 'Green' END                      AS status
FROM population p JOIN rules r USING (unit) LEFT JOIN found f USING (lender, rule_id)
ORDER BY p.lender, r.rule_id;
