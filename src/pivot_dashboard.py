"""Excel dashboard with real pivot tables: DuckDB view -> Data sheet -> pivots and charts."""
import duckdb
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, PieChart, Reference
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.pivot.cache import (CacheDefinition, CacheField, CacheSource,
                                  SharedItems, WorksheetSource)
from openpyxl.pivot.fields import Index, Number, Text
from openpyxl.pivot.table import (DataField, FieldItem, Location, PivotField,
                                  PivotTableStyle, RowColField, RowColItem, TableDefinition)
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as col
from ingest import DB, ROOT

OUT = ROOT / "outputs/revenue_dashboard.xlsx"
FONT = "Arial"
TITLE = PatternFill("solid", fgColor="9BD3DB")
HEADER = PatternFill("solid", fgColor="D3EBF2")
EDGE = Border(*[Side(style="thin", color="808080")] * 4)
MONEY, COUNT, PCT = '"R$" #,##0', "#,##0", "0.00%"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug"]
WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]

def load():
    con = duckdb.connect(str(DB))
    con.execute((ROOT / "sql/05_dashboard.sql").read_text())
    df = con.execute("SELECT * FROM mart.dashboard_sales "
                     "ORDER BY order_date, order_id, orders DESC, revenue").df()
    total = con.execute("SELECT SUM(revenue) FROM mart.dashboard_sales").fetchone()[0]
    con.close()
    return df, total

def ranked(df, field, last):
    order = df.groupby(field)["revenue"].sum().sort_values(ascending=False).index.tolist()
    return [x for x in order if x != last] + [last]

def build_cache(df, axis):
    fields = []
    for name in df.columns:
        if name in axis:
            values = axis[name]
            if name == "hour":
                shared = SharedItems(_fields=[Number(v=v) for v in values], containsString=False,
                                     containsSemiMixedTypes=False, containsNumber=True,
                                     containsInteger=True, minValue=min(values), maxValue=max(values))
            else:
                shared = SharedItems(_fields=[Text(v=v) for v in values])
        elif pd.api.types.is_numeric_dtype(df[name]):
            shared = SharedItems(containsString=False, containsSemiMixedTypes=False,
                                 containsNumber=True, minValue=float(df[name].min()),
                                 maxValue=float(df[name].max()))
        else:
            shared = SharedItems()
        fields.append(CacheField(name=name, sharedItems=shared, numFmtId=0))
    source = CacheSource(type="worksheet", worksheetSource=WorksheetSource(
        ref=f"A1:{col(len(df.columns))}{len(df) + 1}", sheet="Data"))
    return CacheDefinition(cacheSource=source, cacheFields=fields, refreshOnLoad=True,
                           saveData=False, createdVersion=6, refreshedVersion=6,
                           minRefreshableVersion=3)

def items(n):
    return [RowColItem(x=[Index(v=i)]) for i in range(n)] + [RowColItem(t="grand", x=[Index()])]

def cell(ws, r, c, value, fmt=None, bold=False, fill=None):
    x = ws.cell(r, c, value)
    x.font = Font(name=FONT, size=10, bold=bold)
    x.border = EDGE
    if fmt:
        x.number_format = fmt
    if fill:
        x.fill = fill
    return x

def title(ws, r, c, width, text):
    ws.merge_cells(start_row=r, start_column=c, end_row=r, end_column=c + width - 1)
    for i in range(width):
        cell(ws, r, c + i, text if i == 0 else None, bold=True, fill=TITLE)
    ws.cell(r, c).alignment = Alignment(horizontal="center")

def scale(ws, rng):
    ws.conditional_formatting.add(rng, ColorScaleRule(
        start_type="min", start_color="F8696B", mid_type="percentile", mid_value=50,
        mid_color="FCFCFF", end_type="max", end_color="5A8AC6"))

def number_format_id(wb, fmt):
    """Register a custom number format so a pivot value field can use it."""
    if fmt == COUNT:
        return 3
    return 164 + wb._number_formats.add(fmt)

def pivot(ws, cache, df, name, top, left, row, data, column=None, fmt=MONEY, caption=""):
    """Add a pivot table and pre-fill its cells. data = [(field, header, show_as)]."""
    names = [f.name for f in cache.cacheFields]
    rows = [v.v for v in cache.cacheFields[names.index(row)].sharedItems._fields]
    cols = ([v.v for v in cache.cacheFields[names.index(column)].sharedItems._fields]
            if column else None)
    pfields = []
    for f in cache.cacheFields:
        kw = {"showAll": False}
        if f.name in (row, column):
            kw["axis"] = "axisRow" if f.name == row else "axisCol"
            kw["items"] = ([FieldItem(x=i) for i in range(len(f.sharedItems._fields))]
                           + [FieldItem(t="default")])
        if f.name in [d[0] for d in data]:
            kw["dataField"] = True
        pfields.append(PivotField(**kw))

    dfields = []
    for field, header, show_as in data:
        kw = {"name": header, "fld": names.index(field), "baseField": 0, "baseItem": 0,
              "numFmtId": 10 if show_as else number_format_id(ws.parent, fmt)}
        if show_as == "percentOfTotal":
            kw["showDataAs"] = show_as
        if show_as == "percentDiff":   # change against the previous row item
            kw.update(showDataAs=show_as, baseField=names.index(row), baseItem=1048828)
        dfields.append(DataField(**kw))

    head = 2 if column else 1
    width = 1 + (len(cols) + 1 if column else len(data))
    height = head + len(rows) + 1
    table = TableDefinition(
        name=name, cacheId=0, dataCaption="Values", updatedVersion=6, createdVersion=6,
        minRefreshableVersion=3, useAutoFormatting=False, itemPrintTitles=True, indent=0,
        outline=True, outlineData=True, applyNumberFormats=True,
        location=Location(ref=f"{col(left)}{top}:{col(left + width - 1)}{top + height - 1}",
                          firstHeaderRow=1 if column else 0, firstDataRow=head, firstDataCol=1),
        pivotFields=pfields, rowFields=[RowColField(x=names.index(row))], rowItems=items(len(rows)),
        dataFields=dfields,
        pivotTableStyleInfo=PivotTableStyle(name="PivotStyleLight16", showRowHeaders=True,
                                            showColHeaders=True, showLastColumn=True))
    if column:
        table.colFields = [RowColField(x=names.index(column))]
        table.colItems = items(len(cols))
    elif len(data) > 1:
        table.colFields = [RowColField(x=-2)]
        table.colItems = [RowColItem(i=i, x=[Index(v=i)]) for i in range(len(data))]
    else:
        table.colItems = [RowColItem()]
    table.cache = cache
    ws.add_pivot(table)

    # Static copy of what the pivot shows (Excel recalculates it on open)
    first = top + head
    if column:
        cell(ws, top, left, data[0][1], bold=True, fill=HEADER)
        cell(ws, top, left + 1, "Column Labels", bold=True, fill=HEADER)
        for i in range(2, width):
            cell(ws, top, left + i, None, fill=HEADER)
        for i, v in enumerate(["Row Labels", *cols, "Grand Total"]):
            cell(ws, top + 1, left + i, v, bold=True, fill=HEADER)
        grid = df.pivot_table(index=row, columns=column, values=data[0][0], aggfunc="sum",
                              fill_value=0).reindex(index=rows, columns=cols, fill_value=0)
        for r, key in enumerate(rows):
            cell(ws, first + r, left, key)
            for c, k in enumerate(cols):
                cell(ws, first + r, left + 1 + c, float(grid.loc[key, k]), fmt)
            cell(ws, first + r, left + width - 1, float(grid.loc[key].sum()), fmt, True)
        last = first + len(rows)
        cell(ws, last, left, "Grand Total", bold=True, fill=HEADER)
        for c, k in enumerate(cols):
            cell(ws, last, left + 1 + c, float(grid[k].sum()), fmt, True, HEADER)
        cell(ws, last, left + width - 1, float(grid.values.sum()), fmt, True, HEADER)
    else:
        for i, v in enumerate(["Row Labels", *[d[1] for d in data]]):
            cell(ws, top, left + i, v, bold=True, fill=HEADER)
        sums = df.groupby(row)[data[0][0]].sum().reindex(rows)
        total = float(sums.sum())
        for r, key in enumerate(rows):
            cell(ws, first + r, left, key)
            for c, (_, _, show_as) in enumerate(data):
                value, f = float(sums[key]), fmt
                if show_as == "percentOfTotal":
                    value, f = value / total, PCT
                if show_as == "percentDiff":
                    value, f = (None if r == 0 else value / float(sums.iloc[r - 1]) - 1), PCT
                cell(ws, first + r, left + 1 + c, value, f)
        last = first + len(rows)
        cell(ws, last, left, "Grand Total", bold=True, fill=HEADER)
        for c, (_, _, show_as) in enumerate(data):
            value = {"percentOfTotal": 1.0, "percentDiff": None}.get(show_as, total)
            cell(ws, last, left + 1 + c, value, PCT if show_as else fmt, True, HEADER)
    return first, last - 1, left + width - 1

def style_chart(chart, heading):
    chart.title = heading
    chart.title.overlay = False
    chart.roundedCorners = False
    chart.legend.overlay = False

def main():
    df, sql_total = load()
    axis = {"month": MONTHS, "weekday": WEEKDAYS, "hour": sorted(int(h) for h in df["hour"].unique()),
            "state": ranked(df, "state", "Other states"),
            "category": ranked(df, "category", "all_other")}
    wb = Workbook()
    ws = wb.active
    ws.title = "Dashboard"
    data = wb.create_sheet("Data")
    data.append(list(df.columns))
    for rec in df.itertuples(index=False):
        data.append(list(rec))
    for c, name in enumerate(df.columns, 1):
        data.cell(1, c).font = Font(name=FONT, bold=True)
        data.column_dimensions[col(c)].width = 34 if name == "order_id" else 16
    data.freeze_panes = "A2"
    cache = build_cache(df, axis)

    ws.sheet_view.showGridLines = True
    ws.column_dimensions["A"].width = 29
    for c in range(2, 12):
        ws.column_dimensions[col(c)].width = 13
    ws.column_dimensions["K"].width = 3
    ws.column_dimensions["L"].width = 24
    ws.column_dimensions["M"].width = 18
    ws.column_dimensions["N"].width = 14

    # 1. Monthly revenue per state
    title(ws, 1, 1, 10, "Monthly Revenue per State")
    a, b, end = pivot(ws, cache, df, "MonthlyByState", 2, 1, "state",
                      [("revenue", "Sum of revenue", None)], column="month")
    scale(ws, f"B{a}:{col(end - 1)}{b}")
    scale(ws, f"{col(end)}{a}:{col(end)}{b}")
    state_rows = (a, b)

    # 2. Peak sales times (orders by hour and weekday)
    top = b + 3
    title(ws, top, 1, 9, "Peak Sales Times (orders by hour and day)")
    a, b, end = pivot(ws, cache, df, "PeakTimes", top + 1, 1, "hour",
                      [("orders", "Count of orders", None)], column="weekday", fmt=COUNT)
    scale(ws, f"B{a}:{col(end - 1)}{b}")
    peak_end = b + 1

    # 3. Revenue by category
    title(ws, 1, 12, 3, "Revenue by Product Category")
    a, b, _ = pivot(ws, cache, df, "ByCategory", 2, 12, "category",
                    [("revenue", "Sum of revenue", None), ("revenue", "% Revenue", "percentOfTotal")])
    scale(ws, f"M{a}:M{b}")
    scale(ws, f"N{a}:N{b}")
    cat_rows = (a, b)

    ws.merge_cells("L15:N17")
    ws["L15"] = "Revenue Reports"
    ws["L15"].font = Font(name="Times New Roman", size=20, bold=True)
    ws["L15"].fill = TITLE
    ws["L15"].alignment = Alignment(horizontal="center", vertical="center")

    # 4. Monthly growth
    title(ws, 19, 12, 3, "Monthly Revenue Growth")
    a, b, _ = pivot(ws, cache, df, "MonthlyGrowth", 20, 12, "month",
                    [("revenue", "Sum of revenue", None), ("revenue", "% Growth", "percentDiff")])
    scale(ws, f"M{a}:M{b}")
    scale(ws, f"N{a + 1}:N{b}")

    # 5. Monthly and daily averages: live formulas on the Data sheet
    n = len(df) + 1
    rng = {c: f"Data!${col(i)}$2:${col(i)}${n}" for i, c in enumerate(df.columns, 1)}
    top = peak_end + 3
    title(ws, top, 1, 2, "Monthly and Daily Averages")
    rev, orders, qty, days = rng["revenue"], rng["orders"], rng["items"], rng["days"]
    kpis = [
        ("Total revenue", f"=SUM({rev})", MONEY),
        ("Average orders per day", f"=SUM({orders})/SUM({days})", "#,##0.0"),
        ("Average revenue per day", f"=SUM({rev})/SUM({days})", MONEY),
        ("Average items sold per day", f"=SUM({qty})/SUM({days})", "#,##0.0"),
        ("Average revenue per month", f"=SUM({rev})/{len(MONTHS)}", MONEY),
        ("Average revenue on Mondays",
         f'=SUMIFS({rev},{rng["weekday"]},"Mon")/SUMIFS({days},{rng["weekday"]},"Mon")', MONEY),
        ("Average order value", f"=SUM({rev})/SUM({orders})", '"R$" #,##0.00'),
        ("Average item price", f"=SUM({rev})/SUM({qty})", '"R$" #,##0.00'),
    ]
    for i, (label, formula, f) in enumerate(kpis, top + 1):
        cell(ws, i, 1, label, fill=HEADER)
        cell(ws, i, 2, formula, f)

    # 6. Average daily revenue by state and month (formula grid, so totals stay averages)
    title(ws, top, 4, 7, "Average Daily Revenue by State")
    head = top + 1
    cell(ws, head, 4, "Month", bold=True, fill=HEADER)
    states = [*axis["state"], "All states"]
    for j, s in enumerate(states):
        cell(ws, head, 5 + j, s, bold=True, fill=HEADER)
    for i, m in enumerate([*MONTHS, "All months"], head + 1):
        cell(ws, i, 4, m, bold=True, fill=HEADER)
        for j, s in enumerate(states):
            crit = []
            if s != "All states":
                crit.append(f'{rng["state"]},{col(5 + j)}${head}')
            month_crit = [] if m == "All months" else [f'{rng["month"]},$D{i}']
            top_sum = (f"SUMIFS({rev},{','.join(crit + month_crit)})"
                       if crit or month_crit else f"SUM({rev})")
            day_count = f"SUMIFS({days},{month_crit[0]})" if month_crit else f"SUM({days})"
            cell(ws, i, 5 + j, f"={top_sum}/{day_count}", MONEY)
    scale(ws, f"E{head + 1}:{col(4 + len(states) - 1)}{head + len(MONTHS)}")

    # Charts read the pivot cells
    bar = BarChart()
    bar.add_data(Reference(ws, min_col=2, max_col=1 + len(MONTHS), min_row=3,
                           max_row=state_rows[1]), titles_from_data=True)
    bar.set_categories(Reference(ws, min_col=1, min_row=state_rows[0], max_row=state_rows[1]))
    style_chart(bar, "Monthly revenue by state")
    bar.x_axis.delete = bar.y_axis.delete = False
    bar.y_axis.number_format = COUNT
    bar.legend.position = "b"
    bar.width, bar.height = 18, 8.5
    ws.add_chart(bar, "P1")

    pie = PieChart()
    pie.add_data(Reference(ws, min_col=13, min_row=2, max_row=cat_rows[1]), titles_from_data=True)
    pie.set_categories(Reference(ws, min_col=12, min_row=cat_rows[0], max_row=cat_rows[1]))
    style_chart(pie, "Revenue share by category")
    pie.width, pie.height = 18, 9
    ws.add_chart(pie, "P20")

    note = top + len(MONTHS) + 4
    ws.cell(note, 1, "Source: Olist. Delivered orders, Jan-Aug 2018. Revenue = item price "
                     "excluding freight (BRL). Hours are as recorded in the data.")
    ws.cell(note, 1).font = Font(name=FONT, italic=True, size=9)
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = ws.page_setup.fitToHeight = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    OUT.parent.mkdir(exist_ok=True)
    wb.save(OUT)

    shown = ws.cell(state_rows[1] + 1, 2 + len(MONTHS)).value
    if abs(shown - sql_total) > 0.01:
        raise SystemExit(f"Reconciliation FAILED: sheet {shown} vs SQL {sql_total}")
    print(f"saved {OUT.name}: {len(df):,} rows, revenue R$ {sql_total:,.2f} (matches SQL)")

if __name__ == "__main__":
    main()
