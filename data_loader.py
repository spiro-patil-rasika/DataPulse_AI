"""
Cached manifest + helpers for dynamic telemetry loading.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

import pandas as pd
import streamlit as st

from data_processor import (
    collect_parquet_manifest,
    compute_time_window,
    is_meaningful_ui_column,
    load_all_parquets,
    union_columns_from_paths,
)
from parquet_shard_cache import clear_parquet_shard_cache
from telemetry_config import PARQUET_DATA_ROOT

# Final telemetry backend: pre-built hourly Parquet under this tree only (no CSV ingest).
DATA_DIR = PARQUET_DATA_ROOT


@st.cache_data(show_spinner=False)
def cached_manifest(data_root: str, revision: int) -> pd.DataFrame:
    return collect_parquet_manifest(Path(data_root))


@st.cache_data(show_spinner=False)
def cached_union_columns(data_root: str, revision: int) -> list[str]:
    m = cached_manifest(data_root, revision)
    if m.empty:
        return []
    if "hour_start" in m.columns:
        m = m.sort_values("hour_start", ascending=False, na_position="last")
    paths = m["path"].tolist()[:64]
    return union_columns_from_paths(paths, max_files=64)


def clear_data_cache() -> None:
    cached_manifest.clear()
    cached_union_columns.clear()
    cached_load_telemetry.clear()
    clear_parquet_shard_cache()


def parquet_file_count(data_root: Path | None = None) -> int:
    root = data_root or DATA_DIR
    try:
        return len(list(Path(root).rglob("*.parquet")))
    except OSError:
        return 0


def get_available_columns(data_root: Path | None = None, revision: int = 0) -> list[str]:
    root = str((data_root or DATA_DIR).resolve())
    cols = cached_union_columns(root, int(revision))
    reserved = {"_time", "imei", "supplier"}
    return [c for c in cols if c.lower() not in reserved and is_meaningful_ui_column(str(c))]


def stable_parsed_key(parsed: dict[str, Any]) -> str:
    keys = (
        "imei",
        "supplier",
        "associate",
        "days",
        "hours",
        "date_iso",
        "calendar",
        "columns",
        "analysis",
        "all_columns",
    )
    return json.dumps({k: parsed.get(k) for k in keys}, sort_keys=True, default=str)


@st.cache_data(show_spinner="Loading telemetry…", max_entries=64)
def cached_load_telemetry(
    parsed_key: str,
    data_root: str,
    revision: int,
) -> tuple[pd.DataFrame, dict[str, Any], list[str]]:
    parsed: dict[str, Any] = json.loads(parsed_key)
    root = Path(data_root)
    root_s = str(root.resolve())
    manifest = cached_manifest(root_s, int(revision))
    avail = get_available_columns(root, int(revision))

    days = int(parsed.get("days") or 1)
    hours = parsed.get("hours")
    date_iso = parsed.get("date_iso")
    calendar = parsed.get("calendar")
    supplier_q = parsed.get("supplier")

    t0, t1, win_label = compute_time_window(
        manifest,
        days=days,
        hours=int(hours) if hours is not None else None,
        date_iso=str(date_iso) if date_iso else None,
        calendar=str(calendar) if calendar else None,
    )

    span_hours = max(1.0, (t1 - t0).total_seconds() / 3600.0)
    h_int = int(hours) if hours is not None else 0
    if h_int > 0:
        span_hours = max(span_hours, float(h_int))
    # Only hourly shards overlapping the window (+ cushion). Hard cap keeps demo queries snappy.
    max_files = min(96, int(span_hours) + 10)

    df, meta = load_all_parquets(
        root,
        manifest=manifest,
        window_start=t0,
        window_end=t1,
        supplier=str(supplier_q).strip() if supplier_q else None,
        max_files=max_files,
        revision=int(revision),
        cache_shards=True,
    )
    meta["time_window_label"] = win_label
    meta["window_start"] = str(t0)
    meta["window_end"] = str(t1)
    meta["available_columns"] = avail
    return df, meta, avail


def load_telemetry_for_parsed(
    parsed: dict[str, Any],
    *,
    data_root: Path | None = None,
    revision: int = 0,
) -> tuple[pd.DataFrame, dict[str, Any], list[str]]:
    """
    Selective parquet load + merge. Returns (df, load_meta, available_columns).
    Cached per parsed intent + data root + revision (use "Reload data" after changing Parquet files).
    """
    root = Path(data_root or DATA_DIR)
    return cached_load_telemetry(
        stable_parsed_key(parsed),
        str(root.resolve()),
        int(revision),
    )


def apply_signal_focus(parsed: dict[str, Any], focus: str) -> dict[str, Any]:
    out = {**parsed}
    if focus == "SOC":
        if "soc" not in out.get("columns", []):
            out["columns"] = list(dict.fromkeys(["soc"] + list(out.get("columns") or [])))
        if out.get("analysis") not in ("soc_drop",):
            out["analysis"] = "soc"
    elif focus == "Mileage":
        cols = list(out.get("columns") or [])
        if "odometer" not in cols:
            cols = list(dict.fromkeys(cols + ["odometer"]))
        out["columns"] = cols
        out["analysis"] = "mileage"
    elif focus == "All":
        out["all_columns"] = True
    return out
