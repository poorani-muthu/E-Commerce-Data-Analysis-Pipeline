"""Build the Excel dashboard: data tabs from SQL, KPI formulas, charts, state selector."""
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from analyze import run_queries
from ingest import ROOT

FONT = "Arial"
HEAD = PatternFill("solid", fgColor="1F3864")
TILE = PatternFill("solid", fgColor="EEF2F8")

def add_table(wb, name, df):
    ws = wb.create_sheet(name)
    ws.append(list(df.columns))
    for row in df.astype(object).where(df.notna(), None).itertuples(index=False):
        ws.append(list(row))
    for row in ws.iter_rows():
        for c in row:
            c.font = Font(name=FONT, bold=c.row == 1, color="FFFFFF" if c.row == 1 else "000000")
            if c.row == 1:
                c.fill = HEAD
            elif isinstance(c.value, float):
                c.number_format = "#,##0.00"
    for i, col in enumerate(df.columns, 1):
        width = max(len(str(col)), int(df[col].astype(str).str.len().max())) + 3
        ws.column_dimensions[get_column_letter(i)].width = width
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    return ws

def chart(kind, title, ws, col, last, y_title, horizontal=False):
    c = kind()
    if horizontal:
        c.type = "bar"
        c.x_axis.scaling.orientation = "maxMin"
    c.title, c.width, c.height = title, 17, 8
    c.y_axis.number_format = "#,##0"
    c.y_axis.majorGridlines = None if horizontal else c.y_axis.majorGridlines
    c.add_data(Reference(ws, min_col=col, min_row=1, max_row=last), titles_from_data=True)
    c.set_categories(Reference(ws, min_col=1, min_row=2, max_row=last))
    c.legend = None
    if horizontal:
        c.x_axis.tickLblSkip = 1
        c.gapWidth = 50
    else:
        for s in c.series:
            s.smooth = False
    c.roundedCorners = False
    c.title.overlay = False
    c.x_axis.delete = c.y_axis.delete = False
    c.y_axis.title = y_title
    c.y_axis.title.overlay = False
    return c

def main():
    data = run_queries()
    cohort = (data.pop("cohort_retention")
              .pivot(index="cohort", columns="month_n", values="retention_pct"))
    cohort.columns = [f"month_{c}" for c in cohort.columns]
    data["cohort_retention"] = cohort.reset_index()

    wb = Workbook()
    dash = wb.active
    dash.title = "Dashboard"
    sheets = {name: add_table(wb, name, df) for name, df in data.items()}

    dash.sheet_view.showGridLines = False
    for i in range(1, 13):
        dash.column_dimensions[get_column_letter(i)].width = 15
    dash["A1"] = "Olist E-commerce Dashboard"
    dash["A1"].font = Font(name=FONT, size=18, bold=True)
    dash["A2"] = "Delivered orders only. GMV = item price in BRL, excluding freight."
    dash["A2"].font = Font(name=FONT, italic=True, color="555555")

    tiles = [("GMV (BRL)", "=kpi_summary!C2", "#,##0"),
             ("Delivered orders", "=kpi_summary!A2", "#,##0"),
             ("Avg order value", "=IFERROR(kpi_summary!C2/kpi_summary!A2,0)", "#,##0.00"),
             ("Late delivery rate", "=kpi_summary!F2/100", "0.0%"),
             ("Avg delivery days", "=kpi_summary!E2", "0.0"),
             ("Avg review (1-5)", "=kpi_summary!G2", "0.00")]
    for i, (label, formula, fmt) in enumerate(tiles):
        col = 2 * i + 1
        for row, value, size in [(4, label, 10), (5, formula, 18)]:
            dash.merge_cells(start_row=row, start_column=col, end_row=row, end_column=col + 1)
            c = dash.cell(row, col, value)
            c.font = Font(name=FONT, size=size, bold=row == 5)
            c.fill = TILE
            c.alignment = Alignment(horizontal="center")
        dash.cell(5, col).number_format = fmt

    n = {k: len(v) + 1 for k, v in data.items()}
    dash.add_chart(chart(LineChart, "Monthly GMV", sheets["monthly_sales"], 3,
                         n["monthly_sales"], "BRL"), "A7")
    dash.add_chart(chart(BarChart, "Top 10 categories by GMV", sheets["category_performance"], 3,
                         11, "BRL", True), "G7")
    dash.add_chart(chart(BarChart, "Customers by RFM segment", sheets["rfm_segments"], 2,
                         n["rfm_segments"], "Customers", True), "A24")
    dash.add_chart(chart(BarChart, "Late deliveries: top 10 states by GMV (%)",
                         sheets["state_performance"], 5, 11, "% late", True), "G24")

    # State selector
    dash["A41"] = "State drill-down: pick a state in the yellow cell"
    dash["A41"].font = Font(name=FONT, size=13, bold=True)
    dash["A42"] = "State"
    dash["B42"] = "SP"
    dash["B42"].fill = PatternFill("solid", fgColor="FFFF00")
    last = n["state_performance"]
    dv = DataValidation(type="list", formula1=f"=state_performance!$A$2:$A${last}")
    dash.add_data_validation(dv)
    dv.add("B42")
    fields = [("Orders", "B", "#,##0"), ("GMV (BRL)", "C", "#,##0"), ("Delivery days", "D", "0.0"),
              ("Late %", "E", "0.0"), ("Avg review", "F", "0.00")]
    for r, (label, col, fmt) in enumerate(fields, 43):
        dash.cell(r, 1, label)
        c = dash.cell(r, 2, f"=INDEX(state_performance!${col}$2:${col}${last},"
                            f"MATCH($B$42,state_performance!$A$2:$A${last},0))")
        c.number_format = fmt
    for row in dash.iter_rows(min_row=42, max_row=47, max_col=2):
        for c in row:
            c.font = Font(name=FONT)

    ws = sheets["cohort_retention"]
    # month_0 is always 100%, so start the colour scale at month_1
    ws.conditional_formatting.add(
        f"C2:{get_column_letter(ws.max_column)}{ws.max_row}",
        ColorScaleRule(start_type="min", start_color="FFFFFF", end_type="max", end_color="5B8FD9"))

    dash.page_setup.orientation = "landscape"
    dash.page_setup.fitToWidth = 1
    dash.page_setup.fitToHeight = 0
    dash.sheet_properties.pageSetUpPr.fitToPage = True
    out = ROOT / "outputs/olist_dashboard.xlsx"
    wb.save(out)
    print("saved", out)

if __name__ == "__main__":
    main()
