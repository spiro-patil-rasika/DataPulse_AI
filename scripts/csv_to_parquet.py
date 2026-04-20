"""
Convert all CSV files under data/csv/ to Parquet in data/ (one .parquet per .csv).

DISABLED by default: the product reads only pre-built Parquet under data/parquet/trakmate_data/.
Re-enable with environment variable ALLOW_CSV_TO_PARQUET=1.

Usage (from project root):
  python scripts/csv_to_parquet.py

Optional:
  python scripts/csv_to_parquet.py --input path/to/csv_folder --output data
"""
from __future__ import annotations

import argparse
import os
import sys

if os.environ.get("ALLOW_CSV_TO_PARQUET", "").strip() != "1":
    print(
        "CSV → Parquet conversion is disabled. The app uses read-only hourly shards under data/parquet/trakmate_data/.\n"
        "To run this script, set environment variable ALLOW_CSV_TO_PARQUET=1."
    )
    raise SystemExit(0)
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from data_processor import clean_telemetry_frame  # noqa: E402


def _read_csv_flexible(csv_path: Path) -> pd.DataFrame:
    with open(csv_path, "r", encoding="utf-8-sig", errors="replace") as f:
        first = f.readline()
    kw: dict = {"sep": ",", "low_memory": False, "encoding": "utf-8-sig"}
    if first.lstrip().startswith("#"):
        kw["comment"] = "#"
    return pd.read_csv(csv_path, **kw)


def _normalize_telemetry_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Map common time / IMEI header variants so the app filters work."""
    out = df.copy()
    rename: dict[str, str] = {}

    lower_map = {str(c).strip().lower(): c for c in out.columns}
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

    # Lowercase common measurement headers (SOC → soc) so parser + app match CSV exports
    fix_case: dict[str, str] = {}
    for c in out.columns:
        k = str(c).strip().lower()
        if k in ("soc", "odometer", "speed") and c != k:
            fix_case[c] = k
    if fix_case:
        out = out.rename(columns=fix_case)

    return out


def convert_folder(input_dir: Path, output_dir: Path) -> list[Path]:
    input_dir = input_dir.resolve()
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    csv_files = sorted(input_dir.glob("*.csv"))
    if not csv_files:
        return []

    written: list[Path] = []
    for csv_path in csv_files:
        df = _read_csv_flexible(csv_path)
        df = _normalize_telemetry_columns(df)
        df = clean_telemetry_frame(df)
        if "_time" in df.columns:
            df["_time"] = pd.to_datetime(df["_time"], errors="coerce", utc=True)
            df = df.dropna(subset=["_time"]).sort_values("_time")
        df = clean_telemetry_frame(df)

        out_path = output_dir / f"{csv_path.stem}.parquet"
        df.to_parquet(out_path, index=False)
        written.append(out_path)

    return written


def main() -> None:
    p = argparse.ArgumentParser(description="CSV → Parquet for DataPulse_AI data/")
    p.add_argument(
        "--input",
        type=Path,
        default=ROOT / "data" / "csv",
        help="Folder containing .csv files (default: data/csv)",
    )
    p.add_argument(
        "--output",
        type=Path,
        default=ROOT / "data",
        help="Folder for .parquet output (default: data)",
    )
    args = p.parse_args()

    if not args.input.is_dir():
        print(f"Input folder not found: {args.input}")
        print("Create it and add your .csv files, e.g.:")
        print(f"  {args.input}")
        raise SystemExit(1)

    paths = convert_folder(args.input, args.output)
    if not paths:
        print(f"No .csv files in {args.input}")
        raise SystemExit(0)

    print("Wrote:")
    for path in paths:
        print(" ", path)


if __name__ == "__main__":
    main()
