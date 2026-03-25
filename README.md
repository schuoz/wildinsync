# 🛰️ Built-up Area Extraction — Google Earth Engine (Python)

> Extract the **annual mean proportion of built-up area** within a 5 km buffer around ecological monitoring sites, using the [Dynamic World V1](https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_DYNAMICWORLD_V1) dataset (Google / World Resources Institute).

---

## 📋 Overview

This script queries Google Earth Engine to compute, for each site in a coordinate table, the **mean probability of built-up land cover** within a 5 km circular buffer for every year from **2015 to 2025**.

Results are exported as:
- A **wide-format CSV table** (sites × years)
- A **climate-stripes heatmap** (PNG + PDF) showing the anomaly relative to the 2024 baseline — cells are coloured red (more built-up than 2024) or blue (less built-up than 2024)

### Example output figure

The figure follows a *climate stripes* design:

| Axis | Meaning |
|------|---------|
| Rows | Monitoring sites (grouped by type: Freshwater / River / Marine) |
| Columns | Years 2015 – 2025 |
| Colour | Deviation from the **2024 baseline** (red = increase, blue = decrease) |
| Cell text | Raw built-up proportion (%) |

---

## 🗂️ Repository Structure

```
gee/
├── data/
│   └── sites_list_eu.csv           # Input: site coordinates
├── extract_builtup_proportion.py   # Main GEE extraction script
├── requirements.txt                # Python dependencies
├── .gitignore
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
- A **Google Earth Engine account** (free for research: [signup](https://earthengine.google.com/))

Install Python dependencies:

```bash
pip install -r requirements.txt
```

---

## 🚀 Usage

### 1. Authenticate with GEE (first time only)

```bash
earthengine authenticate
```

This opens a browser window — log in with the Google account linked to your GEE project.

### 2. Run the script

```bash
python extract_builtup_proportion.py
```

Progress is printed to the console for each site × year combination (~451 API calls for 41 sites × 11 years). Expected runtime: **5–15 minutes** depending on connection speed and GEE quota.

### 3. Outputs

| File | Description |
|------|-------------|
| `builtup_proportion.csv` | Wide table: `Site \| X \| Y \| Type \| Cont \| 2015 \| … \| 2025` |
| `builtup_proportion_trends.png` | Climate-stripes heatmap (150 dpi PNG) |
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

Key parameters can be changed at the top of the script (section `# 2. Configuration`):

| Variable | Default | Description |
|----------|---------|-------------|
| `BUFFER_M` | `5000` | Buffer radius in metres |
| `YEARS` | `2015–2025` | Year range to extract |
| `BASELINE_YEAR` | `2024` | Reference year for heatmap anomaly |
| `DW_COLLECTION` | `GOOGLE/DYNAMICWORLD/V1` | GEE collection ID |

---

## 📦 Dependencies

See [`requirements.txt`](requirements.txt).

| Package | Purpose |
|---------|---------|
| `earthengine-api` | Google Earth Engine Python client |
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
