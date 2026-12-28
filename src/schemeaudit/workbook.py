"""The audit workbook. Results are live formulas, so a reviewer can follow every figure and record file results in Excel."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

HEAD = PatternFill("solid", fgColor="1F3A5F")
INPUT = PatternFill("solid", fgColor="FFF9E5")
COLOURS = {"Red": ("F8D0D0", "8A1C1C"), "Amber": ("FCE8BD", "6B4700"), "Green": ("D3EFD7", "14532D")}
MONEY, RATE = "£#,##0", "0.00%"


def _sheet(wb: Workbook, name: str, frame: pd.DataFrame, widths: list[int], formats: dict[str, str], note: str) -> object:
    ws = wb.create_sheet(name)
    ws["A1"] = note
    ws["A1"].font = Font(italic=True, color="666666")
    for j, column in enumerate(frame.columns, 1):
        c = ws.cell(3, j, column)
        c.font, c.fill = Font(bold=True, color="FFFFFF"), HEAD
        c.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(j)].width = widths[j - 1]
    for i, row in enumerate(frame.itertuples(index=False), 4):
        for j, value in enumerate(row, 1):
            c = ws.cell(i, j, None if pd.isna(value) else value)
            if frame.columns[j - 1] in formats:
                c.number_format = formats[frame.columns[j - 1]]
    ws.freeze_panes = "A4"
    ws.auto_filter.ref = f"A3:{get_column_letter(len(frame.columns))}{len(frame) + 3}"
    return ws


def _colour(ws, cells: str) -> None:
    for status, (fill, font) in COLOURS.items():
        ws.conditional_formatting.add(
            cells,
            CellIsRule(
                operator="equal",
                formula=[f'"{status}"'],
                fill=PatternFill("solid", bgColor=fill),
                font=Font(color=font, bold=True),
            ),
        )


def write(
    path: Path,
    rules: pd.DataFrame,
    status: pd.DataFrame,
    exceptions: pd.DataFrame,
    reviewed: pd.DataFrame,
    reconciliation: pd.DataFrame,
    estimate: dict,
    total: float,
) -> None:
    wb = Workbook()
    summary = wb.active
    summary.title = "Summary"

    r = rules[["rule_id", "clause", "rule", "unit", "amber", "red", "critical"]].copy()
    r["critical"] = r["critical"].map({1: "Yes", 0: "No"})
    r.columns = ["Rule", "Clause", "What it tests", "Unit", "Amber limit", "Red limit", "Critical"]
    _sheet(
        wb,
        "Rules",
        r,
        [8, 8, 40, 10, 12, 12, 10],
        {"Amber limit": RATE, "Red limit": RATE},
        "Limits from Annex B of the agreement. Change one here and every status follows.",
    )

    e = exceptions[["rule_id", "lender", "unit_id", "loan_id", "value_at_risk", "finding"]].copy()
    e.columns = ["Rule", "Lender", "Item", "Loan", "Value at risk", "Finding"]
    _sheet(wb, "Exceptions", e, [8, 18, 24, 12, 16, 60], {"Value at risk": MONEY}, "Every breach found in the full population.")

    s = status[["lender", "rule_id", "rule", "checked"]].copy()
    s.columns = ["Lender", "Rule", "What it tests", "Items checked"]
    for column in ("Breaches", "Breach rate", "Value at risk", "Status"):
        s[column] = None
    ws = _sheet(
        wb, "Status", s, [18, 8, 40, 12, 12, 12, 16, 12], {}, "Counts come from Exceptions and limits from Rules, by formula."
    )
    for i in range(4, len(s) + 4):
        ws[f"E{i}"] = f"=COUNTIFS(Exceptions!$B:$B,A{i},Exceptions!$A:$A,B{i})"
        ws[f"F{i}"] = f"=E{i}/D{i}"
        ws[f"G{i}"] = f"=SUMIFS(Exceptions!$E:$E,Exceptions!$B:$B,A{i},Exceptions!$A:$A,B{i})"
        ws[f"H{i}"] = (
            f'=IF(F{i}>=INDEX(Rules!$F$4:$F$15,MATCH(B{i},Rules!$A$4:$A$15,0)),"Red",'
            f'IF(F{i}>=INDEX(Rules!$E$4:$E$15,MATCH(B{i},Rules!$A$4:$A$15,0)),"Amber","Green"))'
        )
        ws[f"F{i}"].number_format, ws[f"G{i}"].number_format = RATE, MONEY
    last_status = len(s) + 3
    _colour(ws, f"H4:H{last_status}")

    f = reviewed[["item", "sample", "loan_id", "lender", "amount", "reason", "supported_amount"]].copy()
    f["result"], f["error"], f["notes"] = None, None, None
    f.columns = [
        "Item",
        "Sample",
        "Loan",
        "Lender",
        "Loan amount",
        "Why it was chosen",
        "Amount supported by the file",
        "Result",
        "Error rate",
        "Reviewer notes",
    ]
    ws = _sheet(
        wb,
        "File review",
        f,
        [7, 11, 12, 18, 14, 46, 18, 20, 11, 36],
        {"Loan amount": MONEY, "Amount supported by the file": MONEY},
        "Yellow cells are for the reviewer. Leave the amount empty until the file has been opened.",
    )
    last = len(f) + 3
    for i in range(4, last + 1):
        ws[f"H{i}"] = f'=IF(G{i}="","Not reviewed",IF(E{i}-G{i}>1,"Not fully supported","Supported"))'
        ws[f"I{i}"] = f'=IF(G{i}="","",MAX(0,1-G{i}/E{i}))'
        ws[f"I{i}"].number_format = RATE
        ws[f"G{i}"].fill = ws[f"J{i}"].fill = INPUT
    amount = DataValidation(
        type="decimal",
        operator="greaterThanOrEqual",
        formula1="0",
        allow_blank=True,
        showErrorMessage=True,
        errorTitle="Amount",
        error="Enter the amount in pounds that the file supports.",
    )
    ws.add_data_validation(amount)
    amount.add(f"G4:G{last}")
    ws.conditional_formatting.add(
        f"H4:H{last}", FormulaRule(formula=['H4="Not fully supported"'], fill=PatternFill("solid", bgColor=COLOURS["Red"][0]))
    )

    q = reconciliation[["lender", "month", "amount_reported", "amount_in_records", "days_late"]].copy()
    q["difference"], q["rate"], q["result"] = None, None, None
    q.columns = ["Lender", "Month", "Reported", "In loan records", "Days late", "Difference", "Difference rate", "Result"]
    ws = _sheet(
        wb,
        "Reconciliation",
        q,
        [18, 11, 16, 16, 11, 16, 15, 16],
        {"Reported": MONEY, "In loan records": MONEY},
        "Monthly return of each lender against its own loan records. Tolerance 0.5%.",
    )
    for i in range(4, len(q) + 4):
        ws[f"F{i}"], ws[f"G{i}"] = f"=C{i}-D{i}", f"=IF(D{i}=0,IF(C{i}=0,0,1),F{i}/D{i})"
        ws[f"H{i}"] = f'=IF(ABS(G{i})>0.005,"Does not match","Matches")'
        ws[f"F{i}"].number_format, ws[f"G{i}"].number_format = "£#,##0;-£#,##0", RATE
    ws.conditional_formatting.add(
        f"H4:H{len(q) + 3}", FormulaRule(formula=['H4="Does not match"'], fill=PatternFill("solid", bgColor=COLOURS["Red"][0]))
    )

    # Summary: the matrix a manager reads first
    lenders = sorted(status["lender"].unique())
    summary["A1"], summary["A1"].font = "Loan scheme audit: summary", Font(bold=True, size=16)
    summary["A2"] = "Fictional data. Counts and statuses are live formulas. Money lent and the 95% limit come from the analysis."
    summary["A2"].font = Font(italic=True, color="666666")
    facts = [
        ("Loans tested", '=SUMIFS(Status!D:D,Status!B:B,"R01")', "#,##0"),
        ("Money lent", total, MONEY),
        ("Breaches found", f"=COUNTA(Exceptions!A4:A{len(exceptions) + 3})", "#,##0"),
        ("Red results", '=COUNTIF(Status!H:H,"Red")', "0"),
        ("Files reviewed", f"=COUNT('File review'!G4:G{last})&\" of \"&COUNTA('File review'!A4:A{last})", "@"),
        (
            "Error rate, random files only",
            f"=IFERROR(AVERAGEIFS('File review'!I4:I{last},'File review'!B4:B{last},\"Random\"),\"\")",
            "0.0%",
        ),
        ("Highest reasonable error rate (95%)", estimate["upper_limit_rate"], "0.0%"),
        ("Estimated unsupported lending", '=IFERROR(B9*B5,"")', MONEY),
    ]
    for i, (label, value, fmt) in enumerate(facts, 4):
        summary[f"A{i}"], summary[f"B{i}"] = label, value
        summary[f"B{i}"].number_format, summary[f"B{i}"].font = fmt, Font(bold=True)
        summary[f"B{i}"].alignment = Alignment(horizontal="left")
    top = 14
    for j, text in enumerate(["What it tests", *lenders], 1):
        c = summary.cell(top, j, text)
        c.font, c.fill, c.alignment = Font(bold=True, color="FFFFFF"), HEAD, Alignment(wrap_text=True, vertical="center")
    for i, rule in enumerate(rules.itertuples(), top + 1):
        summary.cell(i, 1, f"{rule.rule_id}  {rule.rule}")
        for j in range(len(lenders)):
            row = 4 + j * len(rules) + (i - top - 1)
            summary.cell(i, j + 2, f"=Status!H{row}").alignment = Alignment(horizontal="center")
    _colour(summary, f"B{top + 1}:{get_column_letter(len(lenders) + 1)}{top + len(rules)}")
    summary.column_dimensions["A"].width = 42
    for j in range(2, len(lenders) + 2):
        summary.column_dimensions[get_column_letter(j)].width = 15
    summary.sheet_view.showGridLines = False
    summary.page_setup.orientation, summary.page_setup.fitToHeight = "landscape", 1
    summary.sheet_properties.pageSetUpPr.fitToPage = True
    wb.move_sheet("Status", offset=-2)
    wb.save(path)
