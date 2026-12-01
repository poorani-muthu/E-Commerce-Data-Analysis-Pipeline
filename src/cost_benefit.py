"""Excel what-if: is it worth intervening on the riskiest orders?"""
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from ingest import ROOT

def main():
    m = pd.read_csv(ROOT / "outputs/model_metrics.csv", index_col=0)["value"]
    d = pd.read_csv(ROOT / "outputs/delivery_vs_review.csv").set_index("delivery")
    wb = Workbook()
    ws = wb.active
    ws.title = "Cost benefit"
    rows = [
        ("Orders per month", 6500, "input", "#,##0", "Rounded 2018 monthly run rate"),
        ("Share of orders contacted", 0.10, "input", "0%", "Top model-risk decile"),
        ("Late rate in that group", float(m["late_rate_top_10pct"]), "data", "0.0%", "Model test set"),
        ("Late orders prevented by action", 0.30, "input", "0%", "ASSUMPTION - test with a pilot"),
        ("Cost per intervention (BRL)", 2.0, "input", "#,##0.00", "ASSUMPTION"),
        ("Cost of one bad review (BRL)", 50.0, "input", "#,##0.00", "ASSUMPTION"),
        ("Bad-review rate if late", d.loc["Late", "bad_review_pct"] / 100, "data", "0.0%", "Delivered orders"),
        ("Bad-review rate if on time", d.loc["On time", "bad_review_pct"] / 100, "data", "0.0%", "Delivered orders"),
        ("Interventions per month", "=B2*B3", "calc", "#,##0", ""),
        ("Late orders prevented", "=B10*B4*B5", "calc", "#,##0.0", ""),
        ("Bad reviews avoided", "=B11*(B8-B9)", "calc", "#,##0.0", "Treats the gap as causal"),
        ("Monthly cost (BRL)", "=B10*B6", "calc", "#,##0", ""),
        ("Monthly benefit (BRL)", "=B12*B7", "calc", "#,##0", ""),
        ("Net benefit (BRL)", "=B14-B13", "calc", "#,##0;(#,##0)", ""),
        ("Break-even cost per intervention", "=IFERROR(B14/B10,0)", "calc", "#,##0.00", ""),
    ]
    ws.append(["Item", "Value", "Note"])
    for label, value, kind, fmt, note in rows:
        ws.append([label, value, note])
        c = ws.cell(ws.max_row, 2)
        c.number_format = fmt
        c.font = Font(name="Arial", color="0000FF" if kind != "calc" else "000000")
        if kind == "input":
            c.fill = PatternFill("solid", fgColor="FFFF00")
    for col, width in zip("ABC", (34, 14, 36)):
        ws.column_dimensions[col].width = width
    for row in ws.iter_rows():
        for c in row:
            if c.column != 2 or c.row == 1:
                c.font = Font(name="Arial", bold=c.row == 1)
    ws["A18"] = "Yellow cells are editable. Blue = input or data, black = formula."
    ws["A18"].font = Font(name="Arial", italic=True)
    wb.save(ROOT / "outputs/cost_benefit.xlsx")
    print("saved cost_benefit.xlsx")

if __name__ == "__main__":
    main()
