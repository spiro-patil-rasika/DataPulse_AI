"""
Ingest CSV files from ./csv/, derive supplier from filename, clean columns,
split by calendar date + hour into Parquet shards:
  data/parquet/{supplier}/YYYY/MM/DD/YYYYMMDDHH.parquet

Uses explicit CSV parsing (sep, encoding), drops Unnamed* columns, never writes index.

DISABLED by default (ALLOW_CSV_TO_PARQUET=1 to run). The app reads only data/parquet/trakmate_data/.
"""
from __future__ import annotations

import os
import sys

if os.environ.get("ALLOW_CSV_TO_PARQUET", "").strip() != "1":
    print(
        "CSV → Parquet split is disabled. Use pre-built shards under data/parquet/trakmate_data/.\n"
        "To run this script, set environment variable ALLOW_CSV_TO_PARQUET=1."
    )
    raise SystemExit(0)
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from data_processor import clean_telemetry_frame, normalize_columns  # noqa: E402

CSV_ROOT = ROOT / "csv"
PARQUET_ROOT = ROOT / "data" / "parquet"


def _read_csv_flexible(csv_path: Path) -> pd.DataFrame:
    with open(csv_path, "r", encoding="utf-8-sig", errors="replace") as f:
        first = f.readline()

    kw: dict = {"sep": ",", "encoding": "utf-8-sig", "low_memory": False}
    if first.lstrip().startswith("#"):
        kw["comment"] = "#"

    return pd.read_csv(csv_path, **kw)


def _prepare_clean_frame(df: pd.DataFrame) -> pd.DataFrame:
    df = clean_telemetry_frame(df)
    df = normalize_columns(df)
    df = clean_telemetry_frame(df)

    lower_map = {str(c).strip().lower(): c for c in df.columns}
    if "_time" not in df.columns:
        for alt in ("time", "timestamp", "ts", "datetime", "date"):
            if alt in lower_map:
                df = df.rename(columns={lower_map[alt]: "_time"})
                break

    if "_time" not in df.columns:
        return df

    df["_time"] = pd.to_datetime(df["_time"], errors="coerce", utc=True)
    df = df.dropna(subset=["_time"]).sort_values("_time")
    return clean_telemetry_frame(df)


def split_one_csv(csv_path: Path) -> int:
    supplier = csv_path.stem
    raw = _read_csv_flexible(csv_path)
    df = _prepare_clean_frame(raw)

    if "_time" not in df.columns or df.empty:
        print(
            f"Skip {csv_path.name}: no parseable _time after cleaning. "
            f"First columns: {list(raw.columns)[:12]}"
        )
        return 0

    df["date"] = df["_time"].dt.date
    df["hour"] = df["_time"].dt.hour

    written = 0
    for (d, h), chunk in df.groupby(["date", "hour"], sort=False):
        chunk = chunk.drop(columns=["date", "hour"], errors="ignore")
        chunk = chunk.sort_values("_time")
        chunk = clean_telemetry_frame(chunk)
        y, m, day = d.year, d.month, d.day
        out_dir = PARQUET_ROOT / supplier / f"{y:04d}" / f"{m:02d}" / f"{day:02d}"
        out_dir.mkdir(parents=True, exist_ok=True)
        fname = f"{y:04d}{m:02d}{day:02d}{int(h):02d}.parquet"
        out_path = out_dir / fname
        chunk.to_parquet(out_path, index=False)
        written += 1

    print(f"{supplier}: wrote {written} hourly parquet file(s)")
    return written


def main() -> int:
    print(f"CSV folder: {CSV_ROOT.resolve()}")
    if not CSV_ROOT.is_dir():
        print(f"Create folder: {CSV_ROOT}")
        return 1

    csvs = sorted(CSV_ROOT.glob("*.csv"))
    if not csvs:
        print(f"No *.csv in {CSV_ROOT}")
        return 1

    total = 0
    for c in csvs:
        total += split_one_csv(c)

    print(f"Done. Hourly Parquet files: {total} → {PARQUET_ROOT.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
