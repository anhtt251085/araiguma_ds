import numpy as np
import pandas as pd

from src.feature_engineering import (
    add_biological_features,
    add_temporal_features,
    build_features,
)
from src.preprocessing import clean
from src.utils import load_config


def _mini_cfg():
    return {
        "schema": {
            "rename_map": {
                "Capture Date": "capture_date",
                "Capture Time": "capture_time",
                "Tool": "tool",
                "Address": "address",
                "District": "district",
                "Sex": "sex",
                "Body Length": "body_length_cm",
                "Weight": "weight_kg",
            }
        },
        "cleaning": {
            "drop_duplicates": True,
            "duplicate_subset": [
                "capture_date",
                "capture_time",
                "address",
                "sex",
                "body_length_cm",
                "weight_kg",
            ],
            "body_length_cm": {"min": 20, "max": 120},
            "weight_kg": {"min": 0.5, "max": 25.0},
            "sex_map": {"オス": "male", "メス": "female", "male": "male", "female": "female"},
            "missing_strategy": {"numeric": "median_by_sex_district", "categorical": "mode"},
        },
        "features": {
            "rolling_windows": [7, 30],
            "seasons": {
                "spring": [3, 4, 5],
                "summer": [6, 7, 8],
                "autumn": [9, 10, 11],
                "winter": [12, 1, 2],
            },
            "breeding_months": [2, 3, 4, 5],
            "harvest_months": [9, 10, 11],
            "age_thresholds_cm": {"juvenile_max": 45, "subadult_max": 55},
        },
    }


def test_clean_and_features():
    raw = pd.DataFrame(
        {
            "Capture Date": ["2022-01-01", "令和4年2月1日", "2022-03-01"],
            "Capture Time": ["10:00", "22:15", "06:30"],
            "Tool": ["箱わな", "箱わな", "くくりわな"],
            "Address": ["A", "B", "C"],
            "District": ["中区", "中区", "東区"],
            "Sex": ["オス", "メス", "male"],
            "Body Length": [50.0, 48.0, 60.0],
            "Weight": [5.0, 4.5, 7.0],
        }
    )
    cfg = _mini_cfg()
    cleaned, report = clean(raw, cfg)
    assert report.n_after_dedup == 3
    assert set(cleaned["sex"].dropna()) <= {"male", "female"}

    featured = build_features(cleaned, cfg)
    assert "season" in featured.columns
    assert "bci_w_over_l" in featured.columns
    assert "breeding_season" in featured.columns


def test_temporal_order_features():
    cfg = _mini_cfg()
    df = pd.DataFrame(
        {
            "capture_date": pd.to_datetime(["2022-01-01", "2022-01-02", "2022-01-10"]),
            "capture_hour": [10, 11, 12],
            "district": ["A", "A", "A"],
            "sex": ["male", "female", "male"],
            "body_length_cm": [50.0, 48.0, 55.0],
            "weight_kg": [5.0, 4.5, 6.0],
            "record_id": [1, 2, 3],
        }
    )
    out = add_temporal_features(df, cfg)
    assert out["days_since_first"].iloc[-1] == 9
    bio = add_biological_features(out, cfg)
    assert bio["age_class"].notna().all()
