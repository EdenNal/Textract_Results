"""Draw every figure whose data changed in the revision (run after the other rebuild scripts).

Files are named by figure number in the REVISED manuscript and saved to
figures/revised/ at 400 dpi and at most 7.5 inches wide.
Usage: python analysis/revised_figures.py
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
TS = ROOT / "data/timeseries/rebuilt"
INT = ROOT / "data/analysis_intermediates/rebuilt"
OUT = ROOT / "figures/revised"
MANUAL, TEXTRACT, INK, MUTED = "#257de0", "#f47230", "#191919", "#666666"
plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "Liberation Sans"], "font.size": 8,
    "axes.titlesize": 9, "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.labelcolor": MUTED,
    "axes.edgecolor": "#bbbbbb", "axes.spines.top": False, "axes.spines.right": False,
    "xtick.color": MUTED, "ytick.color": MUTED, "text.color": INK, "axes.titlecolor": INK,
    "legend.frameon": False, "figure.dpi": 100, "savefig.dpi": 400,
})
YEAR_TICKS = ([1, 27, 53, 79, 105, 131, 156], ["1", "27", "53", "79", "105", "131", "156"])


def save(fig, n):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"Fig{n}.png")
    plt.close(fig)


def fig_distances(mism):
    d = mism.dropna(subset=["levenshtein"]).copy()
    d["levenshtein"] = d["levenshtein"].astype(int)
    n = d["levenshtein"].clip(upper=6).value_counts().reindex(range(1, 7), fill_value=0)
    fig, ax = plt.subplots(figsize=(4.8, 3), layout="constrained")
    bars = ax.bar(["1", "2", "3", "4", "5", "6 or more"], n, color=MANUAL, width=0.6)
    ax.bar_label(bars, [f"{v:,}" for v in n], padding=2)
    ax.set(xlabel="Levenshtein distance", ylabel="Mismatched cells")
    save(fig, 2)
    rel = d["levenshtein"] / d["reference"].astype(str).str.len()
    n = np.histogram(rel, bins=[0, .25, .5, .75, 1, 1.5, 1e9])[0]
    # bins are closed on the left; the exact value 1 is counted on its own below
    one = int((rel == 1).sum())
    labels = ["under 0.25", "0.25 to\nunder 0.5", "0.5 to\nunder 0.75", "0.75 to\nunder 1", "exactly 1", "over 1"]
    n = [n[0], n[1], n[2], n[3], one, int((rel > 1).sum())]
    fig, ax = plt.subplots(figsize=(4.8, 3), layout="constrained")
    bars = ax.bar(labels, n, color=MANUAL, width=0.6)
    ax.bar_label(bars, [f"{v:,}" for v in n], padding=2)
    ax.set(xlabel="Levenshtein distance divided by reference length", ylabel="Mismatched cells")
    save(fig, 3)


def fig_row_sums(rows, disease, number):
    d = rows[(rows.source == "textract") & (rows.disease == disease) & rows.total.notna()].copy()
    d["difference"] = d.total - d.province_sum
    huge = d[d.difference.abs() > 1000]
    d = d[d.difference.abs() <= 1000]
    fig, ax = plt.subplots(figsize=(5.2, 2.9), layout="constrained")
    ax.axhline(0, color="#bbbbbb", lw=0.8, zorder=0)
    ax.scatter(d.row, d.difference, s=14, color=MANUAL, edgecolor="white", linewidth=0.4)
    for y in (52.5, 104.5):
        ax.axvline(y, color="#dddddd", lw=0.8, zorder=0)
    for x, t in ((26, "1956"), (78, "1957"), (130, "1958")):
        ax.text(x, 1.0, t, transform=ax.get_xaxis_transform(), ha="center", va="bottom", color=MUTED)
    ax.set_xticks(*YEAR_TICKS)
    ax.set(xlabel="Week (1 = first week of 1956)", ylabel="Printed total minus sum\nof provinces (cases)")
    save(fig, number)
    for _, r in huge.iterrows():
        print(f"Fig {number}: not drawn, off scale: row {r.row}, difference {int(r.difference)}")


def fig_series(m, a, c, diseases, number):
    fig, axes = plt.subplots(len(diseases), 1, figsize=(7.2, 4.4), sharex=True, layout="constrained")
    for ax, d in zip(axes, diseases):
        ax.plot(m.Row, m[d], color=MANUAL, lw=2.6, alpha=0.45, label="Manual reference", solid_capstyle="round")
        ax.plot(a.Row, a[d], color=TEXTRACT, lw=1.1, label="Textract, automated")
        changed = (a[d] != c[d]) & ~(a[d].isna() & c[d].isna())
        ax.scatter(c.Row[changed], c[d][changed], s=20, facecolor="white", edgecolor=INK, linewidth=0.9,
                   zorder=5, label="Value read from the scan")
        ax.set_title(d)
        ax.set_ylabel("Weekly cases")
        ax.set_ylim(bottom=0)
    axes[-1].set_xticks(*YEAR_TICKS)
    axes[-1].set_xlabel("Week (1 = first week of 1956)")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="outside upper right", ncols=3)
    save(fig, number)


def fig_ccf(lags, pair, number):
    d = lags[lags.pair == pair]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.9), sharey=True, layout="constrained")
    for ax, v, t in zip(axes, "AC", ("Version A: automated", "Version C: corrected")):
        x = d[d.version == v]
        ax.axhline(0, color="#bbbbbb", lw=0.8, zorder=0)
        ax.plot(x.lag, x.manual, color=MANUAL, lw=2.6, alpha=0.45, marker="o", ms=4, label="Manual reference")
        ax.plot(x.lag, x.textract, color=TEXTRACT, lw=1.1, marker="o", ms=2.5, label="Textract")
        ax.set_title(t)
        ax.set_xticks(range(-12, 13, 4))
        ax.set_xlabel("Lag (weeks)")
    axes[0].set_ylabel("Cross-correlation")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="outside upper right", ncols=2)
    save(fig, number)


def fig_growth(series, fits, disease, number):
    windows = {1: (34, 64), 2: (94, 126)}
    fig, axes = plt.subplots(1, 3, figsize=(7.5, 2.9), sharey=True, layout="constrained")
    for ax, (v, t) in zip(axes, (("Manual", "Manual reference"), ("A", "Textract, automated"), ("C", "Textract, corrected"))):
        s = series[v]
        f = fits[(fits.disease == disease) & (fits.version == v)].iloc[0]
        for a, b in windows.values():
            ax.axvspan(a, b, color="#eeeeee", zorder=0)
            x = np.arange(a + 1, b + 1)
            total = lambda u: f.K / (1 + np.exp(-f.r * (u - a - f.tinfl)))
            ax.plot(x, total(x) - total(x - 1), color=TEXTRACT, lw=1.8, label="Fitted curve")
        y = s[disease].where(s[disease] > 0)
        ax.scatter(s.Row, y, s=5, color=MANUAL, linewidth=0, label="Weekly cases")
        ax.set_yscale("log")
        ax.set_title(f"{t}\n", fontsize=8.5)
        ax.text(0, 1.02, f"Doubling time {f.Td:.1f} weeks ({f.Td_lo:.1f}, {f.Td_hi:.1f})",
                transform=ax.transAxes, color=MUTED, fontsize=8)
        ax.set_xticks([1, 53, 105, 156])
        ax.set_xlabel("Week")
    axes[0].set_ylabel(f"Weekly {disease} cases (log scale)")
    h, l = axes[0].get_legend_handles_labels()
    keep = dict(zip(l, h))
    fig.legend(keep.values(), keep.keys(), loc="outside lower right", ncols=2)
    save(fig, number)


def main():
    m, a, c = (pd.read_csv(TS / f) for f in ("manual.csv", "textract_automated.csv", "textract_corrected.csv"))
    rows = pd.read_csv(TS / "row_sums.csv")
    mism = pd.read_csv(INT / "mismatches.csv", keep_default_na=False)
    mism["levenshtein"] = pd.to_numeric(mism["levenshtein"], errors="coerce")
    lags, fits = pd.read_csv(INT / "ccf_per_lag.csv"), pd.read_csv(INT / "peaks_and_growth.csv")
    fig_distances(mism)
    fig_row_sums(rows, "Chickenpox", 5)
    fig_row_sums(rows, "Measles", 7)
    fig_series(m, a, c, ["Measles", "Chickenpox"], 8)
    fig_ccf(lags, "Measles vs Chickenpox", 9)
    fig_series(m, a, c, ["Measles", "Meningitis"], 10)
    fig_ccf(lags, "Measles vs Meningitis", 11)
    fig_series(m, a, c, ["Chickenpox", "Mumps"], 12)
    fig_ccf(lags, "Chickenpox vs Mumps", 13)
    fig_growth({"Manual": m, "A": a, "C": c}, fits, "Measles", 14)
    fig_growth({"Manual": m, "A": a, "C": c}, fits, "Chickenpox", 15)
    print("Wrote", len(list(OUT.glob("Fig*.png"))), "figures to", OUT)


if __name__ == "__main__":
    main()
