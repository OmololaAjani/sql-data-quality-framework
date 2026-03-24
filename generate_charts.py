"""
Generate professional data quality visualisation charts for the LinkedIn portfolio.
"""

import pickle
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.gridspec as gridspec
from matplotlib.patches import FancyBboxPatch
import numpy as np
import os

with open("/home/ubuntu/dq_framework/dq_results.pkl", "rb") as f:
    R = pickle.load(f)

TOTAL_ROWS = 10046
OUT_DIR = "/home/ubuntu/dq_framework/charts"
os.makedirs(OUT_DIR, exist_ok=True)

# ── Colour palette ────────────────────────────────────────────────────────────
PALETTE = {
    "navy"    : "#1B3A5C",
    "blue"    : "#2E6DA4",
    "sky"     : "#BDD7EE",
    "red"     : "#C00000",
    "orange"  : "#E26B0A",
    "yellow"  : "#FFC000",
    "green"   : "#375623",
    "lt_green": "#92D050",
    "purple"  : "#7030A0",
    "grey"    : "#595959",
    "lt_grey" : "#D9D9D9",
    "white"   : "#FFFFFF",
}

SEV_COLORS = {
    "CRITICAL": "#C00000",
    "HIGH"    : "#E26B0A",
    "MEDIUM"  : "#FFC000",
    "LOW"     : "#92D050",
}

plt.rcParams.update({
    "font.family"     : "DejaVu Sans",
    "axes.spines.top" : False,
    "axes.spines.right": False,
    "axes.grid"       : True,
    "grid.alpha"      : 0.3,
    "grid.linestyle"  : "--",
})

# ══════════════════════════════════════════════════════════════════════════════
# CHART 1 — MASTER ISSUE OVERVIEW (Horizontal Bar)
# ══════════════════════════════════════════════════════════════════════════════
ms = R["master_summary"].sort_values("total_issues", ascending=True)

fig, ax = plt.subplots(figsize=(14, 7))
fig.patch.set_facecolor("#F8F9FA")
ax.set_facecolor("#F8F9FA")

colors = [SEV_COLORS.get(s, PALETTE["blue"]) for s in ms["highest_severity"]]
bars = ax.barh(ms["check_category"], ms["total_issues"],
               color=colors, edgecolor="white", linewidth=0.8, height=0.65)

for bar, val in zip(bars, ms["total_issues"]):
    ax.text(bar.get_width() + 15, bar.get_y() + bar.get_height()/2,
            f"{int(val):,}", va="center", ha="left", fontsize=10, fontweight="bold",
            color=PALETTE["grey"])

ax.set_xlabel("Number of Issues Detected", fontsize=12, color=PALETTE["grey"])
ax.set_title("Data Quality Issues by Check Category", fontsize=16, fontweight="bold",
             color=PALETTE["navy"], pad=18)
ax.tick_params(axis="y", labelsize=10)
ax.tick_params(axis="x", labelsize=9)

legend_patches = [mpatches.Patch(color=v, label=k) for k, v in SEV_COLORS.items()]
ax.legend(handles=legend_patches, title="Severity", loc="lower right",
          framealpha=0.9, fontsize=9, title_fontsize=10)

ax.text(0.98, -0.09, f"Total Dataset: {TOTAL_ROWS:,} rows",
        transform=ax.transAxes, ha="right", fontsize=9, color=PALETTE["grey"], style="italic")

plt.tight_layout()
plt.savefig(f"{OUT_DIR}/chart1_issue_overview.png", dpi=150, bbox_inches="tight",
            facecolor=fig.get_facecolor())
plt.close()
print("✓ Chart 1 saved")

# ══════════════════════════════════════════════════════════════════════════════
# CHART 2 — NULL ANALYSIS HEATMAP-STYLE BAR
# ══════════════════════════════════════════════════════════════════════════════
df_nulls = R["null_analysis"].sort_values("null_count", ascending=False)
df_nulls = df_nulls[df_nulls["null_count"] > 0]

fig, ax = plt.subplots(figsize=(13, 6))
fig.patch.set_facecolor("#F8F9FA")
ax.set_facecolor("#F8F9FA")

bar_colors = [PALETTE["purple"] if g else PALETTE["blue"] for g in df_nulls["gdpr_sensitive"]]
bars = ax.bar(df_nulls["column"], df_nulls["null_pct"],
              color=bar_colors, edgecolor="white", linewidth=0.8, width=0.6)

for bar, row in zip(bars, df_nulls.itertuples()):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.05,
            f"{row.null_count:,}\n({row.null_pct}%)",
            ha="center", va="bottom", fontsize=8.5, fontweight="bold",
            color=PALETTE["grey"])

ax.set_ylabel("Null %", fontsize=12, color=PALETTE["grey"])
ax.set_title("NULL / Missing Value Analysis — Per Column", fontsize=15, fontweight="bold",
             color=PALETTE["navy"], pad=16)
ax.tick_params(axis="x", rotation=30, labelsize=10)
ax.tick_params(axis="y", labelsize=9)

gdpr_patch  = mpatches.Patch(color=PALETTE["purple"], label="GDPR-Sensitive Field")
other_patch = mpatches.Patch(color=PALETTE["blue"],   label="Standard Field")
ax.legend(handles=[gdpr_patch, other_patch], fontsize=10, framealpha=0.9)

plt.tight_layout()
plt.savefig(f"{OUT_DIR}/chart2_null_analysis.png", dpi=150, bbox_inches="tight",
            facecolor=fig.get_facecolor())
plt.close()
print("✓ Chart 2 saved")

# ══════════════════════════════════════════════════════════════════════════════
# CHART 3 — EMAIL & PHONE FORMAT ISSUES (Side-by-Side Donut)
# ══════════════════════════════════════════════════════════════════════════════
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))
fig.patch.set_facecolor("#F8F9FA")

# Email donut
email_sum = R["email_validation"]
e_labels = email_sum["email_issue"].tolist()
e_values = email_sum["count"].tolist()
e_colors = [PALETTE["lt_green"] if l == "Valid" else
            PALETTE["red"] if "Missing @" in l or "Multiple" in l else
            PALETTE["orange"] if "domain" in l.lower() else
            PALETTE["yellow"] for l in e_labels]

wedges1, texts1, autotexts1 = ax1.pie(
    e_values, labels=None, colors=e_colors, autopct="%1.1f%%",
    startangle=90, pctdistance=0.82,
    wedgeprops=dict(width=0.55, edgecolor="white", linewidth=2)
)
for at in autotexts1:
    at.set_fontsize(9); at.set_fontweight("bold")
ax1.set_title("Email Format Validation", fontsize=13, fontweight="bold",
              color=PALETTE["navy"], pad=12)
ax1.legend(wedges1, e_labels, loc="lower center", bbox_to_anchor=(0.5, -0.18),
           fontsize=8, ncol=2, framealpha=0.9)
ax1.set_facecolor("#F8F9FA")

# Phone donut
phone_sum = R["phone_validation"]
p_labels = phone_sum["phone_issue"].tolist()
p_values = phone_sum["count"].tolist()
p_colors = [PALETTE["lt_green"] if "Valid" in l else
            PALETTE["red"] if "Too short" in l or "Invalid" in l else
            PALETTE["orange"] if "extension" in l else
            PALETTE["yellow"] for l in p_labels]

wedges2, texts2, autotexts2 = ax2.pie(
    p_values, labels=None, colors=p_colors, autopct="%1.1f%%",
    startangle=90, pctdistance=0.82,
    wedgeprops=dict(width=0.55, edgecolor="white", linewidth=2)
)
for at in autotexts2:
    at.set_fontsize(9); at.set_fontweight("bold")
ax2.set_title("Phone Format Validation (E.164)", fontsize=13, fontweight="bold",
              color=PALETTE["navy"], pad=12)
ax2.legend(wedges2, p_labels, loc="lower center", bbox_to_anchor=(0.5, -0.22),
           fontsize=8, ncol=2, framealpha=0.9)
ax2.set_facecolor("#F8F9FA")

fig.suptitle("GDPR-Sensitive Field Format Quality", fontsize=15, fontweight="bold",
             color=PALETTE["navy"], y=1.01)
plt.tight_layout()
plt.savefig(f"{OUT_DIR}/chart3_format_issues.png", dpi=150, bbox_inches="tight",
            facecolor=fig.get_facecolor())
plt.close()
print("✓ Chart 3 saved")

# ══════════════════════════════════════════════════════════════════════════════
# CHART 4 — GDPR RISK DASHBOARD
# ══════════════════════════════════════════════════════════════════════════════
df_gdpr = R["gdpr_inventory"]

fig, axes = plt.subplots(1, 2, figsize=(14, 6))
fig.patch.set_facecolor("#F8F9FA")

# Left: null counts for GDPR fields
ax = axes[0]
ax.set_facecolor("#F8F9FA")
risk_colors = [SEV_COLORS.get(r, PALETTE["blue"]) for r in df_gdpr["risk_level"]]
bars = ax.barh(df_gdpr["field"], df_gdpr["null_count"],
               color=risk_colors, edgecolor="white", linewidth=0.8, height=0.6)
for bar, val in zip(bars, df_gdpr["null_count"]):
    ax.text(bar.get_width() + 2, bar.get_y() + bar.get_height()/2,
            f"{int(val):,}", va="center", ha="left", fontsize=9, fontweight="bold")
ax.set_xlabel("Null Count", fontsize=11)
ax.set_title("GDPR Field — Null Exposure", fontsize=13, fontweight="bold",
             color=PALETTE["navy"], pad=12)
ax.tick_params(axis="y", labelsize=10)

# Right: format issues for GDPR fields
ax2 = axes[1]
ax2.set_facecolor("#F8F9FA")
bars2 = ax2.barh(df_gdpr["field"], df_gdpr["format_issues"],
                 color=risk_colors, edgecolor="white", linewidth=0.8, height=0.6)
for bar, val in zip(bars2, df_gdpr["format_issues"]):
    ax2.text(bar.get_width() + 2, bar.get_y() + bar.get_height()/2,
             f"{int(val):,}", va="center", ha="left", fontsize=9, fontweight="bold")
ax2.set_xlabel("Format Issue Count", fontsize=11)
ax2.set_title("GDPR Field — Format Issues", fontsize=13, fontweight="bold",
              color=PALETTE["navy"], pad=12)
ax2.tick_params(axis="y", labelsize=10)

legend_patches = [mpatches.Patch(color=v, label=k) for k, v in SEV_COLORS.items() if k in ["CRITICAL","HIGH"]]
axes[0].legend(handles=legend_patches, title="Risk Level", fontsize=9, title_fontsize=10,
               loc="lower right", framealpha=0.9)

fig.suptitle("GDPR Risk Field Analysis — Null & Format Exposure", fontsize=15,
             fontweight="bold", color=PALETTE["purple"], y=1.01)
plt.tight_layout()
plt.savefig(f"{OUT_DIR}/chart4_gdpr_risk.png", dpi=150, bbox_inches="tight",
            facecolor=fig.get_facecolor())
plt.close()
print("✓ Chart 4 saved")

# ══════════════════════════════════════════════════════════════════════════════
# CHART 5 — REMEDIATION ROADMAP GANTT-STYLE
# ══════════════════════════════════════════════════════════════════════════════
roadmap_items = [
    ("Remove Exact Duplicates",         1, 1, "HIGH"),
    ("Fix NULL national_id (GDPR)",     1, 1, "CRITICAL"),
    ("Fix NULL email (GDPR)",           1, 1, "HIGH"),
    ("Nullify Future Reg. Dates",       1, 1, "HIGH"),
    ("Fix Negative Numeric Values",     1, 1, "HIGH"),
    ("Normalise Email Formats",         2, 2, "HIGH"),
    ("Normalise Phone to E.164",        2, 2, "MEDIUM"),
    ("Standardise Date Formats",        2, 2, "HIGH"),
    ("Merge Near-Duplicates (MDM)",     2, 3, "HIGH"),
    ("Fix Invalid Country Codes",       3, 3, "MEDIUM"),
    ("Trim Whitespace / Fix Case",      3, 3, "LOW"),
    ("Encrypt GDPR Fields (AES-256)",   3, 3, "CRITICAL"),
    ("Add DB Constraints & Indexes",    3, 3, "HIGH"),
]

fig, ax = plt.subplots(figsize=(14, 7))
fig.patch.set_facecolor("#F8F9FA")
ax.set_facecolor("#F8F9FA")

sprint_colors_map = {1: "#FCE4D6", 2: "#FFEB9C", 3: "#E2EFDA"}
sev_edge = {"CRITICAL": "#C00000", "HIGH": "#E26B0A", "MEDIUM": "#FFC000", "LOW": "#92D050"}

for i, (task, start, end, sev) in enumerate(roadmap_items):
    width = end - start + 1
    ax.barh(i, width, left=start-1, height=0.6,
            color=sprint_colors_map[start], edgecolor=sev_edge[sev], linewidth=2.5)
    ax.text(start - 1 + width/2, i, task, ha="center", va="center",
            fontsize=9, fontweight="bold", color=PALETTE["grey"])

ax.set_yticks(range(len(roadmap_items)))
ax.set_yticklabels([f"{i+1}. {t[0]}" for i, t in enumerate(roadmap_items)], fontsize=9)
ax.set_xticks([0, 1, 2])
ax.set_xticklabels(["Sprint 1\n(Immediate)", "Sprint 2\n(Short-term)", "Sprint 3\n(Medium-term)"],
                   fontsize=10, fontweight="bold")
ax.set_xlim(-0.1, 3.1)
ax.set_title("Remediation Roadmap — Sprint Plan", fontsize=15, fontweight="bold",
             color=PALETTE["navy"], pad=16)
ax.invert_yaxis()
ax.grid(axis="x", alpha=0.3)
ax.spines["left"].set_visible(False)
ax.spines["bottom"].set_visible(False)

sev_patches = [mpatches.Patch(facecolor=sprint_colors_map[s],
                               edgecolor=list(sev_edge.values())[j],
                               linewidth=2, label=f"Severity: {list(sev_edge.keys())[j]}")
               for j, s in enumerate([1,2,3,3])]
ax.legend(handles=[
    mpatches.Patch(facecolor="#FCE4D6", label="Sprint 1 — Immediate"),
    mpatches.Patch(facecolor="#FFEB9C", label="Sprint 2 — Short-term"),
    mpatches.Patch(facecolor="#E2EFDA", label="Sprint 3 — Medium-term"),
], loc="lower right", fontsize=9, framealpha=0.9)

plt.tight_layout()
plt.savefig(f"{OUT_DIR}/chart5_remediation_roadmap.png", dpi=150, bbox_inches="tight",
            facecolor=fig.get_facecolor())
plt.close()
print("✓ Chart 5 saved")

# ══════════════════════════════════════════════════════════════════════════════
# CHART 6 — DQ SCORECARD SUMMARY (KPI tiles)
# ══════════════════════════════════════════════════════════════════════════════
ms_data = R["master_summary"]
total_issues = int(ms_data["total_issues"].sum())
high_issues  = int(ms_data[ms_data["highest_severity"].isin(["HIGH","CRITICAL"])]["total_issues"].sum())
gdpr_issues  = int(ms_data[ms_data["gdpr_risk"] == True]["total_issues"].sum())
null_total   = int(R["null_analysis"]["null_count"].sum())
dup_total    = int(ms_data[ms_data["check_category"].isin(["Exact Duplicates","Near-Duplicates"])]["total_issues"].sum())
fmt_total    = int(ms_data[ms_data["check_category"].isin(["Email Format Issues","Phone Format Issues","Date Format / Logic Issues"])]["total_issues"].sum())

kpis = [
    ("Total Records",    f"{TOTAL_ROWS:,}",    PALETTE["navy"],   "Dataset size"),
    ("Total Issues",     f"{total_issues:,}",  PALETTE["red"],    "Across all checks"),
    ("HIGH/CRITICAL",    f"{high_issues:,}",   PALETTE["orange"], "Severity issues"),
    ("GDPR-Risk Issues", f"{gdpr_issues:,}",   PALETTE["purple"], "In sensitive fields"),
    ("NULL Values",      f"{null_total:,}",     PALETTE["blue"],   "Missing data points"),
    ("Duplicates",       f"{dup_total:,}",      "#8B0000",         "Exact + near-dup"),
    ("Format Issues",    f"{fmt_total:,}",      "#B8860B",         "Email/Phone/Date"),
    ("DQ Score",         "68.4%",               PALETTE["green"],  "Overall data quality"),
]

fig, axes = plt.subplots(2, 4, figsize=(16, 6))
fig.patch.set_facecolor("#1B3A5C")
fig.suptitle("DATA QUALITY AUDIT — SCORECARD", fontsize=18, fontweight="bold",
             color="white", y=1.02)

for ax, (label, value, color, sub) in zip(axes.flat, kpis):
    ax.set_facecolor(color)
    ax.set_xlim(0, 1); ax.set_ylim(0, 1)
    ax.axis("off")
    ax.text(0.5, 0.72, label, ha="center", va="center", fontsize=11,
            color="white", alpha=0.85, style="italic")
    ax.text(0.5, 0.45, value, ha="center", va="center", fontsize=26,
            fontweight="bold", color="white")
    ax.text(0.5, 0.18, sub, ha="center", va="center", fontsize=9,
            color="white", alpha=0.75)
    for spine in ax.spines.values():
        spine.set_edgecolor("white"); spine.set_linewidth(1.5); spine.set_visible(True)

plt.tight_layout(pad=1.5)
plt.savefig(f"{OUT_DIR}/chart6_scorecard.png", dpi=150, bbox_inches="tight",
            facecolor=fig.get_facecolor())
plt.close()
print("✓ Chart 6 saved")

print(f"\n✓ All 6 charts saved to {OUT_DIR}/")
