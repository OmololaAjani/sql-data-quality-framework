"""
Excel Audit Report Builder
===========================
Produces a professional multi-sheet Excel workbook:

  Sheet 1  – Executive Dashboard (KPI summary + pivot chart data)
  Sheet 2  – Master Issue Summary (pivot-style by category)
  Sheet 3  – NULL Analysis (per-column null counts + GDPR flag)
  Sheet 4  – Duplicate Records (exact + near-dup summary)
  Sheet 5  – Email Validation
  Sheet 6  – Phone Validation
  Sheet 7  – Date Issues
  Sheet 8  – Country Code Issues
  Sheet 9  – Numeric Range Violations
  Sheet 10 – Whitespace / Case Anomalies
  Sheet 11 – GDPR Risk Inventory (flagged fields + controls)
  Sheet 12 – Remediation Roadmap (prioritised action plan)
"""

import pickle
import pandas as pd
import numpy as np
import openpyxl
from openpyxl import Workbook
from openpyxl.styles import (
    PatternFill, Font, Alignment, Border, Side, GradientFill
)
from openpyxl.utils import get_column_letter
from openpyxl.chart import BarChart, PieChart, Reference
from openpyxl.chart.series import DataPoint
from openpyxl.chart.label import DataLabelList
from openpyxl.formatting.rule import ColorScaleRule, CellIsRule, FormulaRule
from openpyxl.utils.dataframe import dataframe_to_rows
from datetime import datetime
import os

# ── Load DQ results ───────────────────────────────────────────────────────────
with open("/home/ubuntu/dq_framework/dq_results.pkl", "rb") as f:
    R = pickle.load(f)

TOTAL_ROWS = 10046
REPORT_DATE = datetime.now().strftime("%d %B %Y")
AUTHOR = "Data Quality Framework — Customer Dataset Audit"

wb = Workbook()
wb.remove(wb.active)   # remove default sheet

# ── Colour palette ────────────────────────────────────────────────────────────
C = {
    "dark_navy"   : "0D1B2A",
    "navy"        : "1B3A5C",
    "blue"        : "2E6DA4",
    "light_blue"  : "BDD7EE",
    "sky"         : "DEEAF1",
    "white"       : "FFFFFF",
    "light_grey"  : "F2F2F2",
    "mid_grey"    : "D9D9D9",
    "dark_grey"   : "595959",
    "red"         : "C00000",
    "orange"      : "E26B0A",
    "yellow"      : "FFD700",
    "green"       : "375623",
    "light_green" : "E2EFDA",
    "light_red"   : "FCE4D6",
    "light_yellow": "FFEB9C",
    "gdpr_purple" : "7030A0",
    "gdpr_light"  : "EAD1DC",
    "critical_red": "FF0000",
    "high_orange" : "FF6600",
    "medium_yel"  : "FFC000",
    "low_green"   : "92D050",
}

def fill(hex_color):
    return PatternFill("solid", fgColor=hex_color)

def font(bold=False, size=11, color="000000", italic=False):
    return Font(bold=bold, size=size, color=color, italic=italic, name="Calibri")

def align(h="left", v="center", wrap=False):
    return Alignment(horizontal=h, vertical=v, wrap_text=wrap)

def border_thin():
    s = Side(style="thin", color="BFBFBF")
    return Border(left=s, right=s, top=s, bottom=s)

def border_medium():
    s = Side(style="medium", color="595959")
    return Border(left=s, right=s, top=s, bottom=s)

def set_col_width(ws, col_letter, width):
    ws.column_dimensions[col_letter].width = width

def header_row(ws, row_num, headers, widths=None,
               bg=C["navy"], fg=C["white"], size=11):
    for i, h in enumerate(headers, 1):
        cell = ws.cell(row=row_num, column=i, value=h)
        cell.fill      = fill(bg)
        cell.font      = font(bold=True, color=fg, size=size)
        cell.alignment = align("center", "center", wrap=True)
        cell.border    = border_thin()
        if widths and i <= len(widths):
            ws.column_dimensions[get_column_letter(i)].width = widths[i-1]

def data_row(ws, row_num, values, alt=False, bold=False):
    bg = C["light_grey"] if alt else C["white"]
    for i, v in enumerate(values, 1):
        cell = ws.cell(row=row_num, column=i, value=v)
        cell.fill      = fill(bg)
        cell.font      = font(bold=bold)
        cell.alignment = align("left", "center", wrap=True)
        cell.border    = border_thin()

def severity_fill(sev):
    return {
        "CRITICAL": fill(C["critical_red"]),
        "HIGH"    : fill(C["high_orange"]),
        "MEDIUM"  : fill(C["medium_yel"]),
        "LOW"     : fill(C["low_green"]),
    }.get(sev, fill(C["white"]))

def severity_font(sev):
    return {
        "CRITICAL": font(bold=True, color=C["white"]),
        "HIGH"    : font(bold=True, color=C["white"]),
        "MEDIUM"  : font(bold=True, color="000000"),
        "LOW"     : font(bold=True, color="000000"),
    }.get(sev, font())

def write_title_block(ws, title, subtitle="", row=1):
    ws.merge_cells(f"A{row}:P{row}")
    c = ws.cell(row=row, column=1, value=title)
    c.fill = fill(C["dark_navy"]); c.font = font(bold=True, size=16, color=C["white"])
    c.alignment = align("center","center")
    ws.row_dimensions[row].height = 32
    if subtitle:
        ws.merge_cells(f"A{row+1}:P{row+1}")
        c2 = ws.cell(row=row+1, column=1, value=subtitle)
        c2.fill = fill(C["navy"]); c2.font = font(size=11, color=C["light_blue"], italic=True)
        c2.alignment = align("center","center")
        ws.row_dimensions[row+1].height = 20

def kpi_box(ws, row, col, label, value, sub="", bg=C["blue"], fg=C["white"]):
    """Write a 3-row KPI block starting at (row, col)."""
    for r in range(row, row+3):
        for c in range(col, col+3):
            ws.cell(r, c).fill = fill(bg)
    ws.merge_cells(start_row=row,   start_column=col, end_row=row,   end_column=col+2)
    ws.merge_cells(start_row=row+1, start_column=col, end_row=row+1, end_column=col+2)
    ws.merge_cells(start_row=row+2, start_column=col, end_row=row+2, end_column=col+2)
    lc = ws.cell(row,   col, label); lc.font = font(size=9, color=fg, italic=True); lc.alignment = align("center","center")
    vc = ws.cell(row+1, col, value); vc.font = font(bold=True, size=20, color=fg);  vc.alignment = align("center","center")
    sc = ws.cell(row+2, col, sub);   sc.font = font(size=8, color=fg, italic=True); sc.alignment = align("center","center")
    ws.row_dimensions[row].height   = 18
    ws.row_dimensions[row+1].height = 30
    ws.row_dimensions[row+2].height = 16

# ══════════════════════════════════════════════════════════════════════════════
# SHEET 1 — EXECUTIVE DASHBOARD
# ══════════════════════════════════════════════════════════════════════════════
ws1 = wb.create_sheet("1. Executive Dashboard")
ws1.sheet_view.showGridLines = False
ws1.sheet_properties.tabColor = C["dark_navy"]

write_title_block(ws1,
    "DATA QUALITY AUDIT — EXECUTIVE DASHBOARD",
    f"Customer Dataset  |  {TOTAL_ROWS:,} Records  |  Report Date: {REPORT_DATE}",
    row=1)

# KPI boxes row 4
ms = R["master_summary"]
total_issues = int(ms["total_issues"].sum())
high_issues  = int(ms[ms["highest_severity"].isin(["HIGH","CRITICAL"])]["total_issues"].sum())
gdpr_issues  = int(ms[ms["gdpr_risk"] == True]["total_issues"].sum())
null_total   = int(R["null_analysis"]["null_count"].sum())

kpi_box(ws1, 4, 1,  "TOTAL RECORDS",     f"{TOTAL_ROWS:,}",   "in dataset",          bg=C["dark_navy"])
kpi_box(ws1, 4, 4,  "TOTAL ISSUES",      f"{total_issues:,}", "across all checks",   bg=C["red"])
kpi_box(ws1, 4, 7,  "HIGH/CRITICAL",     f"{high_issues:,}",  "severity issues",     bg=C["orange"])
kpi_box(ws1, 4, 10, "GDPR-RISK ISSUES",  f"{gdpr_issues:,}",  "in sensitive fields", bg=C["gdpr_purple"])
kpi_box(ws1, 4, 13, "NULL VALUES",        f"{null_total:,}",   "missing data points", bg=C["blue"])

# Pivot-style summary table
ws1.cell(8, 1, "ISSUE CATEGORY BREAKDOWN").font = font(bold=True, size=13, color=C["dark_navy"])
ws1.row_dimensions[8].height = 22

headers = ["Check Category","Total Issues","% of Rows","Highest Severity","GDPR Risk","Columns Affected"]
widths  = [36, 16, 14, 18, 12, 18]
header_row(ws1, 9, headers, widths, bg=C["navy"])

for i, (_, row) in enumerate(ms.iterrows(), 10):
    sev = row["highest_severity"]
    alt = (i % 2 == 0)
    data_row(ws1, i, [
        row["check_category"],
        int(row["total_issues"]),
        f"{row['pct_of_total_rows']}%",
        sev,
        "YES" if row["gdpr_risk"] else "No",
        int(row["affected_columns"]),
    ], alt=alt)
    sev_cell = ws1.cell(i, 4)
    sev_cell.fill = severity_fill(sev)
    sev_cell.font = severity_font(sev)
    sev_cell.alignment = align("center","center")
    gdpr_cell = ws1.cell(i, 5)
    if row["gdpr_risk"]:
        gdpr_cell.fill = fill(C["gdpr_light"])
        gdpr_cell.font = font(bold=True, color=C["gdpr_purple"])

# Bar chart — issues by category
chart_data_start = 9
chart_data_end   = 9 + len(ms)
bar = BarChart()
bar.type    = "bar"
bar.title   = "Issues by Check Category"
bar.y_axis.title = "Issue Count"
bar.x_axis.title = "Category"
bar.style   = 10
bar.width   = 22
bar.height  = 14
data_ref  = Reference(ws1, min_col=2, min_row=chart_data_start, max_row=chart_data_end)
cats_ref  = Reference(ws1, min_col=1, min_row=chart_data_start+1, max_row=chart_data_end)
bar.add_data(data_ref, titles_from_data=True)
bar.set_categories(cats_ref)
bar.series[0].graphicalProperties.solidFill = C["blue"]
ws1.add_chart(bar, "A20")

# Pie chart — severity distribution
sev_counts = ms.groupby("highest_severity")["total_issues"].sum().reset_index()
sev_order  = ["CRITICAL","HIGH","MEDIUM","LOW"]
sev_counts["order"] = sev_counts["highest_severity"].apply(
    lambda x: sev_order.index(x) if x in sev_order else 99)
sev_counts = sev_counts.sort_values("order")

pie_start_row = 20
ws1.cell(pie_start_row, 10, "Severity").font = font(bold=True)
ws1.cell(pie_start_row, 11, "Issues").font   = font(bold=True)
for j, (_, r) in enumerate(sev_counts.iterrows(), pie_start_row+1):
    ws1.cell(j, 10, r["highest_severity"])
    ws1.cell(j, 11, int(r["total_issues"]))

pie = PieChart()
pie.title  = "Issue Distribution by Severity"
pie.style  = 10
pie.width  = 14
pie.height = 14
pie_data = Reference(ws1, min_col=11, min_row=pie_start_row, max_row=pie_start_row+len(sev_counts))
pie_cats = Reference(ws1, min_col=10, min_row=pie_start_row+1, max_row=pie_start_row+len(sev_counts))
pie.add_data(pie_data, titles_from_data=True)
pie.set_categories(pie_cats)
pie_colors = [C["critical_red"], C["high_orange"], C["medium_yel"], C["low_green"]]
for k, color in enumerate(pie_colors[:len(sev_counts)]):
    dp = DataPoint(idx=k)
    dp.graphicalProperties.solidFill = color
    pie.series[0].dPt.append(dp)
ws1.add_chart(pie, "J20")

# ══════════════════════════════════════════════════════════════════════════════
# SHEET 2 — MASTER ISSUE SUMMARY (PIVOT TABLE)
# ══════════════════════════════════════════════════════════════════════════════
ws2 = wb.create_sheet("2. Master Issue Summary")
ws2.sheet_view.showGridLines = False
ws2.sheet_properties.tabColor = C["blue"]

write_title_block(ws2, "MASTER ISSUE SUMMARY — PIVOT TABLE VIEW",
    f"All DQ Check Categories  |  {TOTAL_ROWS:,} Total Records  |  {REPORT_DATE}")

headers2 = ["#","Check Category","Total Issues","% of Dataset Rows",
            "Highest Severity","GDPR Risk","Columns Affected","Priority Rank"]
widths2  = [5, 36, 16, 18, 18, 12, 18, 14]
header_row(ws2, 4, headers2, widths2)

priority_map = {"HIGH":1,"CRITICAL":1,"MEDIUM":2,"LOW":3}
ms_sorted = ms.copy()
ms_sorted["priority"] = ms_sorted["highest_severity"].map(priority_map).fillna(4)
ms_sorted["gdpr_w"]   = ms_sorted["gdpr_risk"].apply(lambda x: 0 if x else 1)
ms_sorted = ms_sorted.sort_values(["priority","gdpr_w","total_issues"], ascending=[True,True,False])

for i, (_, row) in enumerate(ms_sorted.iterrows(), 5):
    sev = row["highest_severity"]
    alt = (i % 2 == 0)
    data_row(ws2, i, [
        i-4,
        row["check_category"],
        int(row["total_issues"]),
        f"{row['pct_of_total_rows']}%",
        sev,
        "YES" if row["gdpr_risk"] else "No",
        int(row["affected_columns"]),
        f"P{priority_map.get(sev, 3)}",
    ], alt=alt)
    ws2.cell(i, 5).fill = severity_fill(sev)
    ws2.cell(i, 5).font = severity_font(sev)
    ws2.cell(i, 5).alignment = align("center","center")
    if row["gdpr_risk"]:
        ws2.cell(i, 6).fill = fill(C["gdpr_light"])
        ws2.cell(i, 6).font = font(bold=True, color=C["gdpr_purple"])

# Totals row
total_row = 5 + len(ms_sorted)
ws2.cell(total_row, 1, "TOTAL").font = font(bold=True, size=12)
ws2.cell(total_row, 3, int(ms["total_issues"].sum())).font = font(bold=True, size=12)
ws2.cell(total_row, 4, f"{round(100*ms['total_issues'].sum()/TOTAL_ROWS,1)}%").font = font(bold=True)
for c in range(1, 9):
    ws2.cell(total_row, c).fill   = fill(C["light_blue"])
    ws2.cell(total_row, c).border = border_thin()

# ══════════════════════════════════════════════════════════════════════════════
# SHEET 3 — NULL ANALYSIS
# ══════════════════════════════════════════════════════════════════════════════
ws3 = wb.create_sheet("3. NULL Analysis")
ws3.sheet_view.showGridLines = False
ws3.sheet_properties.tabColor = C["orange"]

write_title_block(ws3, "NULL / MISSING VALUE ANALYSIS",
    "Per-column null counts with GDPR sensitivity flags and remediation guidance")

headers3 = ["Column","Null Count","Null %","GDPR Sensitive","Severity","Remediation Action"]
widths3  = [22, 14, 10, 16, 12, 60]
header_row(ws3, 4, headers3, widths3)

df_nulls = R["null_analysis"].sort_values("null_count", ascending=False)
for i, (_, row) in enumerate(df_nulls.iterrows(), 5):
    alt = (i % 2 == 0)
    data_row(ws3, i, [
        row["column"],
        int(row["null_count"]),
        f"{row['null_pct']}%",
        "YES" if row["gdpr_sensitive"] else "No",
        row["severity"],
        row["remediation"],
    ], alt=alt)
    sev = row["severity"]
    ws3.cell(i, 5).fill = severity_fill(sev)
    ws3.cell(i, 5).font = severity_font(sev)
    ws3.cell(i, 5).alignment = align("center","center")
    if row["gdpr_sensitive"]:
        ws3.cell(i, 4).fill = fill(C["gdpr_light"])
        ws3.cell(i, 4).font = font(bold=True, color=C["gdpr_purple"])

# Conditional formatting — colour scale on null %
null_pct_col = "C"
ws3.conditional_formatting.add(
    f"{null_pct_col}5:{null_pct_col}{4+len(df_nulls)}",
    ColorScaleRule(start_type="num", start_value=0,  start_color=C["light_green"],
                   mid_type="num",   mid_value=5,    mid_color="FFEB9C",
                   end_type="num",   end_value=15,   end_color=C["light_red"])
)

# ══════════════════════════════════════════════════════════════════════════════
# SHEET 4 — DUPLICATE RECORDS
# ══════════════════════════════════════════════════════════════════════════════
ws4 = wb.create_sheet("4. Duplicate Records")
ws4.sheet_view.showGridLines = False
ws4.sheet_properties.tabColor = C["red"]

write_title_block(ws4, "DUPLICATE RECORD DETECTION",
    "Exact duplicates (same customer_id) and near-duplicates (same name+email, different ID)")

# — Exact duplicates section —
ws4.cell(4, 1, "EXACT DUPLICATES").font = font(bold=True, size=13, color=C["red"])
ws4.row_dimensions[4].height = 22

df_ex = R["exact_duplicates"]
h_ex = ["Customer ID","First Name","Last Name","Email","Phone","DOB","Country","Occurrences","Severity","Remediation"]
w_ex = [14,14,14,30,18,14,10,14,12,50]
header_row(ws4, 5, h_ex, w_ex, bg=C["red"])

for i, (_, row) in enumerate(df_ex.iterrows(), 6):
    alt = (i % 2 == 0)
    data_row(ws4, i, [
        row["customer_id"], row["first_name"], row["last_name"],
        row["email"], row["phone"], row["date_of_birth"],
        row["country_code"], int(row["occurrence_count"]),
        row["severity"], row["remediation"],
    ], alt=alt)
    ws4.cell(i, 9).fill = severity_fill(row["severity"])
    ws4.cell(i, 9).font = severity_font(row["severity"])

# — Near-duplicates section —
nd_start = 6 + len(df_ex) + 2
ws4.cell(nd_start, 1, "NEAR-DUPLICATES (Same Name + Email, Different Customer ID)").font = font(bold=True, size=13, color=C["orange"])

df_nd = R["near_duplicates"].head(200)  # cap at 200 for readability
h_nd = ["Normalised First","Normalised Last","Normalised Email","ID Count","Customer IDs","Earliest Reg","Severity","Remediation"]
w_nd = [16,16,32,10,40,14,12,50]
header_row(ws4, nd_start+1, h_nd, w_nd, bg=C["orange"])

for i, (_, row) in enumerate(df_nd.iterrows(), nd_start+2):
    alt = (i % 2 == 0)
    data_row(ws4, i, [
        row["norm_first"], row["norm_last"], row["norm_email"],
        int(row["id_count"]), row["customer_ids"], row["earliest_reg"],
        row["severity"], row["remediation"],
    ], alt=alt)
    ws4.cell(i, 7).fill = severity_fill(row["severity"])
    ws4.cell(i, 7).font = severity_font(row["severity"])

# ══════════════════════════════════════════════════════════════════════════════
# SHEET 5 — EMAIL VALIDATION
# ══════════════════════════════════════════════════════════════════════════════
ws5 = wb.create_sheet("5. Email Validation")
ws5.sheet_view.showGridLines = False
ws5.sheet_properties.tabColor = C["blue"]

write_title_block(ws5, "EMAIL FORMAT VALIDATION",
    "GDPR-sensitive field — regex validation against RFC 5322 pattern")

# Summary pivot
ws5.cell(4, 1, "SUMMARY PIVOT").font = font(bold=True, size=13, color=C["dark_navy"])
h5s = ["Email Issue Type","Count","% of Non-Null","GDPR Sensitive","Severity","Remediation Action"]
w5s = [28, 10, 18, 16, 12, 60]
header_row(ws5, 5, h5s, w5s)

email_sum = R["email_validation"].sort_values("count", ascending=False)
for i, (_, row) in enumerate(email_sum.iterrows(), 6):
    alt = (i % 2 == 0)
    data_row(ws5, i, [
        row["email_issue"], int(row["count"]),
        f"{row['pct_of_non_null']}%",
        "YES" if row["gdpr_sensitive"] else "No",
        row["severity"], row["remediation"],
    ], alt=alt)
    ws5.cell(i, 5).fill = severity_fill(row["severity"])
    ws5.cell(i, 5).font = severity_font(row["severity"])

# Flagged rows sample
flag_start = 6 + len(email_sum) + 2
ws5.cell(flag_start, 1, "FLAGGED EMAIL RECORDS (Sample — first 300)").font = font(bold=True, size=13, color=C["red"])
df_ef = R["email_flagged_rows"].head(300)
h5f = ["Customer ID","Email Value","Issue Detected"]
w5f = [16, 40, 30]
header_row(ws5, flag_start+1, h5f, w5f, bg=C["red"])
for i, (_, row) in enumerate(df_ef.iterrows(), flag_start+2):
    alt = (i % 2 == 0)
    data_row(ws5, i, [row["customer_id"], row["email"], row["email_status"]], alt=alt)
    ws5.cell(i, 3).fill = fill(C["light_red"])

# ══════════════════════════════════════════════════════════════════════════════
# SHEET 6 — PHONE VALIDATION
# ══════════════════════════════════════════════════════════════════════════════
ws6 = wb.create_sheet("6. Phone Validation")
ws6.sheet_view.showGridLines = False
ws6.sheet_properties.tabColor = C["blue"]

write_title_block(ws6, "PHONE NUMBER FORMAT VALIDATION",
    "GDPR-sensitive field — E.164 standard validation (+[country][number])")

ws6.cell(4, 1, "SUMMARY PIVOT").font = font(bold=True, size=13, color=C["dark_navy"])
h6s = ["Phone Issue Type","Count","% of Non-Null","GDPR Sensitive","Severity","Remediation Action"]
w6s = [32, 10, 18, 16, 12, 60]
header_row(ws6, 5, h6s, w6s)

phone_sum = R["phone_validation"].sort_values("count", ascending=False)
for i, (_, row) in enumerate(phone_sum.iterrows(), 6):
    alt = (i % 2 == 0)
    data_row(ws6, i, [
        row["phone_issue"], int(row["count"]),
        f"{row['pct_of_non_null']}%",
        "YES" if row["gdpr_sensitive"] else "No",
        row["severity"], row["remediation"],
    ], alt=alt)
    ws6.cell(i, 5).fill = severity_fill(row["severity"])
    ws6.cell(i, 5).font = severity_font(row["severity"])

flag6_start = 6 + len(phone_sum) + 2
ws6.cell(flag6_start, 1, "FLAGGED PHONE RECORDS (Sample — first 300)").font = font(bold=True, size=13, color=C["red"])
df_pf = R["phone_flagged_rows"].head(300)
h6f = ["Customer ID","Phone Value","Issue Detected"]
w6f = [16, 30, 36]
header_row(ws6, flag6_start+1, h6f, w6f, bg=C["red"])
for i, (_, row) in enumerate(df_pf.iterrows(), flag6_start+2):
    alt = (i % 2 == 0)
    data_row(ws6, i, [row["customer_id"], row["phone"], row["phone_status"]], alt=alt)
    ws6.cell(i, 3).fill = fill(C["light_yellow"])

# ══════════════════════════════════════════════════════════════════════════════
# SHEET 7 — DATE ISSUES
# ══════════════════════════════════════════════════════════════════════════════
ws7 = wb.create_sheet("7. Date Issues")
ws7.sheet_view.showGridLines = False
ws7.sheet_properties.tabColor = C["orange"]

write_title_block(ws7, "DATE FORMAT & LOGIC VALIDATION",
    "Checks: ISO 8601 compliance, future dates, impossible ages, underage flags")

ws7.cell(4, 1, "ISSUE SUMMARY PIVOT").font = font(bold=True, size=13, color=C["dark_navy"])
h7s = ["Field","Issue Type","Severity","Count"]
w7s = [22, 40, 14, 10]
header_row(ws7, 5, h7s, w7s)

date_sum = R["date_issue_summary"]
for i, (_, row) in enumerate(date_sum.iterrows(), 6):
    alt = (i % 2 == 0)
    data_row(ws7, i, [row["field"], row["issue"], row["severity"], int(row["count"])], alt=alt)
    ws7.cell(i, 3).fill = severity_fill(row["severity"])
    ws7.cell(i, 3).font = severity_font(row["severity"])

det_start = 6 + len(date_sum) + 2
ws7.cell(det_start, 1, "FLAGGED DATE RECORDS (Sample — first 400)").font = font(bold=True, size=13, color=C["red"])
df_di = R["date_issues"].head(400)
h7d = ["Customer ID","Field","Value","Detected Format","Issue","GDPR Sensitive","Severity","Remediation"]
w7d = [14,20,18,26,36,16,12,50]
header_row(ws7, det_start+1, h7d, w7d, bg=C["orange"])
for i, (_, row) in enumerate(df_di.iterrows(), det_start+2):
    alt = (i % 2 == 0)
    data_row(ws7, i, [
        row["customer_id"], row["field"], row["value"],
        row["detected_fmt"], row["issue"],
        "YES" if row["gdpr_sensitive"] else "No",
        row["severity"], row["remediation"],
    ], alt=alt)
    ws7.cell(i, 7).fill = severity_fill(row["severity"])
    ws7.cell(i, 7).font = severity_font(row["severity"])

# ══════════════════════════════════════════════════════════════════════════════
# SHEET 8 — COUNTRY CODE ISSUES
# ══════════════════════════════════════════════════════════════════════════════
ws8 = wb.create_sheet("8. Country Code Issues")
ws8.sheet_view.showGridLines = False
ws8.sheet_properties.tabColor = C["mid_grey"]

write_title_block(ws8, "COUNTRY CODE REFERENCE VALIDATION",
    "Validates against ISO 3166-1 alpha-2 standard; flags non-standard / garbage values")

ws8.cell(4, 1, "INVALID CODE FREQUENCY").font = font(bold=True, size=13, color=C["dark_navy"])
h8s = ["Invalid Country Code","Occurrence Count","% of Total Rows"]
w8s = [26, 20, 20]
header_row(ws8, 5, h8s, w8s)

cc_sum = R["country_code_summary"]
for i, (_, row) in enumerate(cc_sum.iterrows(), 6):
    alt = (i % 2 == 0)
    pct_v = round(100 * row["invalid_count"] / TOTAL_ROWS, 2)
    data_row(ws8, i, [row["country_code"], int(row["invalid_count"]), f"{pct_v}%"], alt=alt)
    ws8.cell(i, 1).fill = fill(C["light_red"])

det8_start = 6 + len(cc_sum) + 2
ws8.cell(det8_start, 1, "FLAGGED RECORDS (Sample — first 300)").font = font(bold=True, size=13, color=C["red"])
df_cc_flag = R["country_code_issues"].head(300)
h8d = ["Customer ID","Country Code","Country Name","Issue Type","Severity","Remediation"]
w8d = [14, 16, 22, 30, 12, 60]
header_row(ws8, det8_start+1, h8d, w8d, bg=C["mid_grey"])
for i, (_, row) in enumerate(df_cc_flag.iterrows(), det8_start+2):
    alt = (i % 2 == 0)
    data_row(ws8, i, [
        row["customer_id"], row["country_code"], row["country_name"],
        row["issue_type"], row["severity"], row["remediation"],
    ], alt=alt)
    ws8.cell(i, 5).fill = severity_fill(row["severity"])
    ws8.cell(i, 5).font = severity_font(row["severity"])

# ══════════════════════════════════════════════════════════════════════════════
# SHEET 9 — NUMERIC RANGE VIOLATIONS
# ══════════════════════════════════════════════════════════════════════════════
ws9 = wb.create_sheet("9. Numeric Violations")
ws9.sheet_view.showGridLines = False
ws9.sheet_properties.tabColor = C["red"]

write_title_block(ws9, "NUMERIC RANGE & BUSINESS RULE VIOLATIONS",
    "Checks: negative values, impossible order counts, outlier lifetime values")

ws9.cell(4, 1, "ISSUE SUMMARY").font = font(bold=True, size=13, color=C["dark_navy"])
h9s = ["Issue Type","Count","Severity"]
w9s = [40, 10, 14]
header_row(ws9, 5, h9s, w9s)

num_sum = R["numeric_issue_summary"]
for i, (_, row) in enumerate(num_sum.iterrows(), 6):
    alt = (i % 2 == 0)
    sev = "HIGH" if "Negative" in row["issue"] else "MEDIUM"
    data_row(ws9, i, [row["issue"], int(row["count"]), sev], alt=alt)
    ws9.cell(i, 3).fill = severity_fill(sev)
    ws9.cell(i, 3).font = severity_font(sev)

det9_start = 6 + len(num_sum) + 2
ws9.cell(det9_start, 1, "FLAGGED RECORDS").font = font(bold=True, size=13, color=C["red"])
df_nf = R["numeric_issues"]
h9d = ["Customer ID","Lifetime Value","Num Orders","Issue","Severity","Remediation"]
w9d = [14, 18, 14, 40, 12, 60]
header_row(ws9, det9_start+1, h9d, w9d, bg=C["red"])
for i, (_, row) in enumerate(df_nf.iterrows(), det9_start+2):
    alt = (i % 2 == 0)
    data_row(ws9, i, [
        row["customer_id"], row["lifetime_value"], int(row["num_orders"]),
        row["issue"], row["severity"], row["remediation"],
    ], alt=alt)
    ws9.cell(i, 5).fill = severity_fill(row["severity"])
    ws9.cell(i, 5).font = severity_font(row["severity"])

# ══════════════════════════════════════════════════════════════════════════════
# SHEET 10 — WHITESPACE / CASE ANOMALIES
# ══════════════════════════════════════════════════════════════════════════════
ws10 = wb.create_sheet("10. Whitespace & Case")
ws10.sheet_view.showGridLines = False
ws10.sheet_properties.tabColor = C["mid_grey"]

write_title_block(ws10, "WHITESPACE & CASE ANOMALY DETECTION",
    "Detects leading/trailing spaces and ALL-CAPS inconsistencies in name fields")

ws10.cell(4, 1, "ISSUE SUMMARY").font = font(bold=True, size=13, color=C["dark_navy"])
h10s = ["Issue Type","Count","Severity"]
w10s = [50, 10, 14]
header_row(ws10, 5, h10s, w10s)

ws_sum = R["whitespace_issue_summary"]
for i, (_, row) in enumerate(ws_sum.iterrows(), 6):
    alt = (i % 2 == 0)
    data_row(ws10, i, [row["issue"], int(row["count"]), "LOW"], alt=alt)
    ws10.cell(i, 3).fill = severity_fill("LOW")

det10_start = 6 + len(ws_sum) + 2
ws10.cell(det10_start, 1, "FLAGGED RECORDS (Sample — first 300)").font = font(bold=True, size=13, color=C["orange"])
df_wf = R["whitespace_issues"].head(300)
h10d = ["Customer ID","First Name","Last Name","Issue","Severity","Remediation"]
w10d = [14, 22, 22, 50, 12, 50]
header_row(ws10, det10_start+1, h10d, w10d, bg=C["mid_grey"])
for i, (_, row) in enumerate(df_wf.iterrows(), det10_start+2):
    alt = (i % 2 == 0)
    data_row(ws10, i, [
        row["customer_id"], row["first_name"], row["last_name"],
        row["issue"], row["severity"], row["remediation"],
    ], alt=alt)
    ws10.cell(i, 5).fill = severity_fill(row["severity"])
    ws10.cell(i, 5).font = severity_font(row["severity"])

# ══════════════════════════════════════════════════════════════════════════════
# SHEET 11 — GDPR RISK INVENTORY
# ══════════════════════════════════════════════════════════════════════════════
ws11 = wb.create_sheet("11. GDPR Risk Inventory")
ws11.sheet_view.showGridLines = False
ws11.sheet_properties.tabColor = C["gdpr_purple"]

write_title_block(ws11, "GDPR RISK FIELD INVENTORY",
    "Flagged PII / sensitive fields per GDPR Art. 4(1) — with controls and retention guidance",
    row=1)

# GDPR legend
ws11.cell(4, 1, "GDPR RISK LEGEND").font = font(bold=True, size=11, color=C["gdpr_purple"])
legend = [
    ("CRITICAL", "Direct identifier — uniquely identifies a natural person"),
    ("HIGH",     "Quasi-identifier or online identifier — can re-identify when combined"),
]
for j, (level, desc) in enumerate(legend, 5):
    ws11.cell(j, 1, level).fill = severity_fill(level)
    ws11.cell(j, 1).font = severity_font(level)
    ws11.cell(j, 1).alignment = align("center","center")
    ws11.cell(j, 2, desc).font = font()
    ws11.cell(j, 2).alignment = align("left","center")

h11 = ["Field","GDPR Category","Rationale","Null Count","Null %",
       "Format Issues","Risk Level","Recommended Control","Retention Recommendation"]
w11 = [16, 28, 44, 12, 10, 14, 14, 54, 44]
header_row(ws11, 8, h11, w11, bg=C["gdpr_purple"])

df_gdpr = R["gdpr_inventory"]
for i, (_, row) in enumerate(df_gdpr.iterrows(), 9):
    alt = (i % 2 == 0)
    data_row(ws11, i, [
        row["field"], row["gdpr_category"], row["rationale"],
        int(row["null_count"]), f"{row['null_pct']}%",
        int(row["format_issues"]), row["risk_level"],
        row["recommended_control"], row["retention_recommendation"],
    ], alt=alt)
    ws11.cell(i, 7).fill = severity_fill(row["risk_level"])
    ws11.cell(i, 7).font = severity_font(row["risk_level"])
    ws11.cell(i, 7).alignment = align("center","center")
    # Highlight entire row for GDPR fields
    for c in range(1, 10):
        ws11.cell(i, c).fill = fill(C["gdpr_light"]) if not alt else fill("F3E5F5")

# ══════════════════════════════════════════════════════════════════════════════
# SHEET 12 — REMEDIATION ROADMAP
# ══════════════════════════════════════════════════════════════════════════════
ws12 = wb.create_sheet("12. Remediation Roadmap")
ws12.sheet_view.showGridLines = False
ws12.sheet_properties.tabColor = C["green"]

write_title_block(ws12, "REMEDIATION ROADMAP — PRIORITISED ACTION PLAN",
    "SQL-based remediation scripts, ownership assignments, and implementation timeline")

roadmap = [
    # (Priority, Sprint, Category, Issue, SQL Remediation, Owner, Effort, Impact)
    ("P1","Sprint 1","Exact Duplicates",
     "128 duplicate customer_id groups",
     "DELETE FROM customers WHERE rowid NOT IN (SELECT MIN(rowid) FROM customers GROUP BY customer_id);",
     "Data Engineering","Low","HIGH — data integrity"),
    ("P1","Sprint 1","NULL — national_id",
     "403 null national IDs (GDPR critical field)",
     "UPDATE customers SET national_id = NULL WHERE national_id IN ('nan',''); -- then flag for re-collection",
     "Data Governance","Low","CRITICAL — GDPR compliance"),
    ("P1","Sprint 1","NULL — email",
     "402 null emails (direct identifier)",
     "UPDATE customers SET email = NULL WHERE email IN ('nan',''); ALTER TABLE customers ADD CONSTRAINT chk_email_not_null CHECK (email IS NOT NULL);",
     "Data Engineering","Low","HIGH — comms & GDPR"),
    ("P1","Sprint 1","Future Registration Dates",
     "50 records with future registration_date",
     "UPDATE customers SET registration_date = NULL WHERE registration_date > DATE('now'); -- add CHECK constraint",
     "Data Engineering","Low","HIGH — data integrity"),
    ("P1","Sprint 1","Negative Numeric Values",
     "80 negative lifetime_value, 39 negative num_orders",
     "UPDATE customers SET lifetime_value = ABS(lifetime_value) WHERE lifetime_value < 0;\nUPDATE customers SET num_orders = 0 WHERE num_orders < 0;",
     "Data Engineering","Low","HIGH — analytics accuracy"),
    ("P2","Sprint 2","Email Format Issues",
     "401 invalid email formats",
     "-- Step 1: trim spaces\nUPDATE customers SET email = TRIM(REPLACE(email,' ','')) WHERE email LIKE '% %';\n-- Step 2: flag irrecoverable\nUPDATE customers SET email_quality_flag = 'INVALID' WHERE email NOT LIKE '%@%.%';",
     "Data Engineering","Medium","HIGH — deliverability & GDPR"),
    ("P2","Sprint 2","Phone Format Normalisation",
     "579 non-E.164 phone numbers",
     "-- Normalise digits-only: prepend country code from country_code field\nUPDATE customers SET phone = '+1' || phone WHERE country_code='US' AND phone NOT LIKE '+%' AND LENGTH(phone)=10;\n-- Strip dashes/spaces\nUPDATE customers SET phone = REPLACE(REPLACE(phone,'-',''),' ','') WHERE phone LIKE '%-%' OR phone LIKE '% %';",
     "Data Engineering","Medium","MEDIUM — comms quality"),
    ("P2","Sprint 2","Date Format Standardisation",
     "388 non-ISO date formats in date_of_birth",
     "-- Requires application-layer parsing; example for MM/DD/YYYY:\nUPDATE customers SET date_of_birth = SUBSTR(date_of_birth,7,4)||'-'||SUBSTR(date_of_birth,1,2)||'-'||SUBSTR(date_of_birth,4,2) WHERE date_of_birth LIKE '__/__/____';",
     "Data Engineering","Medium","HIGH — age calculations & GDPR"),
    ("P2","Sprint 2","Near-Duplicate Merging",
     "132 near-duplicate groups",
     "-- Identify via: SELECT * FROM customers WHERE (first_name,last_name,email) IN (SELECT first_name,last_name,email FROM customers GROUP BY 1,2,3 HAVING COUNT(*)>1);\n-- Merge using MDM golden record rules",
     "Data Governance + Engineering","High","HIGH — customer 360 accuracy"),
    ("P3","Sprint 3","Invalid Country Codes",
     "591 invalid/unknown country codes",
     "-- Attempt recovery from country_name:\nUPDATE customers SET country_code = 'US' WHERE country_name='United States' AND country_code NOT IN ('US','GB','DE','FR','CA','AU','NL','SE','NO','DK','IT','ES','PL','BR','IN');\n-- Default remainder to 'XX'\nUPDATE customers SET country_code = 'XX' WHERE country_code NOT IN ('US','GB','DE','FR','CA','AU','NL','SE','NO','DK','IT','ES','PL','BR','IN');",
     "Data Engineering","Medium","MEDIUM — geo analytics"),
    ("P3","Sprint 3","Whitespace & Case Normalisation",
     "593 whitespace/case anomalies in name fields",
     "UPDATE customers SET first_name = TRIM(first_name), last_name = TRIM(last_name);\n-- Apply INITCAP equivalent via application layer or UDF",
     "Data Engineering","Low","LOW — display quality"),
    ("P3","Sprint 3","GDPR — Encryption & Masking",
     "8 PII fields require encryption/masking controls",
     "-- Implement column-level encryption for: email, phone, national_id, date_of_birth, ip_address\n-- Use AES-256 at rest; tokenise for analytics pipelines\n-- Mask last 4 digits of phone in UI layer",
     "Security + Data Governance","High","CRITICAL — regulatory compliance"),
    ("P3","Sprint 3","Pipeline Constraints",
     "Add DB-level constraints to prevent future issues",
     "ALTER TABLE customers ADD CONSTRAINT chk_ltv_positive CHECK (lifetime_value >= 0);\nALTER TABLE customers ADD CONSTRAINT chk_orders_positive CHECK (num_orders >= 0);\nCREATE UNIQUE INDEX idx_customer_id ON customers(customer_id);\n-- Add email regex check at API ingestion layer",
     "Data Engineering","Medium","HIGH — prevention"),
]

h12 = ["Priority","Sprint","Category","Issue Description","SQL Remediation Script",
       "Owner","Effort","Business Impact"]
w12 = [10, 12, 28, 36, 70, 24, 10, 28]
header_row(ws12, 4, h12, w12, bg=C["dark_navy"])

sprint_colors = {"Sprint 1": C["light_red"], "Sprint 2": C["light_yellow"], "Sprint 3": C["light_green"]}
priority_bg   = {"P1": "FCE4D6", "P2": "FFEB9C", "P3": "E2EFDA"}

for i, r in enumerate(roadmap, 5):
    pri, sprint, cat, issue, sql_script, owner, effort, impact = r
    alt = (i % 2 == 0)
    data_row(ws12, i, [pri, sprint, cat, issue, sql_script, owner, effort, impact], alt=alt)
    ws12.cell(i, 1).fill = fill(priority_bg.get(pri, C["white"]))
    ws12.cell(i, 1).font = font(bold=True)
    ws12.cell(i, 1).alignment = align("center","center")
    ws12.cell(i, 2).fill = fill(sprint_colors.get(sprint, C["white"]))
    ws12.cell(i, 5).font = Font(name="Courier New", size=9)
    ws12.cell(i, 5).alignment = align("left","top", wrap=True)
    ws12.row_dimensions[i].height = 60

# Sprint legend
leg_row = 5 + len(roadmap) + 2
ws12.cell(leg_row, 1, "SPRINT LEGEND").font = font(bold=True, size=11)
ws12.cell(leg_row+1, 1, "Sprint 1").fill = fill(C["light_red"])
ws12.cell(leg_row+1, 2, "Immediate fixes — data integrity & GDPR critical").font = font()
ws12.cell(leg_row+2, 1, "Sprint 2").fill = fill(C["light_yellow"])
ws12.cell(leg_row+2, 2, "Format standardisation & deduplication").font = font()
ws12.cell(leg_row+3, 1, "Sprint 3").fill = fill(C["light_green"])
ws12.cell(leg_row+3, 2, "Reference data, constraints & security controls").font = font()

# ── Final formatting pass — freeze panes, zoom, print area ───────────────────
for ws in wb.worksheets:
    ws.freeze_panes = "A4"
    ws.sheet_view.zoomScale = 90

# ── Save workbook ─────────────────────────────────────────────────────────────
OUT_PATH = "/home/ubuntu/dq_framework/DQ_Audit_Report_Customer_Dataset.xlsx"
wb.save(OUT_PATH)
print(f"\n✓ Excel audit report saved to:\n  {OUT_PATH}")
print(f"  Sheets: {[s.title for s in wb.worksheets]}")
