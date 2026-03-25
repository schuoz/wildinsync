# 🛰️ Built-up Area Extraction — Google Earth Engine (Python)

> Extract the **annual mean proportion of built-up area** within a 5 km buffer around ecological monitoring sites, using the [Dynamic World V1](https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_DYNAMICWORLD_V1) dataset (Google / World Resources Institute).

---

## 📋 Overview

This repository contains two scripts:

| Script | Purpose |
|--------|---------|
| `extract_builtup_proportion.py` | **Step 1** — Queries Google Earth Engine to extract annual built-up proportions → saves a CSV table |
| `plot_builtup_heatmap.py` | **Step 2** — Reads the CSV and generates figures (no GEE required) |

Results are exported as:
- A **wide-format CSV table** (sites × years)
- A **climate-stripes heatmap** (PNG + PDF) showing the anomaly relative to a chosen baseline year — cells coloured red (more built-up) or blue (less built-up)

### Example output figure

| Axis | Meaning |
|------|---------|
| Rows | Monitoring sites grouped by type (Freshwater / River / Marine) |
| Columns | Years 2015 – 2025 |
| Colour | Deviation from the **2024 baseline** (red = increase, blue = decrease) |
| Cell text | Raw built-up proportion (%) |
| Bold column border | Marks the baseline year |

---

## 🗂️ Repository Structure

```
gee/
├── data/
│   └── sites_list_eu.csv           # Input: site coordinates
├── extract_builtup_proportion.py   # Step 1: GEE extraction → CSV
├── plot_builtup_heatmap.py         # Step 2: CSV → figures (standalone)
├── requirements.txt                # Python dependencies
├── .gitignore
├── LICENSE
└── README.md
```

### Input CSV format (`data/sites_list_eu.csv`)

| Column | Description |
|--------|-------------|
| `Site` | Site name |
| `X`    | Longitude (decimal degrees, WGS84) |
| `Y`    | Latitude (decimal degrees, WGS84) |
| `Type` | Site type (`Freshwater`, `Marine`, `River`) |
| `Cont` | Continent / basin identifier |

---

## ⚙️ Requirements

- Python ≥ 3.9
- A **Google Earth Engine account** (free for research: [signup](https://earthengine.google.com/)) — only needed for Step 1

Install Python dependencies:

```bash
pip install -r requirements.txt
```

---

## 🚀 Usage

### Step 1 — Extract data from GEE

#### 1a. Authenticate (first time only)

```bash
earthengine authenticate
```

This opens a browser window — log in with the Google account linked to your GEE project.

#### 1b. Run the extraction

```bash
python extract_builtup_proportion.py
```

Progress is printed for each site × year (~451 API calls for 41 sites × 11 years).
Expected runtime: **5–15 minutes** depending on connection and GEE quota.

**Output:** `builtup_proportion.csv`

---

### Step 2 — Generate figures (no GEE needed)

```bash
python plot_builtup_heatmap.py
```

#### CLI options

| Flag | Short | Default | Description |
|------|-------|---------|-------------|
| `--input PATH` | `-i` | `builtup_proportion.csv` | Path to the input CSV |
| `--baseline YEAR` | `-b` | `2024` | Reference year for the anomaly colour scale |
| `--dpi N` | | `150` | Output PNG resolution |
| `--exclude-types TYPE [TYPE …]` | `-e` | _(none)_ | Site type(s) to exclude (case-insensitive) |

#### Examples

```bash
# Default run
python plot_builtup_heatmap.py

# Exclude Marine sites
python plot_builtup_heatmap.py --exclude-types Marine

# Exclude Marine and River sites
python plot_builtup_heatmap.py --exclude-types Marine River

# Use 2020 as baseline, high-res PNG, custom CSV path
python plot_builtup_heatmap.py --input results/builtup.csv --baseline 2020 --dpi 300
```

**Outputs:**

| File | Description |
|------|-------------|
| `builtup_proportion.csv` | Wide table: `Site \| X \| Y \| Type \| Cont \| 2015 \| … \| 2025` |
| `builtup_proportion_trends.png` | Climate-stripes heatmap (PNG) |
| `builtup_proportion_trends.pdf` | Same figure as vector PDF |

---

## 🛰️ Data Source

**Dynamic World V1**
- Provider: Google / World Resources Institute
- Resolution: 10 m (Sentinel-2 based)
- Temporal coverage: 2015-06-27 – present
- Band used: `built` — continuous probability [0, 1] of built-up land cover
- GEE collection ID: `GOOGLE/DYNAMICWORLD/V1`
- [Dataset documentation](https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_DYNAMICWORLD_V1)

---

## 🔧 Configuration

Key parameters in `extract_builtup_proportion.py` (section `# 2. Configuration`):

| Variable | Default | Description |
|----------|---------|-------------|
| `BUFFER_M` | `5000` | Buffer radius in metres |
| `YEARS` | `2015–2025` | Year range to extract |
| `DW_COLLECTION` | `GOOGLE/DYNAMICWORLD/V1` | GEE collection ID |

The baseline year for the figure is controlled via the `--baseline` flag in `plot_builtup_heatmap.py` (default: `2024`).

---

## 📦 Dependencies

See [`requirements.txt`](requirements.txt).

| Package | Purpose |
|---------|---------|
| `earthengine-api` | Google Earth Engine Python client (Step 1 only) |
| `pandas` | CSV I/O and data manipulation |
| `numpy` | Numerical computations |
| `matplotlib` | Figure generation |

---

## 📄 License

This project is released under the **MIT License** — see [LICENSE](LICENSE) for details.

---

## 🙏 Acknowledgements

- [Dynamic World](https://dynamicworld.app/) — Brown et al. (2022), *Nature Communications*
- [Google Earth Engine](https://earthengine.google.com/)
- Part of the **WildInSync** project
