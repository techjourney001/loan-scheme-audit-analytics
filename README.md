# Loan Scheme Audit Analytics

**Did the lenders follow the rules, how much money is at risk, and which files should the auditors open?**
Every loan is tested against the agreement, and a small, repeatable sample answers what the data alone cannot.

[![CI](https://github.com/techjourney001/loan-scheme-audit-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/techjourney001/loan-scheme-audit-analytics/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

![SQL](https://img.shields.io/badge/SQL-4479A1?style=for-the-badge)
![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?style=for-the-badge&logo=duckdb&logoColor=black)
![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Excel](https://img.shields.io/badge/Excel-217346?style=for-the-badge)
![Power BI](https://img.shields.io/badge/Power_BI-F2C811?style=for-the-badge&logo=powerbi&logoColor=black)
![pytest](https://img.shields.io/badge/pytest-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white)

> Inspired by my professional experience in consultancy, on audit and risk work in financial services.
> **The scheme, its rules, the lenders and all data are fictional.**

## The answer in one minute

| Question | Answer |
|---|---|
| Were the rules followed? | Mostly. 40,000 loans worth £966M were tested: **1,219 breaches**, 8 red results and 11 amber out of 96. |
| Who needs attention first? | **Elm Capital.** Cedar Bank has more breaches (299 against 210), but Elm Capital breaks a rule 7.5 times per 100 loans, twice as often. |
| What can no lender see alone? | **Second loans.** 123 of 150 businesses with two loans got them from two different lenders. |
| Is the paperwork sound? | About **4.9%** of lending is not supported by the file (£47M), and at most **8.4%** with 95% confidence. |

![Status of eight lenders for twelve rules](images/status_matrix.png)

## The business problem

A government-backed loan scheme pays out quickly through many lenders. Auditors must then show that public money went where
the agreement allowed. Reading 40,000 files is impossible, and picking files by hand cannot be defended. The team needs
checks that point to a clause, a sample that anyone can draw again, and one page for the committee.

## How it works

```mermaid
flowchart LR
    A[Loan records] --> D[12 rules<br/>SQL, all loans]
    B[Claims and<br/>business register] --> D
    C[Monthly returns] --> R[Reconciliation] --> D
    D --> S[Status per lender<br/>and rule]
    D --> T[Targeted files]
    A --> U[Random files]
    T --> V[File review]
    U --> V
    U --> E[Estimate for<br/>the whole scheme]
    S --> W[Excel workbook<br/>and Power BI]
    V --> W
    E --> W
```

### 1. Every check points to a clause

The [agreement](docs/scheme_agreement.md) sets the rules, and [rules.csv](rules.csv) holds each clause with its amber and red
limits. The limits are set before the results are known. Each breach is [one row](sql/exceptions.sql) with the lender, the
loan, the money involved and a plain finding such as *"Paid 18 days before the check"*.

### 2. A count is not a rate

![Breaches by count and by rate](images/count_or_rate.png)

### 3. Two samples, two purposes

| Sample | How files are chosen | What it is for |
|---|---|---|
| **Random**, 180 files | In proportion to value, so every £1 has the same chance (monetary unit sampling) | An estimate for the whole scheme, with a 95% upper limit |
| **Targeted**, 80 files | Ten per lender: most critical breaches first, then the most money | Finding problems. 33 of the 80 files had errors |

![Mixing in the targeted files would overstate the error rate](images/estimate.png)

Targeted files are chosen because something looks wrong. Mixing them into the estimate would give 13.5%, almost three times
the figure from the random files. The code keeps them apart. The sample seed is part of the audit record, and each file
has a written reason for its selection.

### 4. A workbook the audit team can use

The [Excel workbook](output/audit_workbook.xlsx) calculates each status with live formulas: change a limit, and every status
follows. Reviewers enter what each file supports in the yellow cells, and the error rate updates. If the figures are empty when
you open it, select **Enable Editing**.

## Can it be trusted?

| Check | Result |
|---|---|
| Rules written twice, in SQL and in pandas | Both find the same loans and claims |
| Values exactly on a limit, and one step over it | Tested for six loan rules on dates, amounts, interest and term |
| Excel formulas against SQL | All 96 statuses, counts and amounts agree |
| Sample drawn 1,000 times, compared with the true error of 3.4% | The estimates average 3.3%, and the upper limit covers the truth in 98% of draws |

This sample estimated 4.9%, which is above the true 3.4% but inside the limit. A single sample is never exact, and that is why the
upper limit is reported beside it.

## Power BI report

![Lender status page](images/report_status.png)

![Breaches page](images/report_breaches.png)

![File review page](images/report_files.png)

The report is saved as a [Power BI project](powerbi): the model and DAX are text files that can be reviewed in a pull request.

## Run it

```bash
python -m venv .venv && .venv\Scripts\activate      # macOS and Linux: source .venv/bin/activate
pip install -r requirements.txt
set PYTHONPATH=src                                  # macOS and Linux: export PYTHONPATH=src

python -m schemeaudit.run            # records, checks, sample, workbook and charts
python -m schemeaudit.evaluate       # repeats the sample and compares it with the truth
pytest
```

To open the report, run the audit, open `powerbi/scheme_audit.pbip` in Power BI Desktop, set the `DataFolder` parameter to your
`output\` folder (with a final `\`) and select **Refresh**.

## Design choices and limits

| Choice | Why | Limit |
|---|---|---|
| Test all loans, then sample files | Records can be tested in full. Whether the paperwork is genuine can only be seen in the file | A rule that no system records cannot be tested this way |
| Sampling by value | Large loans matter more to public money | Small loans get less attention |
| Stringer bound for the upper limit | A long-used method in audit that works with few errors | Cautious: it covers the truth in 98% of draws, not 95% |
| Limits in the agreement | Nobody can choose them after seeing the results | A lender just under a limit still shows green. The rate is always available |
| Monthly returns: 12 per lender | That is all there is | One late return moves the rate by 8 points, so read the count too |
| File review simulated | Shows the whole process | In real work this step is done by people |

## Project structure

```
docs/               the fictional agreement
rules.csv           clauses and limits
sql/                reconciliation, 12 rules, status
src/schemeaudit/    data generator, sampling, file review, workbook, charts
powerbi/            report and semantic model as text files
output/             workbook and results used in this page
tests/              19 tests
```
