"""
Split a telemetry CSV into multiple Parquet files (SOC vs odometer / speed lanes).

DISABLED by default (ALLOW_CSV_TO_PARQUET=1 to run).

Usage:
  python scripts/split_sample_csv_to_parquets.py
  python scripts/split_sample_csv_to_parquets.py path/to/influx.data_uniquedata_80_90.csv

Defaults:
  Looks for data/csv/influx.data_uniquedata_80_90.csv then any *.csv in data/csv/
  Writes data/soc_data.parquet, data/odometer_data.parquet (+ speed if column exists)
"""
from __future__ import annotations

import os
import sys

if os.environ.get("ALLOW_CSV_TO_PARQUET", "").strip() != "1":
    print(
        "This CSV sample splitter is disabled. The app reads only data/parquet/trakmate_data/.\n"
        "To run, set ALLOW_CSV_TO_PARQUET=1."
    )
    raise SystemExit(0)
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CSV_DIR = DATA / "csv"


def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    rename: dict[str, str] = {}
    lower_map = {c.lower(): c for c in out.columns}

    if "_time" not in out.columns:
        for key in ("_time", "time", "timestamp", "ts", "datetime", "date"):
            if key in lower_map:
                rename[lower_map[key]] = "_time"
                break

    if "imei" not in out.columns:
        for key in ("imei", "device_id", "vehicle_id"):
            if key in lower_map:
                rename[lower_map[key]] = "imei"
                break

    if rename:
        out = out.rename(columns=rename)

    fix_case: dict[str, str] = {}
    for c in out.columns:
        k = str(c).strip().lower()
        if k in ("soc", "odometer", "speed") and c != k:
            fix_case[c] = k
    if fix_case:
        out = out.rename(columns=fix_case)

    return out


def find_input_csv(arg: str | None) -> Path | None:
    if arg:
        p = Path(arg)
        return p if p.is_file() else None
    candidate = CSV_DIR / "influx.data_uniquedata_80_90.csv"
    if candidate.is_file():
        return candidate
    csvs = sorted(CSV_DIR.glob("*.csv"))
    return csvs[0] if csvs else None


def main() -> None:
    src = find_input_csv(sys.argv[1] if len(sys.argv) > 1 else None)
    if not src:
        print("No CSV found. Place a file at:")
        print(f"  {CSV_DIR / 'influx.data_uniquedata_80_90.csv'}")
        print("or pass path as argument.")
        sys.exit(1)

    DATA.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(src, low_memory=False)
    df = _normalize_columns(df)

    if "_time" in df.columns:
        df["_time"] = pd.to_datetime(df["_time"], errors="coerce")

    base_cols = [c for c in ("imei", "_time") if c in df.columns]

    def write_lane(name: str, extra: list[str]) -> None:
        cols = base_cols + [c for c in extra if c in df.columns]
        if len(cols) <= len(base_cols):
            return
        sub = df[cols].dropna(how="all", subset=[c for c in extra if c in df.columns])
        if sub.empty:
            return
        out_path = DATA / f"{name}.parquet"
        sub.to_parquet(out_path, index=False)
        print("Wrote", out_path, "rows", len(sub))

    write_lane("soc_data", ["soc"])
    write_lane("odometer_data", ["odometer"])
    write_lane("speed_data", ["speed"])

    print("Done. Loaded by app via data/*.parquet merge.")


if __name__ == "__main__":
    main()
