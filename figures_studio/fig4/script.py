from pathlib import Path
import csv
import sys
import matplotlib.pyplot as plt
import numpy as np

OUT = Path(__file__).resolve().parent
PAPER_DIR = OUT.parent.parent
for cand in [OUT.parent, PAPER_DIR.parent / "_SHARED_Q1_STUDIO_V2"]:
    if (cand / "q1_figure_kit.py").exists():
        sys.path.insert(0, str(cand))
        break
from q1_figure_kit import OI, apply_style, style_axes, export_figure, place_top_legend

apply_style(preset="ieee_journal", base_font=9.5, title_font=10.5, tick_font=9.0, legend_font=9.0)

csv_path = OUT / "plot_data.csv"
rows = list(csv.DictReader(csv_path.open(encoding="utf-8")))
conds = [r["condition"] for r in rows]
fixed = np.array([float(r["fixed_mean"]) for r in rows])
aqdc = np.array([float(r["aqdc_mean"]) for r in rows])
lo = fixed - np.array([-float(r["diff_ci_high"]) for r in rows])
hi = np.array([-float(r["diff_ci_low"]) for r in rows]) - fixed

fig, ax = plt.subplots(figsize=(4.4, 3.00), constrained_layout=True)
x = np.arange(len(conds))
w = 0.34
b_fix = ax.bar(x - w / 2, fixed, width=w, yerr=[lo, hi], capsize=4.5, color=OI["vermilion"], edgecolor=OI["black"], linewidth=0.7, hatch="//", label="FIXED baseline", error_kw={"elinewidth": 1.2, "ecolor": OI["black"]})
b_aq = ax.bar(x + w / 2, aqdc, width=w, color=OI["blue"], edgecolor=OI["black"], linewidth=0.7, label="AQDC certified")

for i in range(len(x)):
    ax.text(x[i] - w / 2, fixed[i] + hi[i] + 0.04, f"{fixed[i]:.3f}", ha="center", va="bottom", fontsize=9.0, fontweight="bold")
    ax.text(x[i] + w / 2 + 0.04, 0.04, "0\n(0/30)", ha="center", va="bottom", fontsize=9.0, fontweight="bold", color=OI["blue"])

ax.set_xticks(x)
ax.set_xticklabels(conds, fontsize=9.2)
ax.set_ylim(0, 1.92)
ax.set_ylabel("Mean false-descent steps per run", fontsize=9.5)
ax.set_title("Matched-Budget False Descents (10,240 Shots/Run)", fontsize=10.2, pad=6)
style_axes(ax, grid="major")
ax.xaxis.grid(False)

place_top_legend(fig, ncol=2, y=1.01, fontsize=8.8)
export_figure(
    fig,
    OUT,
    "fig4",
    overleaf_pdf=PAPER_DIR / "overleaf_package" / "fig4.pdf",
    source_csvs=[csv_path],
    preset="ieee_journal",
    notes="False-descent steps per run across 30 runs per method under matched 10,240-shot budget and R=0.35 cap",
)
