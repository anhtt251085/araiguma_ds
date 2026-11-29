"""Generate synthetic capture data for smoke-testing the pipeline."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


TOOLS = ["箱わな", "くくりわな", "捕獲檻"]
ADDRESSES = [
    ("名古屋市中区栄1-1", "中区", 35.1681, 136.9066),
    ("名古屋市東区泉2-3", "東区", 35.1802, 136.9260),
    ("名古屋市西区幅下4-5", "西区", 35.1890, 136.8800),
    ("名古屋市南区豊田6-7", "南区", 35.0950, 136.9100),
    ("名古屋市北区志賀町8-9", "北区", 35.2100, 136.9105),
    ("名古屋市緑区鳴海町10", "緑区", 35.0700, 136.9600),
    ("名古屋市天白区植田11", "天白区", 35.1220, 136.9850),
]


def generate(n: int = 400, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    start = pd.Timestamp("2022-01-01")
    end = pd.Timestamp("2025-12-31")
    days = (end - start).days
    dates = [start + pd.Timedelta(days=int(x)) for x in rng.integers(0, days + 1, size=n)]
    sexes = rng.choice(["オス", "メス", "male", "female"], size=n, p=[0.35, 0.35, 0.15, 0.15])
    lengths = rng.normal(55, 8, size=n).clip(30, 90)
    # allometric-ish weights with sex effect
    sex_effect = np.where(np.isin(sexes, ["オス", "male"]), 1.2, 0.0)
    weights = (0.0025 * lengths**2 + sex_effect + rng.normal(0, 0.8, size=n)).clip(1.5, 18)

    # sprinkle Reiwa strings for parser testing
    date_strs = []
    for d in dates:
        if rng.random() < 0.15 and d.year >= 2019:
            reiwa = d.year - 2018
            date_strs.append(f"令和{reiwa}年{d.month}月{d.day}日")
        else:
            date_strs.append(d.strftime("%Y-%m-%d"))

    hours = rng.integers(0, 24, size=n)
    minutes = rng.integers(0, 60, size=n)
    times = [f"{h:02d}:{m:02d}" for h, m in zip(hours, minutes)]

    addr_idx = rng.integers(0, len(ADDRESSES), size=n)
    addresses = [ADDRESSES[i][0] for i in addr_idx]
    districts = [ADDRESSES[i][1] for i in addr_idx]
    lats = [ADDRESSES[i][2] + rng.normal(0, 0.005) for i in addr_idx]
    lons = [ADDRESSES[i][3] + rng.normal(0, 0.005) for i in addr_idx]

    df = pd.DataFrame(
        {
            "Capture Date": date_strs,
            "Capture Time": times,
            "Tool": rng.choice(TOOLS, size=n),
            "Address": addresses,
            "District": districts,
            "Sex": sexes,
            "Body Length": np.round(lengths, 1),
            "Weight": np.round(weights, 2),
            "Latitude": np.round(lats, 6),
            "Longitude": np.round(lons, 6),
        }
    )
    return df.sort_values("Capture Date").reset_index(drop=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int, default=400)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", default="data/raw/synthetic_captures.csv")
    args = parser.parse_args()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    df = generate(args.n, args.seed)
    df.to_csv(out, index=False, encoding="utf-8-sig")
    print(f"Wrote {len(df)} rows -> {out}")


if __name__ == "__main__":
    main()
