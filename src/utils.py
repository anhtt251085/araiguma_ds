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
    # Non-interactive backend before any pyplot import (avoids Tk async crashes).
    import os

    os.environ.setdefault("MPLBACKEND", "Agg")
    try:
        import matplotlib

        matplotlib.use("Agg", force=True)
    except Exception:
        pass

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
    # Optional local secrets (GOOGLE_MAPS_API_KEY, etc.)
    try:
        from dotenv import load_dotenv

        load_dotenv(Path(path).resolve().parent / ".env", override=False)
        load_dotenv(override=False)
    except ImportError:
        pass
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def ensure_dirs(cfg: Mapping[str, Any]) -> None:
    for rel in cfg["paths"].values():
        Path(rel).mkdir(parents=True, exist_ok=True)


def dataframe_fingerprint(df: pd.DataFrame) -> str:
    """Stable hash for provenance tracking."""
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


def _parquet_safe(df: pd.DataFrame) -> pd.DataFrame:
    """Coerce mixed object columns so PyArrow can write Parquet reliably."""
    out = df.copy()
    for col in out.columns:
        series = out[col]
        if series.dtype != object and not isinstance(series.dtype, pd.StringDtype):
            continue
        types = {type(v) for v in series.dropna().to_numpy()}
        if len(types) <= 1 and not any(issubclass(t, (bytes, bytearray)) for t in types):
            # Homogeneous non-bytes objects are usually fine; still normalize str-like mixes.
            if types and types.issubset({str}):
                continue
            if types and types.issubset({int, float, np.integer, np.floating}):
                out[col] = pd.to_numeric(series, errors="coerce")
                continue
        out[col] = series.map(lambda v: None if pd.isna(v) else str(v))
    return out


def save_parquet(
    df: pd.DataFrame, path: str | Path, meta: dict[str, Any] | None = None
) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    _parquet_safe(df).to_parquet(path, index=False)
    if meta is not None:
        path.with_suffix(".meta.json").write_text(
            json.dumps(meta, indent=2, ensure_ascii=False, default=str),
            encoding="utf-8",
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


def parse_japanese_date(value: Any) -> pd.Timestamp | type(pd.NaT):
    """Parse Gregorian or Reiwa calendar strings into pandas Timestamp."""
    if pd.isna(value):
        return pd.NaT
    if isinstance(value, (pd.Timestamp, np.datetime64)):
        return pd.to_datetime(value)
    text = str(value).strip()
    m = _REIWA_RE.search(text)
    if m:
        # Reiwa 1 = 2019 => year = 2018 + reiwa_year
        y = 2018 + int(m.group(1))
        return pd.Timestamp(year=y, month=int(m.group(2)), day=int(m.group(3)))
    m = _YMD_RE.search(text)
    if m:
        return pd.Timestamp(
            year=int(m.group(1)), month=int(m.group(2)), day=int(m.group(3))
        )
    return pd.to_datetime(text, errors="coerce")


def parse_time_to_minutes(value: Any) -> float:
    if pd.isna(value):
        return np.nan
    if isinstance(value, pd.Timestamp):
        return float(value.hour * 60 + value.minute)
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


def wrap_hour_delta(hour_a: float, hour_b: float) -> float:
    """Signed hours of ``hour_a`` after ``hour_b``, wrapped to (-12, 12].

    Used for hours-after-sunset so a 10:00 check is ~−8 h after an 18:00
    sunset, not a bogus +1 h from UTC/index misalignment.
    """
    if hour_a is None or hour_b is None or not np.isfinite(hour_a) or not np.isfinite(hour_b):
        return float("nan")
    d = (float(hour_a) - float(hour_b) + 12.0) % 24.0 - 12.0
    if d == -12.0:
        return 12.0
    return float(d)


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6_371_000.0
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dphi = np.radians(lat2 - lat1)
    dlmb = np.radians(lon2 - lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dlmb / 2) ** 2
    return float(2 * r * np.arcsin(np.sqrt(a)))


def fdr_bh(pvalues: Iterable[float], alpha: float = 0.05) -> np.ndarray:
    """Benjamini–Hochberg FDR: boolean reject mask in original order."""
    p = np.asarray(list(pvalues), dtype=float)
    n = len(p)
    if n == 0:
        return np.array([], dtype=bool)
    order = np.argsort(p)
    ranked = p[order]
    thresh = alpha * (np.arange(1, n + 1) / n)
    below = ranked <= thresh
    if not below.any():
        return np.zeros(n, dtype=bool)
    cutoff = int(np.max(np.where(below)[0]))
    reject = np.zeros(n, dtype=bool)
    reject[order[: cutoff + 1]] = True
    return reject
