"""
extract_builtup_proportion.py
─────────────────────────────
Google Earth Engine (Python API) script to extract the annual mean
proportion of built-up area within a 5 km buffer for each site listed
in data/sites_list_eu.csv.

Data source: Dynamic World V1 (Google / World Resources Institute)
  - 'built' class label value = 6
  - Annual composite built-up probability is computed from all
    available scenes within each calendar year.
  - Available from 2015-06-27 onward.

Outputs (written to the same directory as this script):
  • builtup_proportion.csv  – wide table: Site | X | Y | Type | 2015 … 2025
  • builtup_proportion_trends.png  – multi-panel trend figure
  • builtup_proportion_trends.pdf  – same figure in PDF

Requirements:
  pip install earthengine-api pandas matplotlib
  earthengine authenticate          # run once in a terminal
"""

# ──────────────────────────────────────────────────────────────────────────────
# 0. Imports
# ──────────────────────────────────────────────────────────────────────────────
import os
import time
import math
import warnings
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")                 # non-interactive backend
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import matplotlib.cm as cm
from matplotlib.colors import TwoSlopeNorm
from matplotlib.backends.backend_pdf import PdfPages
import ee

warnings.filterwarnings("ignore")

# ──────────────────────────────────────────────────────────────────────────────
# 1. Authenticate & initialise GEE
# ──────────────────────────────────────────────────────────────────────────────
print("Authenticating with Google Earth Engine …")
try:
    ee.Initialize()
    print("  ✓ GEE initialised (existing credentials).")
except Exception:
    print("  No stored credentials – launching browser authentication …")
    ee.Authenticate()
    ee.Initialize()
    print("  ✓ GEE initialised after authentication.")

# ──────────────────────────────────────────────────────────────────────────────
# 2. Configuration
# ──────────────────────────────────────────────────────────────────────────────
SCRIPT_DIR   = os.path.dirname(os.path.abspath(__file__))
DATA_CSV     = os.path.join(SCRIPT_DIR, "data", "sites_list_eu.csv")
OUT_CSV      = os.path.join(SCRIPT_DIR, "builtup_proportion.csv")
OUT_PNG      = os.path.join(SCRIPT_DIR, "builtup_proportion_trends.png")
OUT_PDF      = os.path.join(SCRIPT_DIR, "builtup_proportion_trends.pdf")

BUFFER_M     = 5_000          # 5 km buffer radius
YEARS        = list(range(2015, 2026))   # 2015 … 2025 inclusive
BUILT_CLASS  = 6              # Dynamic World label index for "built"

# Dynamic World V1 collection
DW_COLLECTION = "GOOGLE/DYNAMICWORLD/V1"

# ──────────────────────────────────────────────────────────────────────────────
# 3. Load site coordinates
# ──────────────────────────────────────────────────────────────────────────────
sites = pd.read_csv(DATA_CSV)
# Remove any blank trailing rows
sites = sites.dropna(subset=["X", "Y"]).reset_index(drop=True)
print(f"\nLoaded {len(sites)} sites from {DATA_CSV}")

# ──────────────────────────────────────────────────────────────────────────────
# 4. Helper – compute built-up proportion for one site × one year
# ──────────────────────────────────────────────────────────────────────────────

def builtup_proportion(lon: float, lat: float, year: int):
    """
    Returns the mean proportion of built-up pixels within a 5 km circular
    buffer around (lon, lat) for the given calendar year.

    Strategy:
      1. Filter Dynamic World to the calendar year.
      2. Use the 'built' probability band (continuous 0-1) → mean composite.
      3. Reduce by mean over the buffered region.

    Returns None if no images are available (e.g. 2015 partial coverage).
    """
    point  = ee.Geometry.Point([lon, lat])
    buffer = point.buffer(BUFFER_M)

    # Annual composite of built-up probability
    dw = (
        ee.ImageCollection(DW_COLLECTION)
        .filterBounds(buffer)
        .filterDate(f"{year}-01-01", f"{year}-12-31")
        .select("built")          # continuous probability band
    )

    # Return None when no scenes available
    count = dw.size().getInfo()
    if count == 0:
        return None

    # Mean annual composite, then spatial mean over buffer
    composite = dw.mean()
    stats = composite.reduceRegion(
        reducer  = ee.Reducer.mean(),
        geometry = buffer,
        scale    = 10,            # Dynamic World native resolution
        maxPixels= 1e9
    )
    val = stats.getInfo().get("built")
    return val  # float in [0, 1] or None

# ──────────────────────────────────────────────────────────────────────────────
# 5. Extract values – loop over sites and years
# ──────────────────────────────────────────────────────────────────────────────
print("\nExtracting built-up proportions (this may take several minutes) …\n")

records = []
total   = len(sites) * len(YEARS)
done    = 0

for _, row in sites.iterrows():
    site_name = row["Site"]
    lon       = float(row["X"])
    lat       = float(row["Y"])
    rec       = {
        "Site": site_name,
        "X":    lon,
        "Y":    lat,
        "Type": row.get("Type", ""),
        "Cont": row.get("Cont", ""),
    }

    for year in YEARS:
        done += 1
        try:
            val = builtup_proportion(lon, lat, year)
        except Exception as exc:
            print(f"  [WARN] {site_name} {year}: {exc}")
            val = None

        rec[str(year)] = round(val, 6) if val is not None else None

        pct = done / total * 100
        print(f"  [{pct:5.1f}%] {site_name:15s} {year}  →  "
              f"{rec[str(year)]:.4f}"
              if rec[str(year)] is not None
              else f"  [{pct:5.1f}%] {site_name:15s} {year}  →  N/A")

        # Brief pause to avoid GEE rate-limit
        time.sleep(0.1)

    records.append(rec)

# ──────────────────────────────────────────────────────────────────────────────
# 6. Save output table
# ──────────────────────────────────────────────────────────────────────────────
df = pd.DataFrame(records)
df.to_csv(OUT_CSV, index=False)
print(f"\n✓ Table saved → {OUT_CSV}")

# ──────────────────────────────────────────────────────────────────────────────
# 7. Climate-stripes heatmap (anomaly relative to 2024 baseline)
# ──────────────────────────────────────────────────────────────────────────────
print("Generating climate-stripes heatmap …")

BASELINE_YEAR = 2024

# ── 7a. Build the anomaly matrix (sites × years) ──────────────────────────────
year_cols = [str(y) for y in YEARS]

# Sort sites: group by Type so same-type sites cluster together
type_order = ["Freshwater", "River", "Marine"]
df["_type_order"] = df["Type"].apply(
    lambda t: type_order.index(t) if t in type_order else len(type_order)
)
df_sorted = df.sort_values(["_type_order", "Site"]).reset_index(drop=True)

# Extract raw proportion matrix
raw_matrix = df_sorted[year_cols].values.astype(float)   # shape: (n_sites, n_years)

# Baseline column index
baseline_idx = year_cols.index(str(BASELINE_YEAR))
baseline_col = raw_matrix[:, baseline_idx][:, np.newaxis]   # (n_sites, 1)

# Anomaly = value − 2024 value  (positive → redder; negative → bluer)
anom_matrix = raw_matrix - baseline_col

# Symmetric colour limit: max absolute anomaly across all sites/years
vlim = np.nanmax(np.abs(anom_matrix))
vlim = max(vlim, 1e-6)   # avoid zero range

# ── 7b. Colour palettes per site type ────────────────────────────────────────
type_label_colors = {
    "Freshwater": "#1565C0",   # deep blue
    "Marine":     "#00695C",   # deep teal
    "River":      "#558B2F",   # dark green
}
default_label_color = "#616161"

# ── 7c. Figure layout ─────────────────────────────────────────────────────────
n_sites = len(df_sorted)
n_years = len(YEARS)

# Allocate room for a bottom colorbar via gridspec
fig = plt.figure(figsize=(max(10, n_years * 0.9), max(6, n_sites * 0.45) + 1.2))
gs  = fig.add_gridspec(
    2, 1,
    height_ratios=[n_sites, 1],
    hspace=0.25,
)
ax_heat = fig.add_subplot(gs[0])
ax_cbar = fig.add_subplot(gs[1])

# ── 7d. Draw heatmap cells ────────────────────────────────────────────────────

cmap = cm.RdBu_r
norm = TwoSlopeNorm(vmin=-vlim, vcenter=0, vmax=vlim)

cell_h = 0.85   # cell height in data coordinates (rows are 0-indexed)

for r, (_, site_row) in enumerate(df_sorted.iterrows()):
    for c, yr in enumerate(YEARS):
        val = anom_matrix[r, c]
        if np.isnan(val):
            face = "#DDDDDD"
            ec   = "none"
        else:
            face = cmap(norm(val))
            ec   = "none"
        rect = plt.Rectangle(
            [c - 0.5, r - cell_h / 2],    # (x, y) of bottom-left corner
            1.0, cell_h,                   # width, height
            facecolor=face, edgecolor=ec, linewidth=0,
        )
        ax_heat.add_patch(rect)

        # Annotate with the raw proportion (%) in each cell
        raw_val = raw_matrix[r, c]
        if not np.isnan(raw_val):
            text_color = "white" if abs(val) > vlim * 0.55 else "#333333"
            ax_heat.text(
                c, r,
                f"{raw_val * 100:.1f}",
                ha="center", va="center",
                fontsize=6.5, color=text_color, fontweight="normal",
            )

# ── 7e. Axes formatting ───────────────────────────────────────────────────────
ax_heat.set_xlim(-0.5, n_years - 0.5)
ax_heat.set_ylim(-0.5, n_sites - 0.5)
ax_heat.invert_yaxis()   # top site = first row

ax_heat.set_xticks(range(n_years))
ax_heat.set_xticklabels([str(y) for y in YEARS], fontsize=9)
ax_heat.xaxis.set_tick_params(length=0)
ax_heat.set_xlabel("Year", fontsize=10, labelpad=6)

# Y-axis: site names coloured by type
ax_heat.set_yticks(range(n_sites))
y_labels = []
for _, site_row in df_sorted.iterrows():
    y_labels.append(site_row["Site"])
ax_heat.set_yticklabels(y_labels, fontsize=8)

for tick_label, (_, site_row) in zip(
    ax_heat.get_yticklabels(), df_sorted.iterrows()
):
    tick_label.set_color(
        type_label_colors.get(site_row["Type"], default_label_color)
    )
    tick_label.set_fontweight("semibold")

ax_heat.tick_params(axis="y", length=0)

# Highlight the 2024 baseline column with a border
base_c = baseline_idx
rect_base = plt.Rectangle(
    [base_c - 0.5, -0.5], 1, n_sites,
    fill=False, edgecolor="#333333", linewidth=1.8, zorder=5,
)
ax_heat.add_patch(rect_base)

# Thin horizontal lines to separate site-type groups
prev_type = None
for r, (_, site_row) in enumerate(df_sorted.iterrows()):
    t = site_row["Type"]
    if prev_type is not None and t != prev_type:
        ax_heat.axhline(r - 0.5, color="#555555", linewidth=1.2, zorder=6)
    prev_type = t

ax_heat.set_title(
    f"Built-up Area Proportion (5 km buffer) — anomaly from {BASELINE_YEAR} baseline",
    fontsize=11, fontweight="bold", pad=10,
)

# Thin border around the whole heatmap
for spine in ax_heat.spines.values():
    spine.set_visible(True)
    spine.set_linewidth(0.6)
    spine.set_color("#AAAAAA")

# ── 7f. Colorbar ──────────────────────────────────────────────────────────────
sm = cm.ScalarMappable(cmap=cmap, norm=norm)
sm.set_array([])
cbar = fig.colorbar(sm, cax=ax_cbar, orientation="horizontal")
cbar.set_label(
    f"Δ Built-up proportion vs {BASELINE_YEAR}  (percentage points × 100)",
    fontsize=9,
)
cbar.ax.xaxis.set_major_formatter(
    mticker.FuncFormatter(lambda x, _: f"{x * 100:+.1f}")
)
cbar.ax.tick_params(labelsize=8)

# ── 7g. Type legend (left of heat axis) ──────────────────────────────────────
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

# ── 7h. Save ──────────────────────────────────────────────────────────────────
fig.savefig(OUT_PNG, dpi=150, bbox_inches="tight")
print(f"✓ PNG saved  → {OUT_PNG}")

with PdfPages(OUT_PDF) as pdf:
    pdf.savefig(fig, bbox_inches="tight")
print(f"✓ PDF saved  → {OUT_PDF}")

plt.close(fig)
print("\nDone! All outputs are in:", SCRIPT_DIR)
