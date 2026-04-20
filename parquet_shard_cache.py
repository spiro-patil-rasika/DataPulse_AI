"""
Streamlit-cached reads of individual Parquet shards (read-only; never writes).
Used by the app to avoid re-parsing the same hourly files across reruns.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st


@st.cache_data(show_spinner=False, max_entries=1024)
def read_parquet_shard_cached(path_str: str, revision: int) -> pd.DataFrame:
    # Local import: data_processor must finish loading before this runs.
    import data_processor as dp

    path = Path(path_str)
    df = pd.read_parquet(path)
    df = dp.normalize_columns(df)
    df = dp.clean_telemetry_frame(df)
    if "_time" in df.columns:
        df["_time"] = pd.to_datetime(df["_time"], errors="coerce", utc=True)
        df = df.dropna(subset=["_time"]).sort_values("_time")
    df = dp.prune_columns_for_ui(df)
    return df


def clear_parquet_shard_cache() -> None:
    read_parquet_shard_cached.clear()
