"""
plot_builtup_heatmap.py
───────────────────────
Standalone plotting script — no GEE connection required.

Reads the CSV table produced by extract_builtup_proportion.py and generates
a climate-stripes heatmap showing the annual built-up area proportion for
each site, relative to a 2024 baseline.

Usage:
    python plot_builtup_heatmap.py
    python plot_builtup_heatmap.py --input path/to/builtup_proportion.csv
    python plot_builtup_heatmap.py --input builtup_proportion.csv --baseline 2023

Input CSV expected columns:
    Site, X, Y, Type, Cont, 2015, 2016, ..., 2025

Outputs (written next to the input CSV):
    builtup_proportion_trends.png
    builtup_proportion_trends.pdf

Requirements:
    pip install pandas numpy matplotlib
"""

# ──────────────────────────────────────────────────────────────────────────────
# Imports
# ──────────────────────────────────────────────────────────────────────────────
import os
import argparse
import warnings
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import matplotlib.cm as cm
from matplotlib.colors import TwoSlopeNorm
from matplotlib.backends.backend_pdf import PdfPages

warnings.filterwarnings("ignore")

# ──────────────────────────────────────────────────────────────────────────────
# CLI arguments
# ──────────────────────────────────────────────────────────────────────────────
def parse_args():
    parser = argparse.ArgumentParser(
        description="Plot built-up area heatmap from extracted CSV table."
    )
    parser.add_argument(
        "--input", "-i",
        default=None,
        help=(
            "Path to the input CSV (default: builtup_proportion.csv "
            "in the same directory as this script)."
        ),
    )
    parser.add_argument(
        "--baseline", "-b",
        type=int,
        default=2024,
        help="Baseline year for the anomaly colour scale (default: 2024).",
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=150,
        help="Output PNG resolution in DPI (default: 150).",
    )
    parser.add_argument(
        "--exclude-types", "-e",
        nargs="+",
        default=[],
        metavar="TYPE",
        help=(
            "Site type(s) to exclude from the figure. "
            "Case-insensitive. E.g.: --exclude-types Marine "
            "or --exclude-types Marine River"
        ),
    )
    return parser.parse_args()


# ──────────────────────────────────────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────────────────────────────────────
def main():
    args = parse_args()

    # ── Resolve paths ─────────────────────────────────────────────────────────
    script_dir = os.path.dirname(os.path.abspath(__file__))

    if args.input is None:
        in_csv = os.path.join(script_dir, "builtup_proportion.csv")
    else:
        in_csv = os.path.abspath(args.input)

    out_dir = os.path.dirname(in_csv)
    out_png = os.path.join(out_dir, "builtup_proportion_trends.png")
    out_pdf = os.path.join(out_dir, "builtup_proportion_trends.pdf")

    baseline_year = args.baseline

    # ── Load CSV ──────────────────────────────────────────────────────────────
    if not os.path.isfile(in_csv):
        raise FileNotFoundError(
            f"Input CSV not found: {in_csv}\n"
            "Run extract_builtup_proportion.py first, or specify --input."
        )

    df = pd.read_csv(in_csv)
    df = df.dropna(subset=["X", "Y"]).reset_index(drop=True)
    print(f"Loaded {len(df)} sites from: {in_csv}")

    # ── Exclude unwanted site types ───────────────────────────────────────────
    exclude_types = [t.strip().capitalize() for t in args.exclude_types]
    if exclude_types:
        before = len(df)
        df = df[~df["Type"].str.strip().str.capitalize().isin(exclude_types)].reset_index(drop=True)
        print(f"Excluded types : {', '.join(exclude_types)} "
              f"({before - len(df)} sites removed, {len(df)} remaining)")
    if df.empty:
        raise ValueError("No sites remain after applying --exclude-types filter.")

    # Detect year columns automatically (any column that is a 4-digit year)
    year_cols = sorted(
        [c for c in df.columns if c.isdigit() and len(c) == 4],
        key=int,
    )
    years = [int(y) for y in year_cols]

    if not year_cols:
        raise ValueError(
            "No year columns found in the CSV. "
            "Expected columns like '2015', '2016', ..., '2025'."
        )
    if str(baseline_year) not in year_cols:
        raise ValueError(
            f"Baseline year {baseline_year} not found among CSV columns: "
            f"{year_cols}. Use --baseline to choose a different year."
        )

    print(f"Years detected : {years[0]} – {years[-1]}")
    print(f"Baseline year  : {baseline_year}")

    # ── Sort sites by type ────────────────────────────────────────────────────
    type_order = ["Freshwater", "River", "Marine"]
    df["_type_order"] = df["Type"].apply(
        lambda t: type_order.index(t) if t in type_order else len(type_order)
    )
    df_sorted = df.sort_values(["_type_order", "Site"]).reset_index(drop=True)

    # ── Build anomaly matrix ──────────────────────────────────────────────────
    raw_matrix  = df_sorted[year_cols].values.astype(float)   # (n_sites, n_years)
    base_idx    = year_cols.index(str(baseline_year))
    baseline_col = raw_matrix[:, base_idx][:, np.newaxis]
    anom_matrix = raw_matrix - baseline_col

    vlim = np.nanmax(np.abs(anom_matrix))
    vlim = max(float(vlim), 1e-6)

    # ── Colour palettes ───────────────────────────────────────────────────────
    type_label_colors = {
        "Freshwater": "#1565C0",
        "Marine":     "#00695C",
        "River":      "#558B2F",
    }
    default_label_color = "#616161"

    # ── Figure layout ─────────────────────────────────────────────────────────
    n_sites = len(df_sorted)
    n_years = len(years)

    fig = plt.figure(
        figsize=(max(10, n_years * 0.9), max(6, n_sites * 0.45) + 1.2)
    )
    gs = fig.add_gridspec(
        2, 1,
        height_ratios=[n_sites, 1],
        hspace=0.25,
    )
    ax_heat = fig.add_subplot(gs[0])
    ax_cbar = fig.add_subplot(gs[1])

    # ── Draw heatmap cells ────────────────────────────────────────────────────
    cmap = cm.RdBu_r
    norm = TwoSlopeNorm(vmin=-vlim, vcenter=0, vmax=vlim)
    cell_h = 0.85

    for r, (_, site_row) in enumerate(df_sorted.iterrows()):
        for c, yr in enumerate(years):
            val = anom_matrix[r, c]
            face = "#DDDDDD" if np.isnan(val) else cmap(norm(val))
            rect = plt.Rectangle(
                [c - 0.5, r - cell_h / 2],
                1.0, cell_h,
                facecolor=face, edgecolor="none", linewidth=0,
            )
            ax_heat.add_patch(rect)

            # Raw proportion label
            raw_val = raw_matrix[r, c]
            if not np.isnan(raw_val):
                text_color = "white" if (not np.isnan(val) and abs(val) > vlim * 0.55) else "#333333"
                ax_heat.text(
                    c, r,
                    f"{raw_val * 100:.1f}",
                    ha="center", va="center",
                    fontsize=6.5, color=text_color,
                )

    # ── Axes formatting ───────────────────────────────────────────────────────
    ax_heat.set_xlim(-0.5, n_years - 0.5)
    ax_heat.set_ylim(-0.5, n_sites - 0.5)
    ax_heat.invert_yaxis()

    ax_heat.set_xticks(range(n_years))
    ax_heat.set_xticklabels([str(y) for y in years], fontsize=9)
    ax_heat.xaxis.set_tick_params(length=0)
    ax_heat.set_xlabel("Year", fontsize=10, labelpad=6)

    ax_heat.set_yticks(range(n_sites))
    ax_heat.set_yticklabels(
        [row["Site"] for _, row in df_sorted.iterrows()],
        fontsize=8,
    )
    for tick_label, (_, site_row) in zip(
        ax_heat.get_yticklabels(), df_sorted.iterrows()
    ):
        tick_label.set_color(
            type_label_colors.get(site_row["Type"], default_label_color)
        )
        tick_label.set_fontweight("semibold")

    ax_heat.tick_params(axis="y", length=0)

    # Baseline column border
    ax_heat.add_patch(plt.Rectangle(
        [base_idx - 0.5, -0.5], 1, n_sites,
        fill=False, edgecolor="#333333", linewidth=1.8, zorder=5,
    ))

    # Group separator lines
    prev_type = None
    for r, (_, site_row) in enumerate(df_sorted.iterrows()):
        t = site_row["Type"]
        if prev_type is not None and t != prev_type:
            ax_heat.axhline(r - 0.5, color="#555555", linewidth=1.2, zorder=6)
        prev_type = t

    ax_heat.set_title(
        f"Built-up Area Proportion (5 km buffer) "
        f"— anomaly from {baseline_year} baseline",
        fontsize=11, fontweight="bold", pad=10,
    )
    for spine in ax_heat.spines.values():
        spine.set_visible(True)
        spine.set_linewidth(0.6)
        spine.set_color("#AAAAAA")

    # ── Colorbar ──────────────────────────────────────────────────────────────
    sm = cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, cax=ax_cbar, orientation="horizontal")
    cbar.set_label(
        f"Δ Built-up proportion vs {baseline_year}  (percentage points × 100)",
        fontsize=9,
    )
    cbar.ax.xaxis.set_major_formatter(
        mticker.FuncFormatter(lambda x, _: f"{x * 100:+.1f}")
    )
    cbar.ax.tick_params(labelsize=8)

    # ── Legend ────────────────────────────────────────────────────────────────
    legend_handles = [
        plt.Line2D([0], [0], marker="s", color="w",
                   markerfacecolor=c, markersize=10, label=t)
        for t, c in type_label_colors.items()
    ]
    ax_heat.legend(
        handles=legend_handles,
        title="Site Type",
        loc="upper left",
        bbox_to_anchor=(1.01, 1.0),
        fontsize=8,
        title_fontsize=9,
        frameon=True,
        borderpad=0.8,
    )

    # ── Save ──────────────────────────────────────────────────────────────────
    fig.savefig(out_png, dpi=args.dpi, bbox_inches="tight")
    print(f"✓ PNG saved → {out_png}")

    with PdfPages(out_pdf) as pdf:
        pdf.savefig(fig, bbox_inches="tight")
    print(f"✓ PDF saved → {out_pdf}")

    plt.close(fig)
    print("\nDone.")


if __name__ == "__main__":
    main()
