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
from q1_figure_kit import OI, apply_style, style_axes, ortho_callout, export_figure, place_top_legend

apply_style(preset="ieee_journal", base_font=9.5, title_font=10.5, tick_font=9.0, legend_font=9.0)

csv_path = OUT / "plot_data.csv"
rows = list(csv.DictReader(csv_path.open(encoding="utf-8")))
methods = [r["method"] for r in rows]
rates = np.array([float(r["noncoverage_rate"]) for r in rows])
lo = rates - np.array([float(r["ci_low"]) for r in rows])
hi = np.array([float(r["ci_high"]) for r in rows]) - rates

fig, ax = plt.subplots(figsize=(4.4, 3.20))
x = np.arange(len(methods))
cols = [OI["blue"], OI["vermilion"]]
bars = ax.bar(x, rates, width=0.50, yerr=[lo, hi], capsize=5, color=cols, edgecolor=OI["black"], linewidth=0.7, error_kw={"elinewidth": 1.3, "ecolor": OI["black"]})
ax.axhline(0.05, color=OI["slate"], linestyle="--", linewidth=1.3, label=r"Nominal risk ($\alpha = 0.05$)")

ax.text(0, rates[0] + hi[0] + 0.003, f"{rates[0]:.4f}\n(25 / 2,000)", ha="center", va="bottom", fontsize=9.0, fontweight="bold")
ax.text(1, rates[1] + hi[1] + 0.003, f"{rates[1]:.4f}\n(122 / 2,000)", ha="center", va="bottom", fontsize=9.0, fontweight="bold")

ortho_callout(
    ax,
    "Exceeds 0.05 nominal",
    xy=(0.74, 0.061),
    xytext=(0.24, 0.058),
    color=OI["vermilion"],
    mode="hv",
    fontsize=9.0,
)

ax.set_xticks(x)
ax.set_xticklabels(methods, fontsize=9.2)
ax.set_ylim(0, 0.094)
ax.set_ylabel("Familywise noncoverage rate", fontsize=9.5)
ax.set_title("Optional-Inspection Coverage (2,000 Trajectories)", fontsize=10.2, pad=6)
style_axes(ax, grid="major")
ax.xaxis.grid(False)

fig.tight_layout()
place_top_legend(fig, ncol=1, y=1.01, fontsize=9.0)
export_figure(
    fig,
    OUT,
    "fig2",
    overleaf_pdf=PAPER_DIR / "overleaf_package" / "fig2.pdf",
    source_csvs=[csv_path],
    preset="ieee_journal",
    notes="Optional-inspection familywise noncoverage across 2,000 trajectories at nominal alpha=0.05",
)
