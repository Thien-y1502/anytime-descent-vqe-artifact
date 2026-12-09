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

fig, ax = plt.subplots(figsize=(4.8, 3.30))
styles = [
    ("0.0", "Bias bound = 0", OI["blue"], "o", "-"),
    ("0.025", "Bias bound = 0.025", OI["gold"], "s", "--"),
    ("0.075", "Bias bound = 0.075", OI["green"], "^", ":"),
]
for bval, lbl, col, mk, ls in styles:
    sub = [r for r in rows if r["bias"] == bval]
    x = np.array([float(r["margin"]) for r in sub])
    y = np.array([float(r["rate"]) for r in sub])
    lo = y - np.array([float(r["ci_low"]) for r in sub])
    hi = np.array([float(r["ci_high"]) for r in sub]) - y
    ax.errorbar(x, y, yerr=[lo, hi], marker=mk, markersize=6.2, linewidth=1.8, linestyle=ls,
                color=col, capsize=3.5, elinewidth=1.1, label=lbl)

ortho_callout(
    ax,
    "All runs abstain\nunder 256-shot cap",
    xy=(0.06, 0.055),
    xytext=(0.08, 0.175),
    color=OI["slate"],
    mode="vh",
    fontsize=9.0,
    bold=False,
)

ax.set_xlim(0.008, 0.212)
ax.set_ylim(-0.04, 0.48)
ax.set_xticks([0.02, 0.05, 0.10, 0.15, 0.20])
ax.set_xlabel("True gradient magnitude", fontsize=9.5)
ax.set_ylabel("Correct sign-certificate rate (80 trials/cell)", fontsize=9.5)
ax.set_title("Sign Certification vs. Margin & Declared Bias", fontsize=10.2, pad=6)
style_axes(ax, grid="major")
ax.xaxis.grid(False)

fig.tight_layout()
place_top_legend(fig, ncol=2, y=1.01, fontsize=8.8)
export_figure(
    fig,
    OUT,
    "fig3",
    overleaf_pdf=PAPER_DIR / "overleaf_package" / "fig3.pdf",
    source_csvs=[csv_path],
    preset="ieee_journal",
    notes="Sign-certificate rate across true gradient margins and declared bias envelopes",
)
