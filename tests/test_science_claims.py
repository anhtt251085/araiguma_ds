import numpy as np
import pandas as pd

from src.habitat_model import CIRCULAR_EXCLUDE, COVARIATES, _spatial_block_id
from src.i18n import STRINGS
from src.intensity_model import _calendar_daily
from src.st_hotspot import _full_lattice
from src.utils import wrap_hour_delta


def test_wrap_hour_delta_morning_after_evening_sunset():
    # 10:00 check, 18:30 sunset → about -8.5 h, not +1
    d = wrap_hour_delta(10.0, 18.5)
    assert d < -7.0
    assert d > -10.0


def test_wrap_hour_delta_just_after_sunset():
    d = wrap_hour_delta(19.0, 18.5)
    assert 0.4 < d < 0.6


def test_i18n_key_parity():
    assert set(STRINGS["en"]) == set(STRINGS["ja"])


def test_rsf_excludes_circular_features():
    assert "habitat_suitability" not in COVARIATES
    assert "habitat_suitability" in CIRCULAR_EXCLUDE
    assert "district_forest_pct" in CIRCULAR_EXCLUDE


def test_spatial_block_id():
    x = pd.Series([0.0, 2100.0, 2100.0])
    y = pd.Series([0.0, 0.0, 50.0])
    b = _spatial_block_id(x, y, 2000)
    assert b.iloc[1] == b.iloc[2]
    assert b.iloc[0] != b.iloc[1]


def test_intensity_calendar_includes_weekend_zeros():
    df = pd.DataFrame(
        {
            "capture_date": pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-05"]),  # Mon Tue Fri
            "temperature_2m": [5.0, 6.0, 7.0],
        }
    )
    daily = _calendar_daily(df)
    assert len(daily) == 5  # Mon–Fri inclusive
    assert set(daily["is_weekend"]) <= {0, 1}
    # 2024-01-06 is Saturday but range is to Friday 5th
    assert float(daily["n_captures"].sum()) == 3.0


def test_st_lattice_includes_zero_cells():
    data = pd.DataFrame(
        {
            "month": pd.to_datetime(["2024-01-01", "2024-02-01"]),
            "cx": [1, 1],
            "cy": [1, 2],
            "n_dummy": [1, 1],
        }
    )
    # _full_lattice expects capture-like assigned cells with n via groupby — feed as assigned captures
    assigned = pd.DataFrame(
        {
            "month": pd.to_datetime(["2024-01-01", "2024-01-01", "2024-02-01"]),
            "cx": [1, 1, 2],
            "cy": [1, 1, 1],
        }
    )
    panel, months = _full_lattice(assigned, cell_m=1000)
    assert len(months) == 2
    # bbox cx 1–2, cy 1–1 → 2 cells × 2 months = 4, plus cy from data... cy only 1
    assert (panel["n"] == 0).any()
    assert len(panel) >= 4
