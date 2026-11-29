"""Data cleaning, standardization, and cleaning report generation."""

from __future__ import annotations

import logging
import re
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
            "sex_value_counts": {str(k): int(v) for k, v in self.sex_value_counts.items()},
            "district_value_counts": {
                str(k): int(v) for k, v in self.district_value_counts.items()
            },
            "notes": self.notes,
        }


def _find_ota_header_row(df: pd.DataFrame) -> int | None:
    for i in range(min(12, len(df))):
        labels = [str(x).strip() for x in df.iloc[i].fillna("").tolist()]
        if "捕獲日" in labels and ("捕獲場所" in labels or "檻設置住所" in labels):
            return i
    return None


def _normalize_ota_columns(header_vals: list[Any]) -> list[str]:
    """Map Japanese Ota headers; fill blank columns after 捕獲日 as weekday/time."""
    rename = {
        "捕獲日": "capture_date",
        "道具": "tool",
        "捕獲場所": "address",
        "檻設置住所": "address",
        "地区": "district",
        "性別": "sex",
        "体長(cm)": "body_length_cm",
        "重量(kg)": "weight_kg",
        "メッシュ番号": "mesh_id",
        "４分割": "mesh_quad",
        "4分割": "mesh_quad",
        "特記事項": "notes",
        "止め刺し者": "dispatch_person",
        "捕獲数": "capture_no",
    }
    names: list[str] = []
    after_date_blanks = 0
    seen: dict[str, int] = {}
    for raw in header_vals:
        label = str(raw).strip() if pd.notna(raw) else ""
        if label in rename:
            name = rename[label]
            if name == "capture_date":
                after_date_blanks = 0
        elif not label:
            if after_date_blanks == 0 and "capture_date" in names:
                after_date_blanks = 1
                name = "_weekday"
            elif after_date_blanks == 1:
                after_date_blanks = 2
                name = "capture_time"
            else:
                name = f"_unnamed_{len(names)}"
        else:
            name = label
        if name in seen:
            seen[name] += 1
            name = f"{name}_{seen[name]}"
        else:
            seen[name] = 0
        names.append(name)
    return names


def _extract_year_from_filename(path: Path) -> int | None:
    m = re.search(r"(20\d{2})", path.name)
    return int(m.group(1)) if m else None


def load_ota_excel(cfg: dict[str, Any]) -> pd.DataFrame:
    """Load 太田市 raccoon capture sheets (アライグマ) for configured years."""
    source = cfg.get("io", {}).get("source", {})
    captures_dir = Path(cfg["paths"].get("captures_dir", "Data/260625 捕獲データ"))
    years = {int(y) for y in source.get("years", [2022, 2023, 2024, 2025])}
    file_token = str(source.get("file_name_contains", "太田市"))
    sheet_token = str(source.get("sheet_name_contains", "アライグマ"))

    if not captures_dir.exists():
        raise FileNotFoundError(f"Captures directory not found: {captures_dir}")

    files = sorted(
        f
        for f in captures_dir.glob("*.xlsx")
        if file_token in f.name and not f.name.startswith("~$")
    )
    selected: list[Path] = []
    for f in files:
        year = _extract_year_from_filename(f)
        if year is not None and year in years:
            selected.append(f)

    if not selected:
        raise FileNotFoundError(
            f"No Ota capture workbooks for years {sorted(years)} in {captures_dir}"
        )

    frames: list[pd.DataFrame] = []
    for path in selected:
        year = _extract_year_from_filename(path)
        xls = pd.ExcelFile(path)
        sheet_names = [s for s in xls.sheet_names if sheet_token in str(s)]
        if not sheet_names:
            logger.warning("No sheet matching '%s' in %s", sheet_token, path.name)
            continue
        # Prefer exact sheet name, else first match (e.g. 'アライグマ (2)')
        sheet = sheet_token if sheet_token in sheet_names else sheet_names[0]
        raw = pd.read_excel(path, sheet_name=sheet, header=None)
        header_row = _find_ota_header_row(raw)
        if header_row is None:
            logger.warning("Could not find header row in %s / %s", path.name, sheet)
            continue
        columns = _normalize_ota_columns(raw.iloc[header_row].tolist())
        body = raw.iloc[header_row + 1 :].copy()
        body.columns = columns
        body = body.dropna(how="all")
        if "capture_date" in body.columns:
            body = body[body["capture_date"].notna()]
            # Drop leftover title / summary rows accidentally kept
            body = body[
                ~body["capture_date"].astype(str).str.contains("年度|捕獲状況|捕獲日", na=False)
            ]
        keep = [
            c
            for c in body.columns
            if not str(c).startswith("_unnamed") and str(c) != "_weekday"
        ]
        body = body.loc[:, keep].copy()
        body["source_file"] = path.name
        body["source_sheet"] = sheet
        body["source_year"] = year
        frames.append(body)
        logger.info(
            "Loaded %d raccoon rows from %s [%s]",
            len(body),
            path.name,
            sheet,
        )

    if not frames:
        raise FileNotFoundError("No raccoon capture rows could be loaded from Ota Excel files")

    df = pd.concat(frames, ignore_index=True)
    logger.info(
        "Loaded %d total raccoon rows from %d Ota workbooks (%s)",
        len(df),
        len(frames),
        ", ".join(sorted({str(y) for y in df["source_year"].dropna().unique()})),
    )
    return df


def _extract_town_from_address(address: Any) -> str | None:
    """Extract leading 町 (or 区/市/村) token from a Japanese street address."""
    if address is None or (isinstance(address, float) and np.isnan(address)):
        return None
    text = str(address).strip()
    if not text or text.lower() in {"nan", "none", "nat"}:
        return None
    m = re.match(r"^(.+?町)", text)
    if m:
        return m.group(1)
    m = re.match(r"^(.+?[区市町村])", text)
    if m:
        return m.group(1)
    # Fallback: leading run of non-digits
    m = re.match(r"^([^\d\-－ー\s]+)", text)
    return m.group(1) if m else None


def _is_missing_district(value: Any) -> bool:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return True
    text = str(value).strip()
    return text == "" or text.lower() in {"nan", "none", "nat", "(unknown)", "不明", "なし"}


def impute_district_from_address(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Fill missing district using address town tokens + historical town→district map.

    Why districts go missing:
    - 2022 sheet has no 地区 column
    - 2025 sheet uses メッシュ番号 / ４分割 instead of 地区
    - 2023–2024 have 地区

    Strategy:
    1. Build town→mode(district) from rows that already have district
    2. For missing district, map address town through that lookup
    3. Else fall back to the town token itself
    4. Always build mesh_key when mesh_id / mesh_quad exist
    """
    out = df.copy()
    stats = {
        "n_missing_before": 0,
        "n_imputed_from_lookup": 0,
        "n_imputed_from_town": 0,
        "n_missing_after": 0,
    }

    if "address" not in out.columns:
        if "district" not in out.columns:
            out["district"] = pd.NA
        return out, stats

    out["address_town"] = out["address"].map(_extract_town_from_address)

    if "district" not in out.columns:
        out["district"] = pd.NA
    else:
        # Undo accidental "nan" strings from earlier astype(str)
        out.loc[out["district"].map(_is_missing_district), "district"] = pd.NA

    missing = out["district"].map(_is_missing_district)
    stats["n_missing_before"] = int(missing.sum())

    known = out.loc[~out["district"].map(_is_missing_district) & out["address_town"].notna()]
    lookup: dict[str, str] = {}
    if len(known):
        # Most frequent district per town (handles 内ヶ島町→九合 etc.)
        for town, grp in known.groupby("address_town"):
            mode = grp["district"].astype(str).str.strip().value_counts()
            if len(mode):
                lookup[str(town)] = str(mode.index[0])

    imputed_lookup = 0
    imputed_town = 0
    for idx in out.index[missing]:
        town = out.at[idx, "address_town"]
        if town is None or (isinstance(town, float) and np.isnan(town)):
            continue
        town_s = str(town)
        if town_s in lookup:
            out.at[idx, "district"] = lookup[town_s]
            imputed_lookup += 1
        else:
            out.at[idx, "district"] = town_s
            imputed_town += 1

    stats["n_imputed_from_lookup"] = imputed_lookup
    stats["n_imputed_from_town"] = imputed_town
    stats["n_missing_after"] = int(out["district"].map(_is_missing_district).sum())
    out["district_imputed"] = missing & ~out["district"].map(_is_missing_district)

    # 2025 mesh spatial key
    if "mesh_id" in out.columns or "mesh_quad" in out.columns:
        mid = out["mesh_id"] if "mesh_id" in out.columns else pd.Series(pd.NA, index=out.index)
        mq = out["mesh_quad"] if "mesh_quad" in out.columns else pd.Series(pd.NA, index=out.index)
        out["mesh_key"] = [
            f"{a}_{b}" if pd.notna(a) and str(a).strip() not in {"", "nan"} and pd.notna(b) and str(b).strip() not in {"", "nan"}
            else (str(a) if pd.notna(a) and str(a).strip() not in {"", "nan"} else pd.NA)
            for a, b in zip(mid, mq)
        ]

    logger.info(
        "District imputation: missing %d → %d (lookup=%d, town_fallback=%d); mesh_key rows=%d",
        stats["n_missing_before"],
        stats["n_missing_after"],
        stats["n_imputed_from_lookup"],
        stats["n_imputed_from_town"],
        int(out["mesh_key"].notna().sum()) if "mesh_key" in out.columns else 0,
    )
    return out, stats


def load_raw(cfg: dict[str, Any]) -> pd.DataFrame:
    source_mode = str(cfg.get("io", {}).get("source", {}).get("mode", "raw_glob")).lower()
    if source_mode in {"ota_excel", "ota", "太田市"}:
        return load_ota_excel(cfg)

    raw_dir = Path(cfg["paths"]["raw"])
    paths = (
        sorted(raw_dir.glob("*.csv"))
        + sorted(raw_dir.glob("*.xlsx"))
        + sorted(raw_dir.glob("*.xls"))
    )
    if not paths:
        raise FileNotFoundError(
            f"No raw CSV/Excel files in {raw_dir}. Place capture data there first."
        )
    frames = [read_table(p, cfg["io"]["encoding_candidates"]) for p in paths]
    df = pd.concat(frames, ignore_index=True)
    logger.info("Loaded %d rows from %d files", len(df), len(paths))
    return df


def standardize_columns(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    rename = cfg["schema"]["rename_map"]
    out = df.rename(columns={k: v for k, v in rename.items() if k in df.columns}).copy()
    out.columns = (
        out.columns.astype(str).str.strip().str.replace(r"\s+", "_", regex=True).str.lower()
    )
    return out


def clean(df: pd.DataFrame, cfg: dict[str, Any]) -> tuple[pd.DataFrame, CleaningReport]:
    report = CleaningReport(n_raw=len(df))
    out = standardize_columns(df, cfg)

    if "capture_date" in out.columns:
        out["capture_date"] = out["capture_date"].map(parse_japanese_date)
    if "capture_time" in out.columns:
        out["capture_minutes"] = out["capture_time"].map(parse_time_to_minutes)
        out["capture_hour"] = (out["capture_minutes"] // 60).astype("Float64")
        out["capture_minute"] = (out["capture_minutes"] % 60).astype("Float64")

    report.n_missing_date = (
        int(out["capture_date"].isna().sum()) if "capture_date" in out.columns else 0
    )

    if "sex" in out.columns:
        sex_map = {str(k).strip(): v for k, v in cfg["cleaning"]["sex_map"].items()}
        out["sex"] = (
            out["sex"]
            .astype(str)
            .str.strip()
            .map(lambda x: sex_map.get(x, x.lower() if isinstance(x, str) else x))
        )
        out.loc[~out["sex"].isin(["male", "female"]), "sex"] = np.nan
        report.n_missing_sex = int(out["sex"].isna().sum())
        report.sex_value_counts = out["sex"].value_counts(dropna=False).to_dict()

    if "district" in out.columns:
        # Keep true missing as NA (do not stringify to "nan")
        dist = out["district"].map(
            lambda v: pd.NA
            if _is_missing_district(v)
            else str(v).strip().replace(" ", "").replace("\u3000", "")
        )
        out["district"] = dist
    if "address" in out.columns:
        out["address"] = (
            out["address"].astype(str).str.strip().str.replace(r"\s+", " ", regex=True)
        )

    # Infer district for 2022 (no 地区) and 2025 (メッシュ番号/４分割 instead of 地区)
    out, dist_stats = impute_district_from_address(out)
    if dist_stats["n_imputed_from_lookup"] or dist_stats["n_imputed_from_town"]:
        report.notes.append(
            "District imputed from address/town lookup: "
            f"lookup={dist_stats['n_imputed_from_lookup']}, "
            f"town_fallback={dist_stats['n_imputed_from_town']}, "
            f"still_missing={dist_stats['n_missing_after']}"
        )
    if "district" in out.columns:
        report.district_value_counts = (
            out["district"].value_counts(dropna=False).head(50).to_dict()
        )

    # Excel 特記事項 / related fields often mix ints and Japanese strings.
    for col in (
        "notes",
        "tool",
        "dispatch_person",
        "source_file",
        "source_sheet",
        "mesh_id",
        "mesh_quad",
        "mesh_key",
        "address_town",
    ):
        if col in out.columns:
            out[col] = out[col].map(lambda v: None if pd.isna(v) else str(v).strip())

    bl = cfg["cleaning"]["body_length_cm"]
    wt = cfg["cleaning"]["weight_kg"]
    if "body_length_cm" in out.columns:
        out["body_length_cm"] = pd.to_numeric(out["body_length_cm"], errors="coerce")
        bad = (out["body_length_cm"] < bl["min"]) | (out["body_length_cm"] > bl["max"])
        report.n_impossible_length = int(bad.fillna(False).sum())
        out.loc[bad.fillna(False), "body_length_cm"] = np.nan
    if "weight_kg" in out.columns:
        out["weight_kg"] = pd.to_numeric(out["weight_kg"], errors="coerce")
        bad = (out["weight_kg"] < wt["min"]) | (out["weight_kg"] > wt["max"])
        report.n_impossible_weight = int(bad.fillna(False).sum())
        out.loc[bad.fillna(False), "weight_kg"] = np.nan

    if cfg["cleaning"]["drop_duplicates"]:
        subset = [c for c in cfg["cleaning"]["duplicate_subset"] if c in out.columns]
        before = len(out)
        out = out.drop_duplicates(subset=subset or None).reset_index(drop=True)
        report.notes.append(f"Dropped {before - len(out)} duplicates on {subset}")
    report.n_after_dedup = len(out)

    strategy = cfg["cleaning"]["missing_strategy"]["numeric"]
    if strategy == "median_by_sex_district" and {"sex", "district"}.issubset(out.columns):
        for col in ["body_length_cm", "weight_kg"]:
            if col in out.columns:
                out[col] = out.groupby(["sex", "district"], dropna=False)[col].transform(
                    lambda s: s.fillna(s.median())
                )
                out[col] = out[col].fillna(out[col].median())

    if "capture_date" in out.columns:
        out = out.sort_values("capture_date").reset_index(drop=True)
    out["record_id"] = np.arange(1, len(out) + 1)
    logger.info("Cleaning complete: %d -> %d rows", report.n_raw, report.n_after_dedup)
    return out, report
