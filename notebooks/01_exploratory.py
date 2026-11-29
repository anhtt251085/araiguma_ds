"""
Exploratory notebook scaffold.

Usage:
  1. Run: python scripts/generate_sample_data.py
  2. Run: python -m src.pipeline --config config.yaml
  3. Open this notebook and explore outputs.
"""

# %%
from pathlib import Path

import pandas as pd

enriched = Path("data/enriched/captures_enriched.parquet")
if enriched.exists():
    df = pd.read_parquet(enriched)
    print(df.shape)
    display(df.head())
else:
    print("Run the pipeline first.")

# %%
metrics = Path("outputs/tables/regression_metrics.csv")
if metrics.exists():
    display(pd.read_csv(metrics))
