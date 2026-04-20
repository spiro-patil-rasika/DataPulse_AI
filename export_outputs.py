"""
Write each successful query run to disk: result.csv (strict tabular export) + result.json (metadata + intent).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from data_processor import clean_telemetry_frame

EXPORTS_DIR = Path(__file__).resolve().parent / "exports"


def save_run_artifacts(pkg: dict[str, Any]) -> Path:
    """
    Creates exports/run_YYYYMMDD_HHMMSS/ with:
    - result.csv  (UTF-8, same as dashboard export)
    - result.json (parsed intent, load summary, row counts — JSON only, no CSV inside)
    """
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = pd.Timestamp.now(tz="UTC").strftime("%Y%m%d_%H%M%S")
    run_dir = EXPORTS_DIR / f"run_{ts}"
    run_dir.mkdir(parents=True, exist_ok=True)

    df_view: pd.DataFrame = clean_telemetry_frame(pkg["df_view"])
    csv_path = run_dir / "result.csv"
    df_view.to_csv(csv_path, index=False, encoding="utf-8")

    load_meta = dict(pkg.get("load_meta") or {})
    paths = load_meta.pop("paths_used", None)
    load_meta_slim = {
        **load_meta,
        "paths_used_count": len(paths) if paths else 0,
    }

    payload: dict[str, Any] = {
        "user_query": pkg.get("user_query"),
        "parsed_intent": pkg.get("parsed"),
        "analysis": pkg.get("analysis"),
        "display_columns": pkg.get("display_cols"),
        "row_count": int(len(df_view)),
        "load_meta": load_meta_slim,
        "available_columns": pkg.get("available_columns"),
        "missing_requested_columns": pkg.get("missing"),
    }

    json_path = run_dir / "result.json"
    json_path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")

    return run_dir
