"""
On-disk Parquet telemetry layout (read-only for the app).

Hive hourly layout:
  data/parquet/<PARQUET_DATASET_NAME>/YYYY/MM/DD/YYYYMMDDHH.parquet
"""
from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent

# Dataset folder under data/parquet/ (supplier tag in merged frames = this basename).
PARQUET_DATASET_NAME = "trakmate_data"

PARQUET_DATA_ROOT = PROJECT_ROOT / "data" / "parquet" / PARQUET_DATASET_NAME


def parquet_relative_hint() -> str:
    return f"data/parquet/{PARQUET_DATASET_NAME}/"
