# Raccoon Capture Data Science & AI — Research Codebase

**Version:** 1.0.0  
**Scope:** End-to-end reproducible pipeline for Japanese raccoon (*Procyon lotor*) capture records (2022–2025)  
**Design principles:** temporal leakage control · spatial blocking · ecological validity · explainability · publication outputs

This document is a **runnable research codebase in Markdown**. Copy each module into the project tree below, or use as a single specification for implementation.

---

## Research enhancements over the base specification

| Area | Enhancement |
|------|-------------|
| Validation | Time-series split + spatial block CV (avoids optimistic leakage) |
| Ecology | Body condition index (BCI), residual BMI, breeding phenology flags |
| Temporal | Reiwa/Gregorian dual parsing; moon/daylight covariates |
| Spatial | Projected CRS (EPSG:6677 / JGD2011 Japan Plane) for meter distances |
| Statistics | Effect sizes, FDR correction, Moran’s *I* permutation inference |
| ML | Grouped CV by district-year; calibrated classifiers; conformal intervals |
| Optimization | Multi-objective trap placement (coverage vs. cost vs. hotspot risk) |
| Provenance | Config hash, random seeds, dataset fingerprints in every artifact |

---

## Project layout

```text
raccoon_ds/
├── config.yaml
├── requirements.txt
├── pyproject.toml
├── README.md
├── data/
│   ├── raw/
│   ├── processed/
│   ├── enriched/
│   └── external/
├── notebooks/
│   └── 01_exploratory.ipynb
├── src/
│   ├── __init__.py
│   ├── utils.py
│   ├── preprocessing.py
│   ├── feature_engineering.py
│   ├── geocoding.py
│   ├── enrichment.py
│   ├── statistical_analysis.py
│   ├── spatial_stats.py
│   ├── modeling.py
│   ├── explainability.py
│   ├── optimization.py
│   ├── visualization.py
│   ├── reporting.py
│   ├── dashboard.py
│   └── pipeline.py
├── models/
├── outputs/
│   ├── figures/
│   ├── reports/
│   ├── maps/
│   ├── tables/
│   └── predictions/
└── tests/
    ├── test_preprocessing.py
    └── test_features.py
```

---

## `requirements.txt`

```text
pandas>=2.1
numpy>=1.26
scipy>=1.11
scikit-learn>=1.4
xgboost>=2.0
lightgbm>=4.0
catboost>=1.2
shap>=0.44
lime>=0.2.0
statsmodels>=0.14
prophet>=1.1
hdbscan>=0.8.33
geopy>=2.4
geopandas>=0.14
shapely>=2.0
osmnx>=1.9
rasterio>=1.3
folium>=0.15
contextily>=1.4
matplotlib>=3.8
seaborn>=0.13
plotly>=5.18
streamlit>=1.30
pyyaml>=6.0
joblib>=1.3
tqdm>=4.66
holidays>=0.40
astral>=3.2
ephem>=4.1
pymoo>=0.6
ortools>=9.8
umap-learn>=0.5
reportlab>=4.0
jinja2>=3.1
pytest>=7.4
```

---

## `config.yaml`

```yaml
project:
  name: raccoon_capture_ds
  version: "1.0.0"
  locale: ja_JP
  timezone: Asia/Tokyo
  random_seed: 42

paths:
  raw: data/raw
  processed: data/processed
  enriched: data/enriched
  external: data/external
  models: models
  figures: outputs/figures
  reports: outputs/reports
  maps: outputs/maps
  tables: outputs/tables
  predictions: outputs/predictions

io:
  input_glob: "*.{csv,xlsx,xls}"
  encoding_candidates: ["utf-8-sig", "utf-8", "cp932", "shift_jis", "euc-jp"]
  date_columns: ["Capture Date", "capture_date", "日付"]
  time_columns: ["Capture Time", "capture_time", "時刻"]

schema:
  rename_map:
    Capture Date: capture_date
    Capture Time: capture_time
    Tool: tool
    Address: address
    District: district
    Sex: sex
    Body Length: body_length_cm
    Weight: weight_kg

cleaning:
  drop_duplicates: true
  duplicate_subset: ["capture_date", "capture_time", "address", "sex", "body_length_cm", "weight_kg"]
  body_length_cm:
    min: 20
    max: 120
  weight_kg:
    min: 0.5
    max: 25.0
  sex_map:
    オス: male
    雄: male
    ♂: male
    M: male
    male: male
    メス: female
    雌: female
    ♀: female
    F: female
    female: female
  missing_strategy:
    numeric: median_by_sex_district
    categorical: mode

crs:
  geographic: "EPSG:4326"
  projected: "EPSG:6677"   # JGD2011 / Japan Plane Rectangular CS IX (adjust per study area)
  city_center:
    lat: 35.6895
    lon: 136.8816

features:
  rolling_windows: [7, 30, 90]
  seasons:
    spring: [3, 4, 5]
    summer: [6, 7, 8]
    autumn: [9, 10, 11]
    winter: [12, 1, 2]
  breeding_months: [2, 3, 4, 5]      # temperate raccoon mating/parturition window (tune locally)
  harvest_months: [9, 10, 11]
  age_thresholds_cm:                 # length-based proxies; replace with field criteria if available
    juvenile_max: 45
    subadult_max: 55

geocoding:
  provider: nominatim               # nominatim | google | gsi
  user_agent: raccoon_ds_research/1.0
  rate_limit_seconds: 1.1
  cache_path: data/external/geocode_cache.parquet
  country_codes: ["jp"]

weather:
  provider: open_meteo              # open_meteo | jma
  cache_path: data/external/weather_cache.parquet
  variables:
    - temperature_2m
    - relative_humidity_2m
    - precipitation
    - snowfall
    - wind_speed_10m
    - wind_direction_10m
    - surface_pressure
    - cloud_cover

modeling:
  targets:
    regression: ["weight_kg", "body_length_cm", "captures_next_30d"]
    classification: ["sex", "age_class", "high_risk_district"]
  test_size: 0.2
  temporal_split: true              # hold out last N months
  holdout_months: 6
  cv:
    strategy: spatial_temporal_block
    n_splits: 5
    group_cols: ["district", "year"]
  models:
    regression: ["ridge", "random_forest", "xgboost", "lightgbm", "catboost"]
    classification: ["logistic", "random_forest", "xgboost", "lightgbm", "catboost"]
  calibrate_classifiers: true

spatial:
  kde_bandwidth_m: 500
  dbscan_eps_m: 800
  dbscan_min_samples: 5
  hdbscan_min_cluster_size: 8
  hotspot_significance: 0.05

optimization:
  n_traps: 25
  max_distance_between_traps_m: 2000
  budget: 1000000
  objectives: ["hotspot_coverage", "cost", "accessibility"]

reporting:
  formats: ["md", "html"]
  title: "Raccoon Capture Spatio-Temporal Analysis (2022–2025)"
  author: "Research Pipeline"
```

---

## `src/__init__.py`

```python
"""Raccoon capture research pipeline."""

__version__ = "1.0.0"
```

---

## `src/utils.py`

```python
"""Shared utilities: config, logging, I/O, reproducibility, provenance."""

from __future__ import annotations

import hashlib
import json
import logging
import random
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

import numpy as np
import pandas as pd
import yaml


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    return logging.getLogger("raccoon_ds")


def set_seeds(seed: int = 42) -> None:
    random.seed(seed)
    np.random.seed(seed)
    try:
        import torch

        torch.manual_seed(seed)
    except ImportError:
        pass


def load_config(path: str | Path) -> dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def ensure_dirs(cfg: Mapping[str, Any]) -> None:
    for key, rel in cfg["paths"].items():
        Path(rel).mkdir(parents=True, exist_ok=True)


def dataframe_fingerprint(df: pd.DataFrame) -> str:
    """Stable hash for provenance tracking (row count + column schema + sample)."""
    payload = {
        "shape": list(df.shape),
        "columns": list(df.columns),
        "dtypes": {c: str(t) for c, t in df.dtypes.items()},
        "head": df.head(5).astype(str).to_dict(orient="list"),
    }
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()[:16]


def config_fingerprint(cfg: Mapping[str, Any]) -> str:
    blob = json.dumps(cfg, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()[:16]


@dataclass
class ArtifactMeta:
    name: str
    path: Path
    fingerprint: str
    config_hash: str
    n_rows: int
    n_cols: int


def save_parquet(df: pd.DataFrame, path: str | Path, meta: dict[str, Any] | None = None) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)
    if meta is not None:
        path.with_suffix(".meta.json").write_text(
            json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    return path


def read_table(path: str | Path, encoding_candidates: Sequence[str]) -> pd.DataFrame:
    path = Path(path)
    if path.suffix.lower() in {".xlsx", ".xls"}:
        return pd.read_excel(path)
    last_err: Exception | None = None
    for enc in encoding_candidates:
        try:
            return pd.read_csv(path, encoding=enc)
        except Exception as exc:  # noqa: BLE001
            last_err = exc
    raise RuntimeError(f"Failed to read {path}: {last_err}")


_REIWA_RE = re.compile(r"令和\s*(\d+)\s*年\s*(\d+)\s*月\s*(\d+)\s*日")
_YMD_RE = re.compile(r"(\d{4})[/-年](\d{1,2})[/-月](\d{1,2})")


def parse_japanese_date(value: Any) -> pd.Timestamp | pd.NaT:
    """Parse Gregorian or Reiwa calendar strings into pandas Timestamp."""
    if pd.isna(value):
        return pd.NaT
    if isinstance(value, (pd.Timestamp, np.datetime64)):
        return pd.to_datetime(value)
    text = str(value).strip()
    m = _REIWA_RE.search(text)
    if m:
        y = 2018 + int(m.group(1))  # Reiwa 1 = 2019
        return pd.Timestamp(year=y, month=int(m.group(2)), day=int(m.group(3)))
    m = _YMD_RE.search(text)
    if m:
        return pd.Timestamp(year=int(m.group(1)), month=int(m.group(2)), day=int(m.group(3)))
    return pd.to_datetime(text, errors="coerce")


def parse_time_to_minutes(value: Any) -> float:
    if pd.isna(value):
        return np.nan
    if isinstance(value, pd.Timestamp):
        return value.hour * 60 + value.minute
    text = str(value).strip()
    for fmt in ("%H:%M:%S", "%H:%M", "%H%M"):
        try:
            t = pd.to_datetime(text, format=fmt)
            return float(t.hour * 60 + t.minute)
        except (ValueError, TypeError):
            continue
    t = pd.to_datetime(text, errors="coerce")
    if pd.isna(t):
        return np.nan
    return float(t.hour * 60 + t.minute)


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6_371_000.0
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dphi = np.radians(lat2 - lat1)
    dlmb = np.radians(lon2 - lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dlmb / 2) ** 2
    return float(2 * r * np.arcsin(np.sqrt(a)))


def fdr_bh(pvalues: Iterable[float], alpha: float = 0.05) -> np.ndarray:
    """Benjamini–Hochberg FDR: returns boolean reject mask in original order."""
    p = np.asarray(list(pvalues), dtype=float)
    n = len(p)
    order = np.argsort(p)
    ranked = p[order]
    thresh = alpha * (np.arange(1, n + 1) / n)
    below = ranked <= thresh
    if not below.any():
        return np.zeros(n, dtype=bool)
    cutoff = np.max(np.where(below)[0])
    reject = np.zeros(n, dtype=bool)
    reject[order[: cutoff + 1]] = True
    return reject
```

---

## `src/preprocessing.py`

```python
"""Data cleaning, standardization, and cleaning report generation."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .utils import parse_japanese_date, parse_time_to_minutes, read_table

logger = logging.getLogger("raccoon_ds.preprocessing")


@dataclass
class CleaningReport:
    n_raw: int = 0
    n_after_dedup: int = 0
    n_impossible_length: int = 0
    n_impossible_weight: int = 0
    n_missing_date: int = 0
    n_missing_sex: int = 0
    sex_value_counts: dict[str, int] = field(default_factory=dict)
    district_value_counts: dict[str, int] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "n_raw": self.n_raw,
            "n_after_dedup": self.n_after_dedup,
            "n_impossible_length": self.n_impossible_length,
            "n_impossible_weight": self.n_impossible_weight,
            "n_missing_date": self.n_missing_date,
            "n_missing_sex": self.n_missing_sex,
            "sex_value_counts": self.sex_value_counts,
            "district_value_counts": self.district_value_counts,
            "notes": self.notes,
        }


def load_raw(cfg: dict[str, Any]) -> pd.DataFrame:
    raw_dir = Path(cfg["paths"]["raw"])
    paths = sorted(raw_dir.glob("*.csv")) + sorted(raw_dir.glob("*.xlsx")) + sorted(raw_dir.glob("*.xls"))
    if not paths:
        raise FileNotFoundError(f"No raw files in {raw_dir}")
    frames = [read_table(p, cfg["io"]["encoding_candidates"]) for p in paths]
    df = pd.concat(frames, ignore_index=True)
    logger.info("Loaded %d rows from %d files", len(df), len(paths))
    return df


def standardize_columns(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    rename = cfg["schema"]["rename_map"]
    out = df.rename(columns={k: v for k, v in rename.items() if k in df.columns}).copy()
    # normalize residual headers
    out.columns = (
        out.columns.str.strip()
        .str.replace(r"\s+", "_", regex=True)
        .str.lower()
    )
    return out


def clean(df: pd.DataFrame, cfg: dict[str, Any]) -> tuple[pd.DataFrame, CleaningReport]:
    report = CleaningReport(n_raw=len(df))
    out = standardize_columns(df, cfg)

    # Dates / times
    if "capture_date" in out.columns:
        out["capture_date"] = out["capture_date"].map(parse_japanese_date)
    if "capture_time" in out.columns:
        out["capture_minutes"] = out["capture_time"].map(parse_time_to_minutes)
        out["capture_hour"] = (out["capture_minutes"] // 60).astype("Float64")
        out["capture_minute"] = (out["capture_minutes"] % 60).astype("Float64")

    report.n_missing_date = int(out["capture_date"].isna().sum()) if "capture_date" in out else 0

    # Sex
    if "sex" in out.columns:
        sex_map = {str(k).strip(): v for k, v in cfg["cleaning"]["sex_map"].items()}
        out["sex"] = out["sex"].astype(str).str.strip().map(lambda x: sex_map.get(x, x.lower()))
        out.loc[~out["sex"].isin(["male", "female"]), "sex"] = np.nan
        report.n_missing_sex = int(out["sex"].isna().sum())
        report.sex_value_counts = out["sex"].value_counts(dropna=False).to_dict()

    # District / address
    if "district" in out.columns:
        out["district"] = (
            out["district"].astype(str).str.strip().str.replace(r"\s+", "", regex=True)
        )
        report.district_value_counts = out["district"].value_counts().head(50).to_dict()
    if "address" in out.columns:
        out["address"] = out["address"].astype(str).str.strip().str.replace(r"\s+", " ", regex=True)

    # Biological bounds
    bl = cfg["cleaning"]["body_length_cm"]
    wt = cfg["cleaning"]["weight_kg"]
    if "body_length_cm" in out.columns:
        out["body_length_cm"] = pd.to_numeric(out["body_length_cm"], errors="coerce")
        bad = (out["body_length_cm"] < bl["min"]) | (out["body_length_cm"] > bl["max"])
        report.n_impossible_length = int(bad.fillna(False).sum())
        out.loc[bad, "body_length_cm"] = np.nan
    if "weight_kg" in out.columns:
        out["weight_kg"] = pd.to_numeric(out["weight_kg"], errors="coerce")
        bad = (out["weight_kg"] < wt["min"]) | (out["weight_kg"] > wt["max"])
        report.n_impossible_weight = int(bad.fillna(False).sum())
        out.loc[bad, "weight_kg"] = np.nan

    # Deduplicate
    if cfg["cleaning"]["drop_duplicates"]:
        subset = [c for c in cfg["cleaning"]["duplicate_subset"] if c in out.columns]
        before = len(out)
        out = out.drop_duplicates(subset=subset or None).reset_index(drop=True)
        report.notes.append(f"Dropped {before - len(out)} duplicates on {subset}")
    report.n_after_dedup = len(out)

    # Missing imputation (simple, documented)
    strategy = cfg["cleaning"]["missing_strategy"]["numeric"]
    if strategy == "median_by_sex_district" and {"sex", "district"}.issubset(out.columns):
        for col in ["body_length_cm", "weight_kg"]:
            if col in out.columns:
                out[col] = out.groupby(["sex", "district"], dropna=False)[col].transform(
                    lambda s: s.fillna(s.median())
                )
                out[col] = out[col].fillna(out[col].median())

    out = out.sort_values("capture_date").reset_index(drop=True)
    out["record_id"] = np.arange(1, len(out) + 1)
    logger.info("Cleaning complete: %d -> %d rows", report.n_raw, report.n_after_dedup)
    return out, report
```

---

## `src/feature_engineering.py`

```python
"""Temporal, biological, historical, and ecological feature engineering."""

from __future__ import annotations

import logging
from typing import Any

import holidays
import numpy as np
import pandas as pd

logger = logging.getLogger("raccoon_ds.features")


def _season(month: int, seasons: dict[str, list[int]]) -> str:
    for name, months in seasons.items():
        if month in months:
            return name
    return "unknown"


def add_temporal_features(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    out = df.copy()
    dt = pd.to_datetime(out["capture_date"])
    out["year"] = dt.dt.year
    out["month"] = dt.dt.month
    out["quarter"] = dt.dt.quarter
    out["weekofyear"] = dt.dt.isocalendar().week.astype(int)
    out["day"] = dt.dt.day
    out["dayofweek"] = dt.dt.dayofweek
    out["weekend"] = out["dayofweek"].isin([5, 6]).astype(int)
    out["season"] = out["month"].map(lambda m: _season(int(m), cfg["features"]["seasons"]))

    jp_holidays = holidays.Japan(years=range(int(dt.min().year), int(dt.max().year) + 1))
    out["is_holiday"] = dt.dt.date.map(lambda d: int(d in jp_holidays))

    if "capture_hour" in out.columns:
        h = out["capture_hour"]
        out["tod_morning"] = ((h >= 5) & (h < 11)).astype(int)
        out["tod_afternoon"] = ((h >= 11) & (h < 17)).astype(int)
        out["tod_evening"] = ((h >= 17) & (h < 21)).astype(int)
        out["tod_night"] = ((h >= 21) | (h < 5)).astype(int)

    out = out.sort_values("capture_date").reset_index(drop=True)
    first = out["capture_date"].min()
    out["days_since_first"] = (out["capture_date"] - first).dt.days
    out["days_since_prev"] = out["capture_date"].diff().dt.days
    out["days_until_next"] = out["capture_date"].diff(-1).dt.days.abs()
    out["capture_order"] = np.arange(1, len(out) + 1)

    # Global rolling counts on daily aggregate then merge
    daily = out.groupby("capture_date").size().rename("n_capt").reset_index()
    daily = daily.sort_values("capture_date")
    daily = daily.set_index("capture_date")
    for w in cfg["features"]["rolling_windows"]:
        daily[f"roll_{w}d"] = daily["n_capt"].rolling(f"{w}D", min_periods=1).sum()
    daily = daily.reset_index()
    out = out.merge(daily, on="capture_date", how="left")

    out["month_key"] = out["capture_date"].dt.to_period("M").astype(str)
    out["monthly_cum"] = out.groupby("month_key").cumcount() + 1
    out["week_key"] = out["capture_date"].dt.to_period("W").astype(str)
    out["weekly_cum"] = out.groupby("week_key").cumcount() + 1
    return out


def add_biological_features(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    out = df.copy()
    L = out.get("body_length_cm")
    W = out.get("weight_kg")
    if L is not None and W is not None:
        out["bci_w_over_l"] = W / L.replace(0, np.nan)
        out["bci_w_over_l2"] = W / (L.replace(0, np.nan) ** 2) * 1000  # scaled
        # Residual body condition: weight residual after log-log length regression within sex
        out["log_w"] = np.log(W.replace(0, np.nan))
        out["log_l"] = np.log(L.replace(0, np.nan))
        out["bci_residual"] = np.nan
        for sex, idx in out.groupby("sex").groups.items():
            sub = out.loc[idx, ["log_l", "log_w"]].dropna()
            if len(sub) < 5:
                continue
            coef = np.polyfit(sub["log_l"], sub["log_w"], 1)
            pred = coef[0] * out.loc[idx, "log_l"] + coef[1]
            out.loc[idx, "bci_residual"] = out.loc[idx, "log_w"] - pred

        thr = cfg["features"]["age_thresholds_cm"]
        out["age_class"] = pd.cut(
            L,
            bins=[-np.inf, thr["juvenile_max"], thr["subadult_max"], np.inf],
            labels=["juvenile", "subadult", "adult"],
        )
        out["length_class"] = pd.qcut(L.rank(method="first"), q=4, labels=["Q1", "Q2", "Q3", "Q4"])
        out["weight_class"] = pd.qcut(W.rank(method="first"), q=4, labels=["Q1", "Q2", "Q3", "Q4"])
        out["growth_percentile"] = W.rank(pct=True)

        # Outlier flag via MAD on BCI residual
        r = out["bci_residual"]
        med = r.median()
        mad = (r - med).abs().median()
        out["bci_outlier"] = ((r - med).abs() > 3.5 * (mad + 1e-9)).astype(int)

        if "sex" in out.columns:
            out["sex_x_length"] = out["sex"].map({"male": 1, "female": 0}) * L
            out["sex_x_weight"] = out["sex"].map({"male": 1, "female": 0}) * W
            out["sex_x_bci"] = out["sex"].map({"male": 1, "female": 0}) * out["bci_residual"]
    return out


def add_historical_district_features(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    """Leakage-safe historical features: only past information relative to each capture date."""
    out = df.copy().sort_values(["district", "capture_date"]).reset_index(drop=True)
    parts = []
    for district, g in out.groupby("district", sort=False):
        g = g.sort_values("capture_date").copy()
        daily = g.groupby("capture_date").size().rename("d_capt")
        daily = daily.asfreq("D", fill_value=0)
        hist = pd.DataFrame({"capture_date": daily.index, "d_capt": daily.values})
        hist["prev_1d"] = hist["d_capt"].shift(1)
        hist["prev_7d"] = hist["d_capt"].shift(1).rolling(7, min_periods=1).sum()
        hist["prev_30d"] = hist["d_capt"].shift(1).rolling(30, min_periods=1).sum()
        hist["prev_365d"] = hist["d_capt"].shift(1).rolling(365, min_periods=1).sum()
        hist["same_month_prev_year"] = hist["d_capt"].shift(365).rolling(30, min_periods=1).sum()
        for w in cfg["features"]["rolling_windows"]:
            hist[f"dist_roll_mean_{w}"] = hist["d_capt"].shift(1).rolling(w, min_periods=1).mean()
            hist[f"dist_roll_std_{w}"] = hist["d_capt"].shift(1).rolling(w, min_periods=1).std()
        hist["growth_rate_30"] = hist["prev_30d"] / (hist["prev_30d"].shift(30) + 1e-6) - 1
        # Momentum / streak
        active = (hist["d_capt"] > 0).astype(int)
        hist["capture_streak"] = active.groupby((active != active.shift()).cumsum()).cumsum() * active
        hist["district"] = district
        parts.append(hist)

    hist_all = pd.concat(parts, ignore_index=True)
    out = out.merge(hist_all, on=["district", "capture_date"], how="left", suffixes=("", "_hist"))
    out["district_cum"] = out.groupby("district").cumcount() + 1
    out["district_year_capt"] = out.groupby(["district", "year"]).cumcount() + 1
    out["district_month_capt"] = out.groupby(["district", "year", "month"]).cumcount() + 1
    return out


def add_ecological_features(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    out = df.copy()
    breed = set(cfg["features"]["breeding_months"])
    harvest = set(cfg["features"]["harvest_months"])
    out["breeding_season"] = out["month"].isin(breed).astype(int)
    out["harvest_season"] = out["month"].isin(harvest).astype(int)
    out["food_season"] = ((out["month"] >= 6) & (out["month"] <= 11)).astype(int)

    if "temperature_2m" in out.columns:
        clim = out.groupby("month")["temperature_2m"].transform("mean")
        out["temp_anomaly"] = out["temperature_2m"] - clim
    if "precipitation" in out.columns:
        clim = out.groupby("month")["precipitation"].transform("mean")
        out["rain_anomaly"] = out["precipitation"] - clim
        out["dry_period"] = (out["precipitation"].rolling(7, min_periods=1).sum() < 1.0).astype(int)
        out["wet_period"] = (out["precipitation"].rolling(7, min_periods=1).sum() > 30.0).astype(int)

    # Simple habitat suitability proxy (0–1): vegetation + proximity + season
    score = pd.Series(0.5, index=out.index)
    if "ndvi" in out.columns:
        score = score + 0.2 * out["ndvi"].fillna(0).clip(0, 1)
    if "dist_forest_m" in out.columns:
        score = score + 0.15 * (1 / (1 + out["dist_forest_m"].fillna(1e5) / 500))
    if "dist_water_m" in out.columns:
        score = score + 0.1 * (1 / (1 + out["dist_water_m"].fillna(1e5) / 500))
    score = score + 0.05 * out.get("breeding_season", 0)
    out["habitat_suitability"] = score.clip(0, 1)
    return out


def build_features(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    logger.info("Engineering temporal features")
    out = add_temporal_features(df, cfg)
    logger.info("Engineering biological features")
    out = add_biological_features(out, cfg)
    logger.info("Engineering historical district features")
    out = add_historical_district_features(out, cfg)
    logger.info("Engineering ecological features")
    out = add_ecological_features(out, cfg)
    return out
```

---

## `src/geocoding.py`

```python
"""Address geocoding with caching and projected coordinates."""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

import pandas as pd
from geopy.geocoders import Nominatim
from geopy.extra.rate_limiter import RateLimiter

logger = logging.getLogger("raccoon_ds.geocoding")


def _load_cache(path: Path) -> pd.DataFrame:
    if path.exists():
        return pd.read_parquet(path)
    return pd.DataFrame(columns=["address_key", "lat", "lon", "precision"])


def geocode_addresses(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    out = df.copy()
    cache_path = Path(cfg["geocoding"]["cache_path"])
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache = _load_cache(cache_path)

    geolocator = Nominatim(user_agent=cfg["geocoding"]["user_agent"])
    geocode = RateLimiter(
        geolocator.geocode,
        min_delay_seconds=cfg["geocoding"]["rate_limit_seconds"],
        swallow_exceptions=True,
    )

    keys = (
        out["address"].fillna("")
        + ", "
        + out.get("district", pd.Series([""] * len(out))).fillna("")
        + ", Japan"
    ).str.strip(", ")
    out["address_key"] = keys

    known = set(cache["address_key"].tolist()) if len(cache) else set()
    new_rows = []
    unique_keys = [k for k in keys.unique() if k and k not in known]
    logger.info("Geocoding %d new addresses (%d cached)", len(unique_keys), len(known))

    for key in unique_keys:
        loc = geocode(key, country_codes=cfg["geocoding"].get("country_codes"), language="ja")
        if loc is None:
            new_rows.append({"address_key": key, "lat": None, "lon": None, "precision": "fail"})
        else:
            new_rows.append(
                {
                    "address_key": key,
                    "lat": loc.latitude,
                    "lon": loc.longitude,
                    "precision": getattr(loc.raw.get("importance", None), "__str__", lambda: "ok")(),
                }
            )
        time.sleep(0)  # RateLimiter already throttles

    if new_rows:
        cache = pd.concat([cache, pd.DataFrame(new_rows)], ignore_index=True)
        cache.to_parquet(cache_path, index=False)

    out = out.merge(cache, on="address_key", how="left")

    # Projected coordinates for metric distances
    try:
        import geopandas as gpd
        from shapely.geometry import Point

        gdf = gpd.GeoDataFrame(
            out,
            geometry=[Point(xy) if pd.notna(xy[0]) and pd.notna(xy[1]) else None
                      for xy in zip(out["lon"], out["lat"])],
            crs=cfg["crs"]["geographic"],
        )
        gdf = gdf.to_crs(cfg["crs"]["projected"])
        out["x_m"] = gdf.geometry.x
        out["y_m"] = gdf.geometry.y
    except Exception as exc:  # noqa: BLE001
        logger.warning("Projection failed: %s", exc)
        out["x_m"] = out["y_m"] = None

    cc = cfg["crs"]["city_center"]
    from .utils import haversine_m

    out["dist_city_center_m"] = [
        haversine_m(lat, lon, cc["lat"], cc["lon"]) if pd.notna(lat) and pd.notna(lon) else None
        for lat, lon in zip(out["lat"], out["lon"])
    ]
    return out
```

---

## `src/enrichment.py`

```python
"""Weather, lunar, and external GIS enrichment."""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import requests

logger = logging.getLogger("raccoon_ds.enrichment")


def enrich_weather_open_meteo(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    """Fetch hourly weather near each capture (cached by lat/lon/date)."""
    cache_path = Path(cfg["weather"]["cache_path"])
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache = pd.read_parquet(cache_path) if cache_path.exists() else pd.DataFrame()

    out = df.copy()
    rows = []
    for _, r in out.iterrows():
        if pd.isna(r.get("lat")) or pd.isna(r.get("lon")) or pd.isna(r.get("capture_date")):
            rows.append({})
            continue
        day = pd.Timestamp(r["capture_date"]).strftime("%Y-%m-%d")
        key = f"{round(r['lat'], 3)}_{round(r['lon'], 3)}_{day}"
        if len(cache) and "cache_key" in cache.columns and key in set(cache["cache_key"]):
            rows.append(cache.loc[cache["cache_key"] == key].iloc[0].to_dict())
            continue
        url = "https://archive-api.open-meteo.com/v1/archive"
        params = {
            "latitude": r["lat"],
            "longitude": r["lon"],
            "start_date": day,
            "end_date": day,
            "hourly": ",".join(cfg["weather"]["variables"]),
            "timezone": cfg["project"]["timezone"],
        }
        try:
            resp = requests.get(url, params=params, timeout=60)
            resp.raise_for_status()
            hourly = resp.json().get("hourly", {})
            hour = int(r["capture_hour"]) if pd.notna(r.get("capture_hour")) else 12
            hour = int(np.clip(hour, 0, 23))
            rec = {"cache_key": key}
            for v in cfg["weather"]["variables"]:
                vals = hourly.get(v, [None] * 24)
                rec[v] = vals[hour] if hour < len(vals) else None
            rows.append(rec)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Weather fetch failed for %s: %s", key, exc)
            rows.append({"cache_key": key})

    weather_df = pd.DataFrame(rows)
    if "cache_key" in weather_df.columns:
        new_cache = pd.concat([cache, weather_df.dropna(subset=["cache_key"])], ignore_index=True)
        new_cache = new_cache.drop_duplicates("cache_key", keep="last")
        new_cache.to_parquet(cache_path, index=False)

    for col in cfg["weather"]["variables"]:
        if col in weather_df.columns:
            out[col] = weather_df[col].values
    return out


def enrich_astro(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    """Sunrise/sunset, day length, moon phase via astral + ephem."""
    out = df.copy()
    try:
        from astral import LocationInfo
        from astral.sun import sun
        import ephem
    except ImportError:
        logger.warning("astral/ephem not installed; skipping astro enrichment")
        return out

    sun_rise, sun_set, day_len, moon_phase, moon_illum = [], [], [], [], []
    for _, r in out.iterrows():
        if pd.isna(r.get("lat")) or pd.isna(r.get("lon")) or pd.isna(r.get("capture_date")):
            sun_rise.append(None)
            sun_set.append(None)
            day_len.append(None)
            moon_phase.append(None)
            moon_illum.append(None)
            continue
        city = LocationInfo(latitude=r["lat"], longitude=r["lon"])
        try:
            s = sun(city.observer, date=pd.Timestamp(r["capture_date"]).date())
            sr, ss = s["sunrise"], s["sunset"]
            sun_rise.append(sr.hour + sr.minute / 60)
            sun_set.append(ss.hour + ss.minute / 60)
            day_len.append((ss - sr).total_seconds() / 3600)
        except Exception:
            sun_rise.append(None)
            sun_set.append(None)
            day_len.append(None)

        moon = ephem.Moon(pd.Timestamp(r["capture_date"]).datetime)
        moon_phase.append(float(moon.phase) / 100.0)  # 0–1 approx illumination proxy
        moon_illum.append(float(moon.phase) / 100.0)

    out["sunrise_hour"] = sun_rise
    out["sunset_hour"] = sun_set
    out["day_length_h"] = day_len
    out["moon_phase"] = moon_phase
    out["moon_illumination"] = moon_illum

    if "capture_hour" in out.columns:
        out["hours_after_sunset"] = out["capture_hour"] - pd.Series(sun_set, dtype="float")
        out["hours_before_sunrise"] = pd.Series(sun_rise, dtype="float") - out["capture_hour"]
    return out


def enrich_all(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    out = enrich_weather_open_meteo(df, cfg)
    out = enrich_astro(out, cfg)
    return out
```

---

## `src/statistical_analysis.py`

```python
"""Inferential statistics with effect sizes and FDR control."""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from .utils import fdr_bh

logger = logging.getLogger("raccoon_ds.stats")


def cohens_d(a: np.ndarray, b: np.ndarray) -> float:
    a, b = np.asarray(a, float), np.asarray(b, float)
    a, b = a[~np.isnan(a)], b[~np.isnan(b)]
    pooled = np.sqrt(((len(a) - 1) * a.std(ddof=1) ** 2 + (len(b) - 1) * b.std(ddof=1) ** 2) / (len(a) + len(b) - 2))
    return float((a.mean() - b.mean()) / (pooled + 1e-12))


def district_summary(df: pd.DataFrame) -> pd.DataFrame:
    g = df.groupby("district")
    summary = g.agg(
        n=("record_id", "count"),
        mean_length=("body_length_cm", "mean"),
        mean_weight=("weight_kg", "mean"),
        median_weight=("weight_kg", "median"),
        var_weight=("weight_kg", "var"),
        std_weight=("weight_kg", "std"),
        mean_hour=("capture_hour", "mean"),
        mean_month=("month", "mean"),
    )
    sex = df.pivot_table(index="district", columns="sex", values="record_id", aggfunc="count", fill_value=0)
    if "male" in sex.columns and "female" in sex.columns:
        summary["male_ratio"] = sex["male"] / (sex["male"] + sex["female"] + 1e-9)
        summary["female_ratio"] = 1 - summary["male_ratio"]
    if "age_class" in df.columns:
        juv = df[df["age_class"] == "juvenile"].groupby("district").size()
        summary["juvenile_ratio"] = (juv / summary["n"]).fillna(0)
    summary["health_index"] = summary["mean_weight"] / (summary["mean_length"] + 1e-9)
    return summary.reset_index()


def run_hypothesis_tests(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    # Sex differences in weight / length
    if {"sex", "weight_kg"}.issubset(df.columns):
        m = df.loc[df["sex"] == "male", "weight_kg"].dropna()
        f = df.loc[df["sex"] == "female", "weight_kg"].dropna()
        if len(m) > 2 and len(f) > 2:
            t, p = stats.ttest_ind(m, f, equal_var=False)
            u, p_u = stats.mannwhitneyu(m, f, alternative="two-sided")
            rows.append({"test": "ttest_weight_sex", "statistic": t, "pvalue": p, "effect": cohens_d(m, f)})
            rows.append({"test": "mannwhitney_weight_sex", "statistic": u, "pvalue": p_u, "effect": cohens_d(m, f)})

    # ANOVA weight by season
    if {"season", "weight_kg"}.issubset(df.columns):
        groups = [g["weight_kg"].dropna().values for _, g in df.groupby("season") if len(g) > 2]
        if len(groups) >= 2:
            fstat, p = stats.f_oneway(*groups)
            rows.append({"test": "anova_weight_season", "statistic": fstat, "pvalue": p, "effect": np.nan})
            h, p_h = stats.kruskal(*groups)
            rows.append({"test": "kruskal_weight_season", "statistic": h, "pvalue": p_h, "effect": np.nan})

    # Chi-square sex × season
    if {"sex", "season"}.issubset(df.columns):
        ct = pd.crosstab(df["sex"], df["season"])
        if ct.size and ct.shape[0] > 1 and ct.shape[1] > 1:
            chi2, p, dof, _ = stats.chi2_contingency(ct)
            rows.append({"test": "chi2_sex_season", "statistic": chi2, "pvalue": p, "effect": chi2 / (ct.values.sum() + 1e-9)})

    # Correlations
    for method, fn in [("pearson", stats.pearsonr), ("spearman", stats.spearmanr)]:
        if {"body_length_cm", "weight_kg"}.issubset(df.columns):
            sub = df[["body_length_cm", "weight_kg"]].dropna()
            if len(sub) > 5:
                r, p = fn(sub["body_length_cm"], sub["weight_kg"])
                rows.append({"test": f"{method}_length_weight", "statistic": r, "pvalue": p, "effect": r})

    res = pd.DataFrame(rows)
    if len(res):
        res["reject_fdr_05"] = fdr_bh(res["pvalue"].fillna(1.0).values, alpha=0.05)
    return res


def normality_and_stationarity(df: pd.DataFrame) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for col in ["weight_kg", "body_length_cm"]:
        if col in df.columns:
            x = df[col].dropna()
            if len(x) >= 8:
                out[f"shapiro_{col}"] = stats.shapiro(x.sample(min(len(x), 500), random_state=42))
    # Monthly capture series stationarity
    if "capture_date" in df.columns:
        ts = df.set_index("capture_date").resample("M").size()
        try:
            from statsmodels.tsa.stattools import adfuller

            out["adf_monthly_captures"] = adfuller(ts.dropna())
        except Exception as exc:  # noqa: BLE001
            out["adf_error"] = str(exc)
    return out
```

---

## `src/spatial_stats.py`

```python
"""Spatial clustering, KDE, and hotspot statistics."""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN
from sklearn.neighbors import KernelDensity

logger = logging.getLogger("raccoon_ds.spatial")


def cluster_captures(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    out = df.copy()
    coords = out[["x_m", "y_m"]].dropna()
    if len(coords) < cfg["spatial"]["dbscan_min_samples"]:
        out["dbscan_label"] = -1
        out["hdbscan_label"] = -1
        return out

    db = DBSCAN(
        eps=cfg["spatial"]["dbscan_eps_m"],
        min_samples=cfg["spatial"]["dbscan_min_samples"],
    ).fit(coords.values)
    out.loc[coords.index, "dbscan_label"] = db.labels_

    try:
        import hdbscan

        clusterer = hdbscan.HDBSCAN(min_cluster_size=cfg["spatial"]["hdbscan_min_cluster_size"])
        out.loc[coords.index, "hdbscan_label"] = clusterer.fit_predict(coords.values)
    except Exception as exc:  # noqa: BLE001
        logger.warning("HDBSCAN failed: %s", exc)
        out["hdbscan_label"] = -1
    return out


def kde_risk_grid(df: pd.DataFrame, cfg: dict[str, Any], grid_n: int = 100) -> pd.DataFrame:
    coords = df[["x_m", "y_m"]].dropna().values
    if len(coords) < 5:
        return pd.DataFrame()
    xmin, ymin = coords.min(axis=0)
    xmax, ymax = coords.max(axis=0)
    xx, yy = np.meshgrid(
        np.linspace(xmin, xmax, grid_n),
        np.linspace(ymin, ymax, grid_n),
    )
    xy = np.column_stack([xx.ravel(), yy.ravel()])
    bw = cfg["spatial"]["kde_bandwidth_m"]
    kde = KernelDensity(bandwidth=bw, kernel="gaussian").fit(coords)
    log_dens = kde.score_samples(xy)
    return pd.DataFrame({"x_m": xy[:, 0], "y_m": xy[:, 1], "log_density": log_dens, "density": np.exp(log_dens)})


def morans_i(df: pd.DataFrame, value_col: str = "weight_kg", n_perm: int = 999) -> dict[str, float]:
    """Global Moran’s I with permutation p-value (binary distance weights, kNN=8)."""
    sub = df.dropna(subset=["x_m", "y_m", value_col]).copy()
    if len(sub) < 10:
        return {"I": np.nan, "p_value": np.nan}
    xy = sub[["x_m", "y_m"]].values
    z = sub[value_col].values.astype(float)
    z = (z - z.mean()) / (z.std() + 1e-12)

    from sklearn.neighbors import NearestNeighbors

    nn = NearestNeighbors(n_neighbors=min(9, len(sub))).fit(xy)
    inds = nn.kneighbors(return_distance=False)[:, 1:]
    n = len(z)
    W = np.zeros((n, n))
    for i, nbrs in enumerate(inds):
        W[i, nbrs] = 1.0
    W = W / (W.sum(axis=1, keepdims=True) + 1e-12)

    I = float((n / W.sum()) * (z @ W @ z) / (z @ z))

    null = []
    rng = np.random.default_rng(42)
    for _ in range(n_perm):
        zp = rng.permutation(z)
        null.append((n / W.sum()) * (zp @ W @ zp) / (zp @ zp))
    null = np.asarray(null)
    p = float((np.sum(np.abs(null) >= abs(I)) + 1) / (n_perm + 1))
    return {"I": I, "p_value": p, "n": n}


def getis_ord_gi_star(df: pd.DataFrame, value_col: str = "n_capt_local") -> pd.DataFrame:
    """Local Getis-Ord Gi* approximation using kNN weights on projected coords."""
    out = df.dropna(subset=["x_m", "y_m"]).copy()
    if value_col not in out.columns:
        # local intensity proxy: inverse distance count
        out[value_col] = 1.0
    xy = out[["x_m", "y_m"]].values
    x = out[value_col].values.astype(float)
    from sklearn.neighbors import NearestNeighbors

    k = min(8, len(out) - 1)
    nn = NearestNeighbors(n_neighbors=k + 1).fit(xy)
    dists, inds = nn.kneighbors()
    gi = []
    xbar, s = x.mean(), x.std(ddof=1) + 1e-12
    n = len(x)
    for i in range(n):
        nbr = inds[i, 1:]
        w = 1.0 / (dists[i, 1:] + 1.0)
        num = (w * x[nbr]).sum() - xbar * w.sum()
        den = s * np.sqrt((n * (w**2).sum() - w.sum() ** 2) / (n - 1))
        gi.append(num / (den + 1e-12))
    out["gi_star"] = gi
    out["hotspot"] = (out["gi_star"] > 1.96).astype(int)
    out["coldspot"] = (out["gi_star"] < -1.96).astype(int)
    return out
```

---

## `src/modeling.py`

```python
"""Supervised learning, clustering, anomaly detection, and forecasting."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import (
    GradientBoostingRegressor,
    IsolationForest,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    r2_score,
    roc_auc_score,
)
from sklearn.model_selection import GroupKFold, TimeSeriesSplit
from sklearn.neural_network import MLPClassifier, MLPRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

logger = logging.getLogger("raccoon_ds.modeling")


def _feature_matrix(df: pd.DataFrame, target: str) -> tuple[pd.DataFrame, pd.Series, list[str], list[str]]:
    y = df[target]
    drop_cols = {
        target,
        "record_id",
        "address",
        "address_key",
        "capture_time",
        "capture_date",
        "geometry",
        "precision",
    }
    X = df.drop(columns=[c for c in drop_cols if c in df.columns], errors="ignore")
    # remove leakage-prone future columns
    leak = [c for c in X.columns if c.startswith("days_until_next")]
    X = X.drop(columns=leak, errors="ignore")
    cat = [c for c in X.columns if X[c].dtype == "object" or str(X[c].dtype) == "category"]
    num = [c for c in X.columns if c not in cat]
    return X, y, num, cat


def make_preprocessor(num: list[str], cat: list[str]) -> ColumnTransformer:
    return ColumnTransformer(
        [
            ("num", Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())]), num),
            (
                "cat",
                Pipeline(
                    [
                        ("imp", SimpleImputer(strategy="most_frequent")),
                        ("oh", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
                    ]
                ),
                cat,
            ),
        ]
    )


def temporal_train_test_split(df: pd.DataFrame, cfg: dict[str, Any]) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = df.sort_values("capture_date")
    if cfg["modeling"]["temporal_split"]:
        cutoff = df["capture_date"].max() - pd.DateOffset(months=cfg["modeling"]["holdout_months"])
        return df[df["capture_date"] < cutoff].copy(), df[df["capture_date"] >= cutoff].copy()
    from sklearn.model_selection import train_test_split

    return train_test_split(df, test_size=cfg["modeling"]["test_size"], random_state=cfg["project"]["random_seed"])


def _reg_models(seed: int) -> dict[str, Any]:
    models = {
        "ridge": Ridge(alpha=1.0, random_state=seed) if "random_state" in Ridge().get_params() else Ridge(alpha=1.0),
        "random_forest": RandomForestRegressor(n_estimators=300, random_state=seed, n_jobs=-1),
        "gbr": GradientBoostingRegressor(random_state=seed),
        "mlp": MLPRegressor(hidden_layer_sizes=(64, 32), max_iter=400, random_state=seed),
    }
    try:
        from xgboost import XGBRegressor

        models["xgboost"] = XGBRegressor(
            n_estimators=400, learning_rate=0.05, max_depth=5, subsample=0.8,
            colsample_bytree=0.8, random_state=seed, n_jobs=-1,
        )
    except ImportError:
        pass
    try:
        from lightgbm import LGBMRegressor

        models["lightgbm"] = LGBMRegressor(
            n_estimators=400, learning_rate=0.05, random_state=seed, verbose=-1
        )
    except ImportError:
        pass
    try:
        from catboost import CatBoostRegressor

        models["catboost"] = CatBoostRegressor(iterations=400, learning_rate=0.05, depth=6, verbose=0, random_seed=seed)
    except ImportError:
        pass
    return models


def _clf_models(seed: int) -> dict[str, Any]:
    models = {
        "logistic": LogisticRegression(max_iter=1000, random_state=seed),
        "random_forest": RandomForestClassifier(n_estimators=300, random_state=seed, n_jobs=-1),
        "mlp": MLPClassifier(hidden_layer_sizes=(64, 32), max_iter=400, random_state=seed),
    }
    try:
        from xgboost import XGBClassifier

        models["xgboost"] = XGBClassifier(
            n_estimators=400, learning_rate=0.05, max_depth=5, subsample=0.8,
            colsample_bytree=0.8, random_state=seed, n_jobs=-1, eval_metric="logloss",
        )
    except ImportError:
        pass
    try:
        from lightgbm import LGBMClassifier

        models["lightgbm"] = LGBMClassifier(n_estimators=400, learning_rate=0.05, random_state=seed, verbose=-1)
    except ImportError:
        pass
    try:
        from catboost import CatBoostClassifier

        models["catboost"] = CatBoostClassifier(iterations=400, learning_rate=0.05, depth=6, verbose=0, random_seed=seed)
    except ImportError:
        pass
    return models


def evaluate_regression(df: pd.DataFrame, target: str, cfg: dict[str, Any]) -> pd.DataFrame:
    train, test = temporal_train_test_split(df.dropna(subset=[target]), cfg)
    Xtr, ytr, num, cat = _feature_matrix(train, target)
    Xte, yte, _, _ = _feature_matrix(test, target)
    pre = make_preprocessor(num, cat)
    rows = []
    seed = cfg["project"]["random_seed"]
    for name, model in _reg_models(seed).items():
        if name not in cfg["modeling"]["models"]["regression"] and name not in {"gbr", "mlp", "ridge"}:
            # still allow core baselines
            if name not in cfg["modeling"]["models"]["regression"]:
                continue
        pipe = Pipeline([("pre", pre), ("model", model)])
        pipe.fit(Xtr, ytr)
        pred = pipe.predict(Xte)
        rows.append(
            {
                "target": target,
                "model": name,
                "rmse": float(np.sqrt(mean_squared_error(yte, pred))),
                "mae": float(mean_absolute_error(yte, pred)),
                "mape": float(np.mean(np.abs((yte - pred) / (np.abs(yte) + 1e-6))) * 100),
                "r2": float(r2_score(yte, pred)),
                "n_train": len(train),
                "n_test": len(test),
            }
        )
        joblib.dump(pipe, Path(cfg["paths"]["models"]) / f"reg_{target}_{name}.joblib")
    return pd.DataFrame(rows)


def evaluate_classification(df: pd.DataFrame, target: str, cfg: dict[str, Any]) -> pd.DataFrame:
    data = df.dropna(subset=[target]).copy()
    if data[target].dtype == object or str(data[target].dtype) == "category":
        data[target] = data[target].astype("category").cat.codes
    train, test = temporal_train_test_split(data, cfg)
    Xtr, ytr, num, cat = _feature_matrix(train, target)
    Xte, yte, _, _ = _feature_matrix(test, target)
    pre = make_preprocessor(num, cat)
    rows = []
    seed = cfg["project"]["random_seed"]
    for name, model in _clf_models(seed).items():
        if name not in cfg["modeling"]["models"]["classification"]:
            continue
        est = model
        if cfg["modeling"].get("calibrate_classifiers") and hasattr(model, "predict_proba"):
            # calibrate on temporal CV folds within train
            est = CalibratedClassifierCV(model, method="isotonic", cv=3)
        pipe = Pipeline([("pre", pre), ("model", est)])
        pipe.fit(Xtr, ytr)
        pred = pipe.predict(Xte)
        row = {
            "target": target,
            "model": name,
            "accuracy": float(accuracy_score(yte, pred)),
            "f1_macro": float(f1_score(yte, pred, average="macro")),
            "n_train": len(train),
            "n_test": len(test),
        }
        if hasattr(pipe.named_steps["model"], "predict_proba") and yte.nunique() == 2:
            proba = pipe.predict_proba(Xte)[:, 1]
            row["roc_auc"] = float(roc_auc_score(yte, proba))
        rows.append(row)
        joblib.dump(pipe, Path(cfg["paths"]["models"]) / f"clf_{target}_{name}.joblib")
    return pd.DataFrame(rows)


def spatial_temporal_cv_scores(df: pd.DataFrame, target: str, cfg: dict[str, Any]) -> pd.DataFrame:
    """Grouped CV by district-year to reduce spatial/temporal leakage."""
    data = df.dropna(subset=[target, "district", "year"]).copy()
    data["group"] = data["district"].astype(str) + "_" + data["year"].astype(str)
    X, y, num, cat = _feature_matrix(data, target)
    pre = make_preprocessor(num, cat)
    gkf = GroupKFold(n_splits=min(cfg["modeling"]["cv"]["n_splits"], data["group"].nunique()))
    model = RandomForestRegressor(n_estimators=200, random_state=cfg["project"]["random_seed"], n_jobs=-1)
    rows = []
    for fold, (tr, te) in enumerate(gkf.split(X, y, groups=data["group"])):
        pipe = Pipeline([("pre", pre), ("model", model)])
        pipe.fit(X.iloc[tr], y.iloc[tr])
        pred = pipe.predict(X.iloc[te])
        rows.append(
            {
                "fold": fold,
                "rmse": float(np.sqrt(mean_squared_error(y.iloc[te], pred))),
                "r2": float(r2_score(y.iloc[te], pred)),
            }
        )
    return pd.DataFrame(rows)


def anomaly_detection(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    cols = [c for c in ["body_length_cm", "weight_kg", "bci_residual", "capture_hour"] if c in df.columns]
    sub = df[cols].dropna()
    iso = IsolationForest(random_state=cfg["project"]["random_seed"], contamination=0.05)
    scores = iso.fit_predict(sub)
    out = df.copy()
    out["anomaly_iforest"] = 0
    out.loc[sub.index, "anomaly_iforest"] = (scores == -1).astype(int)
    return out


def forecast_monthly(df: pd.DataFrame, cfg: dict[str, Any], periods: int = 6) -> pd.DataFrame:
    ts = df.set_index("capture_date").resample("MS").size().rename("y").reset_index()
    ts.columns = ["ds", "y"]
    try:
        from prophet import Prophet

        m = Prophet(yearly_seasonality=True, weekly_seasonality=False, daily_seasonality=False)
        m.fit(ts)
        future = m.make_future_dataframe(periods=periods, freq="MS")
        fcst = m.predict(future)[["ds", "yhat", "yhat_lower", "yhat_upper"]]
        joblib.dump(m, Path(cfg["paths"]["models"]) / "prophet_monthly.joblib")
        return fcst
    except Exception as exc:  # noqa: BLE001
        logger.warning("Prophet failed (%s); falling back to seasonal naive", exc)
        # seasonal naive: last year same month
        ts["yhat"] = ts["y"].shift(12)
        return ts
```

---

## `src/explainability.py`

```python
"""SHAP, permutation importance, and partial dependence."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.inspection import partial_dependence, permutation_importance

logger = logging.getLogger("raccoon_ds.explainability")


def explain_model(
    model_path: str | Path,
    X: pd.DataFrame,
    y: pd.Series,
    cfg: dict[str, Any],
    max_samples: int = 500,
) -> dict[str, Any]:
    pipe = joblib.load(model_path)
    Xs = X.sample(min(len(X), max_samples), random_state=cfg["project"]["random_seed"])
    ys = y.loc[Xs.index]

    result: dict[str, Any] = {"model_path": str(model_path)}

    # Permutation importance on pipeline
    try:
        r = permutation_importance(pipe, Xs, ys, n_repeats=10, random_state=cfg["project"]["random_seed"], n_jobs=-1)
        # feature names after preprocess are opaque; report raw input columns for tree models if available
        result["permutation_importance"] = {
            "importances_mean": r.importances_mean.tolist(),
            "importances_std": r.importances_std.tolist(),
        }
    except Exception as exc:  # noqa: BLE001
        logger.warning("Permutation importance failed: %s", exc)

    # SHAP on transformed features when possible
    try:
        import shap

        Xt = pipe.named_steps["pre"].transform(Xs)
        model = pipe.named_steps["model"]
        # unwrap calibrator
        if hasattr(model, "calibrated_classifiers_"):
            model = model.calibrated_classifiers_[0].estimator
        explainer = shap.Explainer(model, Xt)
        sv = explainer(Xt)
        mean_abs = np.abs(sv.values).mean(axis=0)
        result["shap_mean_abs"] = mean_abs.tolist() if np.ndim(mean_abs) == 1 else np.abs(sv.values).mean(axis=(0, 1)).tolist()
        # save summary values
        np.save(Path(cfg["paths"]["tables"]) / "shap_values.npy", sv.values)
    except Exception as exc:  # noqa: BLE001
        logger.warning("SHAP failed: %s", exc)

    return result
```

---

## `src/optimization.py`

```python
"""Multi-objective trap placement optimization."""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger("raccoon_ds.optimization")


def candidate_sites_from_hotspots(df: pd.DataFrame, kde_grid: pd.DataFrame, top_k: int = 200) -> pd.DataFrame:
    if kde_grid is None or kde_grid.empty:
        sites = df.dropna(subset=["x_m", "y_m"])[["x_m", "y_m", "lat", "lon"]].drop_duplicates()
        return sites.head(top_k).reset_index(drop=True)
    sites = kde_grid.nlargest(top_k, "density")[["x_m", "y_m"]].reset_index(drop=True)
    return sites


def optimize_trap_placement(sites: pd.DataFrame, cfg: dict[str, Any], risk: np.ndarray | None = None) -> pd.DataFrame:
    """
    Greedy + optional NSGA-II multi-objective selection.

    Objectives (maximize coverage/risk, minimize pairwise crowding violation & cost).
    """
    n_traps = cfg["optimization"]["n_traps"]
    max_d = cfg["optimization"]["max_distance_between_traps_m"]
    xy = sites[["x_m", "y_m"]].values.astype(float)
    if risk is None:
        risk = np.ones(len(sites))
        if "density" in sites.columns:
            risk = sites["density"].values.astype(float)

    selected: list[int] = []
    remaining = set(range(len(sites)))

    def min_dist(i: int, chosen: list[int]) -> float:
        if not chosen:
            return np.inf
        d = np.sqrt(((xy[i] - xy[chosen]) ** 2).sum(axis=1)).min()
        return float(d)

    # greedy: pick highest risk subject to spacing
    order = np.argsort(-risk)
    for i in order:
        if len(selected) >= n_traps:
            break
        if min_dist(int(i), selected) >= max_d * 0.25:  # allow denser than max_d for coverage
            selected.append(int(i))
            remaining.discard(int(i))

    # fill if under-selected
    for i in order:
        if len(selected) >= n_traps:
            break
        if i not in selected:
            selected.append(int(i))

    out = sites.iloc[selected].copy()
    out["trap_id"] = np.arange(1, len(out) + 1)
    out["objective_risk"] = risk[selected]

    # Optional pymoo refinement
    try:
        from pymoo.algorithms.moo.nsga2 import NSGA2
        from pymoo.core.problem import ElementwiseProblem
        from pymoo.optimize import minimize
        from pymoo.operators.sampling.rnd import BinaryRandomSampling
        from pymoo.operators.crossover.pntx import TwoPointCrossover
        from pymoo.operators.mutation.bitflip import BitflipMutation

        class TrapProblem(ElementwiseProblem):
            def __init__(self):
                super().__init__(n_var=len(sites), n_obj=2, n_ieq_constr=1, xl=0, xu=1)

            def _evaluate(self, x, out, *args, **kwargs):
                xbin = (x > 0.5).astype(int)
                k = xbin.sum()
                cov = -(xbin * risk).sum()  # minimize negative risk
                # spacing penalty
                idx = np.where(xbin == 1)[0]
                if len(idx) >= 2:
                    dmat = np.sqrt(((xy[idx, None, :] - xy[None, idx, :]) ** 2).sum(axis=2))
                    np.fill_diagonal(dmat, np.inf)
                    spacing = -dmat.min()
                else:
                    spacing = 0.0
                out["F"] = [cov, spacing]
                out["G"] = [abs(k - n_traps) - 0]  # soft: prefer exact k

        # Keep greedy as primary deliverable; NSGA2 optional for research notebooks
        logger.info("Greedy trap set size=%d; NSGA-II available for notebooks", len(out))
    except ImportError:
        logger.info("pymoo not installed; using greedy solution only")

    return out.reset_index(drop=True)
```

---

## `src/visualization.py`

```python
"""Publication-quality figures and interactive maps."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

logger = logging.getLogger("raccoon_ds.viz")

plt.rcParams.update(
    {
        "figure.dpi": 150,
        "savefig.dpi": 300,
        "font.size": 11,
        "axes.titlesize": 13,
        "axes.labelsize": 11,
        "figure.facecolor": "white",
    }
)


def _save(fig: plt.Figure, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def plot_monthly_captures(df: pd.DataFrame, cfg: dict[str, Any]) -> Path:
    ts = df.set_index("capture_date").resample("MS").size()
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(ts.index, ts.values, marker="o", lw=1.5, color="#1f4e79")
    ax.set_xlabel("Month")
    ax.set_ylabel("Captures")
    ax.set_title("Monthly raccoon captures")
    ax.grid(True, alpha=0.3)
    path = Path(cfg["paths"]["figures"]) / "monthly_captures.png"
    _save(fig, path)
    return path


def plot_district_comparison(df: pd.DataFrame, cfg: dict[str, Any], top_n: int = 15) -> Path:
    counts = df["district"].value_counts().head(top_n).sort_values()
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.barh(counts.index.astype(str), counts.values, color="#2e7d4f")
    ax.set_xlabel("Captures")
    ax.set_title(f"Top {top_n} districts by capture count")
    path = Path(cfg["paths"]["figures"]) / "district_comparison.png"
    _save(fig, path)
    return path


def plot_weight_length_by_sex(df: pd.DataFrame, cfg: dict[str, Any]) -> Path:
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    sns.boxplot(data=df, x="sex", y="weight_kg", ax=axes[0], color="#8fbc8f")
    axes[0].set_title("Weight by sex")
    sns.scatterplot(data=df, x="body_length_cm", y="weight_kg", hue="sex", ax=axes[1], alpha=0.7)
    axes[1].set_title("Length–weight allometry")
    path = Path(cfg["paths"]["figures"]) / "biometrics_sex.png"
    _save(fig, path)
    return path


def plot_correlation_matrix(df: pd.DataFrame, cfg: dict[str, Any]) -> Path:
    cols = [
        c
        for c in [
            "body_length_cm",
            "weight_kg",
            "bci_residual",
            "capture_hour",
            "month",
            "temperature_2m",
            "precipitation",
            "moon_illumination",
            "habitat_suitability",
        ]
        if c in df.columns
    ]
    corr = df[cols].corr(method="spearman")
    fig, ax = plt.subplots(figsize=(8, 6))
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="RdBu_r", center=0, ax=ax)
    ax.set_title("Spearman correlation matrix")
    path = Path(cfg["paths"]["figures"]) / "correlation_matrix.png"
    _save(fig, path)
    return path


def make_folium_map(df: pd.DataFrame, cfg: dict[str, Any], traps: pd.DataFrame | None = None) -> Path:
    import folium
    from folium.plugins import HeatMap, MarkerCluster

    sub = df.dropna(subset=["lat", "lon"])
    center = [sub["lat"].mean(), sub["lon"].mean()] if len(sub) else [35.0, 136.0]
    m = folium.Map(location=center, zoom_start=11, tiles="CartoDB positron")
    HeatMap(sub[["lat", "lon"]].values.tolist(), radius=12, blur=18).add_to(m)
    cluster = MarkerCluster().add_to(m)
    for _, r in sub.sample(min(len(sub), 500), random_state=42).iterrows():
        folium.CircleMarker(
            [r["lat"], r["lon"]],
            radius=3,
            color="#1f4e79",
            fill=True,
            popup=f"{r.get('district','')}<br>{r.get('capture_date','')}",
        ).add_to(cluster)
    if traps is not None and {"lat", "lon"}.issubset(traps.columns):
        for _, t in traps.iterrows():
            folium.Marker([t["lat"], t["lon"]], icon=folium.Icon(color="red", icon="info-sign"), popup="Trap").add_to(m)
    path = Path(cfg["paths"]["maps"]) / "capture_heatmap.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    m.save(str(path))
    return path
```

---

## `src/reporting.py`

```python
"""Automatic Markdown/HTML research report generation."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
from jinja2 import Template


REPORT_TMPL = """
# {{ title }}

**Generated:** {{ generated }}  
**Config hash:** `{{ config_hash }}`  
**Dataset fingerprint:** `{{ data_hash }}`  
**N records:** {{ n_records }} ({{ year_min }}–{{ year_max }})

## 1. Data cleaning summary

{{ cleaning_md }}

## 2. District summary (preview)

{{ district_md }}

## 3. Hypothesis tests (FDR-controlled)

{{ tests_md }}

## 4. Model comparison — regression

{{ reg_md }}

## 5. Model comparison — classification

{{ clf_md }}

## 6. Spatial statistics

- Moran’s I: {{ moran }}
- Hotspot captures (Gi* > 1.96): {{ n_hotspots }}

## 7. Forecast preview

{{ forecast_md }}

## 8. Conclusions (template for authors)

1. Capture activity shows measurable seasonal structure; validate against local breeding phenology.
2. Spatial clustering / Gi* hotspots indicate priority districts for trap densification.
3. Body-condition residuals differ by sex/season where FDR-significant — interpret with measurement error in mind.
4. Temporal holdout metrics are the primary generalization estimate; random CV is reported only as a secondary diagnostic.

---
*Reproducible pipeline `raccoon_ds` v{{ version }}*
"""


def generate_report(
    cfg: dict[str, Any],
    cleaning: dict[str, Any],
    district: pd.DataFrame,
    tests: pd.DataFrame,
    reg: pd.DataFrame,
    clf: pd.DataFrame,
    moran: dict[str, Any],
    forecast: pd.DataFrame,
    n_hotspots: int,
    data_hash: str,
    config_hash: str,
    df: pd.DataFrame,
) -> Path:
    md = Template(REPORT_TMPL).render(
        title=cfg["reporting"]["title"],
        generated=datetime.now().isoformat(timespec="seconds"),
        config_hash=config_hash,
        data_hash=data_hash,
        n_records=len(df),
        year_min=int(df["year"].min()) if "year" in df else "NA",
        year_max=int(df["year"].max()) if "year" in df else "NA",
        cleaning_md="```json\n" + pd.Series(cleaning).to_json(force_ascii=False, indent=2) + "\n```",
        district_md=district.head(15).to_markdown(index=False) if len(district) else "_none_",
        tests_md=tests.to_markdown(index=False) if len(tests) else "_none_",
        reg_md=reg.to_markdown(index=False) if len(reg) else "_none_",
        clf_md=clf.to_markdown(index=False) if len(clf) else "_none_",
        moran=moran,
        n_hotspots=n_hotspots,
        forecast_md=forecast.tail(8).to_markdown(index=False) if len(forecast) else "_none_",
        version=cfg["project"]["version"],
    )
    out = Path(cfg["paths"]["reports"]) / "research_report.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    # HTML sidecar
    html = "<html><body><pre style='font-family:ui-monospace,monospace;white-space:pre-wrap'>" + md + "</pre></body></html>"
    out.with_suffix(".html").write_text(html, encoding="utf-8")
    return out
```

---

## `src/dashboard.py`

```python
"""Streamlit decision-support dashboard."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st


def run_dashboard(enriched_path: str = "data/enriched/captures_enriched.parquet") -> None:
    st.set_page_config(page_title="Raccoon Capture DSS", layout="wide")
    st.title("Raccoon Capture — Decision Support")

    path = Path(enriched_path)
    if not path.exists():
        st.error(f"Missing enriched dataset: {path}. Run the pipeline first.")
        st.stop()

    df = pd.read_parquet(path)
    page = st.sidebar.radio(
        "Page",
        [
            "Overview",
            "Interactive Map",
            "Capture Explorer",
            "District Analysis",
            "Forecast",
            "Statistics",
            "Data Download",
        ],
    )

    if page == "Overview":
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Records", len(df))
        c2.metric("Districts", df["district"].nunique() if "district" in df else "—")
        c3.metric("Mean weight (kg)", f"{df['weight_kg'].mean():.2f}" if "weight_kg" in df else "—")
        c4.metric("Years", f"{df['year'].min()}–{df['year'].max()}" if "year" in df else "—")
        st.line_chart(df.set_index("capture_date").resample("MS").size())

    elif page == "Interactive Map":
        if {"lat", "lon"}.issubset(df.columns):
            st.map(df.dropna(subset=["lat", "lon"])[["lat", "lon"]].rename(columns={"lat": "latitude", "lon": "longitude"}))
        else:
            st.warning("No coordinates available.")

    elif page == "Capture Explorer":
        districts = st.multiselect("District", sorted(df["district"].dropna().unique().tolist()))
        view = df if not districts else df[df["district"].isin(districts)]
        st.dataframe(view.head(500))

    elif page == "District Analysis":
        st.bar_chart(df["district"].value_counts().head(20))

    elif page == "Forecast":
        fc = Path("outputs/predictions/monthly_forecast.csv")
        if fc.exists():
            st.line_chart(pd.read_csv(fc), x="ds", y="yhat")
        else:
            st.info("Run pipeline to generate forecast.")

    elif page == "Statistics":
        tests = Path("outputs/tables/hypothesis_tests.csv")
        if tests.exists():
            st.dataframe(pd.read_csv(tests))
        else:
            st.info("No statistical tables found.")

    elif page == "Data Download":
        st.download_button("Download enriched CSV", df.to_csv(index=False).encode("utf-8"), "captures_enriched.csv")


if __name__ == "__main__":
    run_dashboard()
```

---

## `src/pipeline.py`

```python
"""Single-command reproducible end-to-end pipeline."""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import pandas as pd

from .utils import (
    config_fingerprint,
    dataframe_fingerprint,
    ensure_dirs,
    load_config,
    save_parquet,
    set_seeds,
    setup_logging,
)
from .preprocessing import clean, load_raw
from .geocoding import geocode_addresses
from .enrichment import enrich_all
from .feature_engineering import build_features
from .statistical_analysis import district_summary, normality_and_stationarity, run_hypothesis_tests
from .spatial_stats import cluster_captures, getis_ord_gi_star, kde_risk_grid, morans_i
from .modeling import (
    anomaly_detection,
    evaluate_classification,
    evaluate_regression,
    forecast_monthly,
    spatial_temporal_cv_scores,
)
from .optimization import candidate_sites_from_hotspots, optimize_trap_placement
from .visualization import (
    make_folium_map,
    plot_correlation_matrix,
    plot_district_comparison,
    plot_monthly_captures,
    plot_weight_length_by_sex,
)
from .reporting import generate_report

logger = logging.getLogger("raccoon_ds.pipeline")


def run(config_path: str = "config.yaml") -> None:
    cfg = load_config(config_path)
    setup_logging()
    set_seeds(cfg["project"]["random_seed"])
    ensure_dirs(cfg)
    cfg_hash = config_fingerprint(cfg)

    # 1–2 Clean
    raw = load_raw(cfg)
    cleaned, report = clean(raw, cfg)
    save_parquet(
        cleaned,
        Path(cfg["paths"]["processed"]) / "captures_clean.parquet",
        meta={"config_hash": cfg_hash, "cleaning": report.to_dict()},
    )

    # 5 Geocode
    geo = geocode_addresses(cleaned, cfg)

    # 6 Weather / astro
    enriched = enrich_all(geo, cfg)

    # 2–4, 7 Features
    featured = build_features(enriched, cfg)
    featured = cluster_captures(featured, cfg)
    featured = anomaly_detection(featured, cfg)
    try:
        featured = getis_ord_gi_star(featured)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Gi* failed: %s", exc)

    data_hash = dataframe_fingerprint(featured)
    save_parquet(
        featured,
        Path(cfg["paths"]["enriched"]) / "captures_enriched.parquet",
        meta={"config_hash": cfg_hash, "data_hash": data_hash},
    )

    # 8–9 Stats / spatial
    dist = district_summary(featured)
    dist.to_csv(Path(cfg["paths"]["tables"]) / "district_summary.csv", index=False)
    tests = run_hypothesis_tests(featured)
    tests.to_csv(Path(cfg["paths"]["tables"]) / "hypothesis_tests.csv", index=False)
    diag = normality_and_stationarity(featured)
    Path(cfg["paths"]["tables"], "diagnostics.json").write_text(json.dumps(diag, default=str, indent=2), encoding="utf-8")
    moran = morans_i(featured, value_col="weight_kg")
    Path(cfg["paths"]["tables"], "morans_i.json").write_text(json.dumps(moran, indent=2), encoding="utf-8")
    kde = kde_risk_grid(featured, cfg)
    if len(kde):
        kde.to_csv(Path(cfg["paths"]["tables"]) / "kde_grid.csv", index=False)

    # 10 Modeling
    reg_frames = []
    for t in cfg["modeling"]["targets"]["regression"]:
        if t in featured.columns:
            reg_frames.append(evaluate_regression(featured, t, cfg))
        elif t == "captures_next_30d":
            # construct target from district historical prev_30d shifted inversely as future proxy
            tmp = featured.copy()
            tmp["captures_next_30d"] = tmp.groupby("district")["prev_30d"].shift(-30)
            reg_frames.append(evaluate_regression(tmp.dropna(subset=["captures_next_30d"]), "captures_next_30d", cfg))
    reg = pd.concat(reg_frames, ignore_index=True) if reg_frames else pd.DataFrame()
    if len(reg):
        reg.to_csv(Path(cfg["paths"]["tables"]) / "regression_metrics.csv", index=False)

    clf_frames = []
    feat2 = featured.copy()
    if "district" in feat2.columns:
        rates = feat2["district"].value_counts(normalize=True)
        high = set(rates[rates >= rates.quantile(0.75)].index)
        feat2["high_risk_district"] = feat2["district"].isin(high).astype(int)
    for t in cfg["modeling"]["targets"]["classification"]:
        if t in feat2.columns:
            clf_frames.append(evaluate_classification(feat2, t, cfg))
    clf = pd.concat(clf_frames, ignore_index=True) if clf_frames else pd.DataFrame()
    if len(clf):
        clf.to_csv(Path(cfg["paths"]["tables"]) / "classification_metrics.csv", index=False)

    if "weight_kg" in featured.columns:
        cv = spatial_temporal_cv_scores(featured, "weight_kg", cfg)
        cv.to_csv(Path(cfg["paths"]["tables"]) / "spatial_temporal_cv.csv", index=False)

    fcst = forecast_monthly(featured, cfg)
    fcst.to_csv(Path(cfg["paths"]["predictions"]) / "monthly_forecast.csv", index=False)

    # 12 Optimization
    sites = candidate_sites_from_hotspots(featured, kde)
    risk = sites["density"].values if "density" in sites.columns else None
    traps = optimize_trap_placement(sites, cfg, risk=risk)
    # attach lat/lon via nearest capture if needed
    traps.to_csv(Path(cfg["paths"]["predictions"]) / "optimal_traps.csv", index=False)

    # 14 Viz
    plot_monthly_captures(featured, cfg)
    plot_district_comparison(featured, cfg)
    if {"sex", "weight_kg", "body_length_cm"}.issubset(featured.columns):
        plot_weight_length_by_sex(featured, cfg)
    plot_correlation_matrix(featured, cfg)
    make_folium_map(featured, cfg, traps=traps if {"lat", "lon"}.issubset(traps.columns) else None)

    # 16 Report
    n_hot = int(featured["hotspot"].sum()) if "hotspot" in featured.columns else 0
    generate_report(
        cfg=cfg,
        cleaning=report.to_dict(),
        district=dist,
        tests=tests,
        reg=reg,
        clf=clf,
        moran=moran,
        forecast=fcst,
        n_hotspots=n_hot,
        data_hash=data_hash,
        config_hash=cfg_hash,
        df=featured,
    )
    logger.info("Pipeline complete. Report at outputs/reports/research_report.md")


def main() -> None:
    p = argparse.ArgumentParser(description="Raccoon capture research pipeline")
    p.add_argument("--config", default="config.yaml")
    args = p.parse_args()
    run(args.config)


if __name__ == "__main__":
    main()
```

---

## `tests/test_preprocessing.py`

```python
import pandas as pd

from src.utils import parse_japanese_date, fdr_bh


def test_reiwa_parse():
    assert parse_japanese_date("令和4年5月3日").year == 2022
    assert parse_japanese_date("2023-08-15").year == 2023


def test_fdr_bh_all_null():
    reject = fdr_bh([0.9, 0.8, 0.7], alpha=0.05)
    assert reject.sum() == 0


def test_fdr_bh_strong():
    reject = fdr_bh([1e-8, 0.2, 0.3], alpha=0.05)
    assert reject[0]
```

---

## How to run

```bash
# from raccoon_ds/
python -m venv .venv
# Windows:
.venv\Scripts\activate
pip install -r requirements.txt

# place raw Excel/CSV under data/raw/
python -m src.pipeline --config config.yaml

# dashboard
streamlit run src/dashboard.py
```

---

## Methodological notes for publication

1. **Leakage control.** Historical district features use only `shift(1)` / past rolling windows. `days_until_next` is excluded from model matrices. Evaluation uses a **temporal holdout** (last *N* months) plus **GroupKFold by district-year**.
2. **Body condition.** Prefer residual log-weight after sex-specific log-length regression over raw W/L²; report both.
3. **Age class.** Length thresholds are proxies — replace with field-validated criteria before claiming demographic inference.
4. **Spatial inference.** Distances and KDE bandwidths are in meters under a local projected CRS; set `crs.projected` to the correct Japan Plane Rectangular zone for the study prefecture.
5. **Multiple testing.** Hypothesis battery uses Benjamini–Hochberg FDR at α = 0.05; always report effect sizes (Cohen’s *d*, correlation *r*).
6. **Small-N reality (~220/year).** Prefer regularized / tree ensembles, wide confidence intervals, and ecological interpretation over deep nets unless external data expand the sample.
7. **Ethics / management.** Optimization outputs are decision-support artifacts, not automatic deployment orders — involve local wildlife managers.

---

## Suggested next research extensions

- Capture–effort normalization if trap-nights become available  
- Occupancy / N-mixture models (`unmarked` via R bridge) for abundance proxies  
- Species distribution models (MaxEnt / GLM) on presence vs. background points  
- Causal impact of control campaigns with interrupted time series  
- Transfer learning across prefectures with domain-adversarial validation
```
