"""Generate demo Parquet files under data/ (different schemas).

DISABLED by default (ALLOW_CSV_TO_PARQUET=1 to run). Product backend is data/parquet/trakmate_data/.
"""
from __future__ import annotations

import os
from pathlib import Path

if os.environ.get("ALLOW_CSV_TO_PARQUET", "").strip() != "1":
    print(
        "Sample Parquet generation is disabled. Use pre-built data under data/parquet/trakmate_data/.\n"
        "To run, set ALLOW_CSV_TO_PARQUET=1."
    )
    raise SystemExit(0)

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def main() -> None:
    DATA.mkdir(parents=True, exist_ok=True)

    base_times = pd.date_range("2026-04-15", periods=48, freq="h")

    # Battery / SOC — IMEI 123, 456
    df_soc = pd.DataFrame(
        {
            "imei": ["123"] * 24 + ["456"] * 24,
            "_time": list(base_times[:24]) + list(base_times[:24]),
            "soc": list(range(90, 66, -1)) + list(range(88, 64, -1)),
        }
    )
    df_soc.to_parquet(DATA / "battery.parquet", index=False)

    # Odometer + speed — IMEI 123, 789 (no soc)
    df_od = pd.DataFrame(
        {
            "imei": ["123"] * 20 + ["789"] * 20,
            "_time": list(pd.date_range("2026-04-16", periods=20, freq="30min"))
            + list(pd.date_range("2026-04-16", periods=20, freq="30min")),
            "odometer": [10000 + i * 0.5 for i in range(20)]
            + [5000 + i * 0.8 for i in range(20)],
            "speed": [0, 20, 40, 35, 0] * 4 + [10, 30, 25, 15, 5] * 4,
        }
    )
    df_od.to_parquet(DATA / "trip.parquet", index=False)

    print("Wrote:", DATA / "battery.parquet", DATA / "trip.parquet")


if __name__ == "__main__":
    main()
