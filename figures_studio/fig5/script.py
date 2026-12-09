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
from q1_figure_kit import OI, apply_style, style_axes, add_clean_lateral_callout, export_figure, place_panel_top_legend

apply_style(preset="ieee_journal", base_font=9.5, title_font=10.5, tick_font=9.0, legend_font=9.0)

csv_path = OUT / "plot_data.csv"
rows = list(csv.DictReader(csv_path.open(encoding="utf-8")))
pa_fd = [r for r in rows if r["panel"] == "a" and r["label"] == "False-descent diff"]
pa_ob = [r for r in rows if r["panel"] == "a" and r["label"] == "Final-obj diff"]
pb = [r for r in rows if r["panel"] == "b"]

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.25, 3.30), gridspec_kw={"width_ratios": [1.05, 1.25]}, constrained_layout=True)

# Panel (a): Matched-budget safety-progress trade-off (AQDC - FIXED)
conds = [r["margin_or_cond"] for r in pa_fd]
fd_m = np.array([float(r["val"]) for r in pa_fd])
fd_lo = fd_m - np.array([float(r["ci_low"]) for r in pa_fd])
fd_hi = np.array([float(r["ci_high"]) for r in pa_fd]) - fd_m
ob_m = np.array([float(r["val"]) for r in pa_ob])

x = np.arange(len(conds))
w = 0.34
ax1.axhline(0.0, color=OI["slate"], linewidth=1.0)
ax1.bar(x - w / 2, fd_m, width=w, yerr=[fd_lo, fd_hi], capsize=4, color=OI["blue"], edgecolor=OI["black"], linewidth=0.7, label=r"$\Delta$ False-descent (favors AQDC)")
ax1.bar(x + w / 2, ob_m, width=w, color=OI["vermilion"], edgecolor=OI["black"], linewidth=0.7, label=r"$\Delta$ Final objective (favors FIXED)")

for i in range(len(x)):
    ax1.text(x[i] - w / 2, fd_m[i] - fd_lo[i] - 0.07, f"{fd_m[i]:+.3f}", ha="center", va="top", fontsize=9.0, fontweight="bold", color=OI["blue"])
    ax1.text(x[i] + w / 2, ob_m[i] + 0.06, f"{ob_m[i]:+.4f}", ha="center", va="bottom", fontsize=9.0, fontweight="bold", color=OI["vermilion"])

ax1.set_xticks(x)
ax1.set_xticklabels(conds, fontsize=9.0)
ax1.set_ylim(-1.95, 1.32)
ax1.set_ylabel("AQDC minus FIXED difference", fontsize=9.5)
ax1.set_title("(a) Safety\u2013Progress Trade-Off (Table IV)", fontsize=10.0, pad=6)
style_axes(ax1, grid="major")
ax1.xaxis.grid(False)

# Panel (b): Sequential sample-complexity lower bound (Theorem 6 / Eq. lower) vs 256-shot cap
delta = 0.05
kl_val = (1.0 - delta) * np.log((1.0 - delta) / delta) + delta * np.log(delta / (1.0 - delta))
a_grid = np.linspace(0.02, 0.21, 220)
n_bound = kl_val / (a_grid * np.log((1.0 + a_grid) / (1.0 - a_grid)))

ax2.plot(a_grid, n_bound, color=OI["blue"], linewidth=2.1, label=r"Theorem lower bound ($\delta=0.05$)")
ax2.axhline(256.0, color=OI["vermilion"], linestyle="--", linewidth=1.4, label="Per-arm shot cap (256 shots)")

a_pts = np.array([0.02, 0.05, 0.10, 0.125, 0.175, 0.200])
n_pts = kl_val / (a_pts * np.log((1.0 + a_pts) / (1.0 - a_pts)))
ax2.scatter(a_pts, n_pts, marker="D", s=46, color=OI["gold"], edgecolor=OI["black"], linewidth=0.7, zorder=5, label="Tested margins ($a = \\gamma - \\beta$)")

add_clean_lateral_callout(
    ax2,
    xy=(0.05, n_pts[1]),
    xytext=(0.135, 1300),
    text=r"Small margins ($a \leq 0.05$)" + "\nexceed 256-shot bound",
    color=OI["slate"],
    side="right",
    ha="center",
    shrinkB=7.0,
    fontsize=8.6,
    bold=False,
)

ax2.set_yscale("log")
ax2.set_xlim(0.012, 0.218)
ax2.set_ylim(20, 12000)
ax2.set_xlabel(r"Effective bias margin $a = \gamma - \beta$", fontsize=9.5)
ax2.set_ylabel("Min. expected shots per arm", fontsize=9.5)
ax2.set_title("(b) Sequential Sign-Testing Shot Bound", fontsize=10.0, pad=6)
style_axes(ax2, grid="major")
ax2.xaxis.grid(False)

place_panel_top_legend(ax1, ncol=1, fontsize=8.5, title_above=False)
place_panel_top_legend(ax2, ncol=2, fontsize=8.5, title_above=False)
export_figure(
    fig,
    OUT,
    "fig5",
    overleaf_pdf=PAPER_DIR / "overleaf_package" / "fig5.pdf",
    source_csvs=[csv_path],
    preset="ieee_journal",
    notes="Matched-budget safety-progress trade-off (Table IV) and sequential sample-complexity lower bound vs 256-shot cap",
)
