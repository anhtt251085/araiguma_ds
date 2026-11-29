from src.utils import fdr_bh, parse_japanese_date, parse_time_to_minutes


def test_reiwa_parse():
    assert parse_japanese_date("令和4年5月3日").year == 2022
    assert parse_japanese_date("令和4年5月3日").month == 5
    assert parse_japanese_date("2023-08-15").year == 2023


def test_time_parse():
    assert parse_time_to_minutes("14:30") == 14 * 60 + 30
    assert parse_time_to_minutes("0930") == 9 * 60 + 30


def test_fdr_bh_all_null():
    reject = fdr_bh([0.9, 0.8, 0.7], alpha=0.05)
    assert reject.sum() == 0


def test_fdr_bh_strong():
    reject = fdr_bh([1e-8, 0.2, 0.3], alpha=0.05)
    assert bool(reject[0]) is True
