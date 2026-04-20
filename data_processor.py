"""
Telemetry data: normalization, hierarchical Parquet loading, filters, SOC / mileage helpers.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Iterable, Literal, Optional

import pandas as pd

Mode = Literal["adj_sum", "sum_positive", "net"]


def soc_consumed_from_series(
    values: Iterable,
    mode: Mode = "sum_positive",
    max_diff_abs: Optional[float] = None,
) -> float:
    s = pd.Series(list(values))
    s = pd.to_numeric(s, errors="coerce").dropna().reset_index(drop=True)

    if s.empty or len(s) == 1:
        return 0.0

    prev = s.iloc[:-1].astype(float).reset_index(drop=True)
    nxt = s.iloc[1:].astype(float).reset_index(drop=True)
    adj = prev - nxt

    if max_diff_abs is not None:
        adj = adj.where(adj.abs() <= float(max_diff_abs), other=0.0)

    pos = adj[adj > 0]
    return float(pos.sum()) if not pos.empty else 0.0


def detect_soc_consumption(df: pd.DataFrame) -> float:
    if "soc" not in df.columns:
        return 0.0
    return soc_consumed_from_series(df["soc"].tolist())


def calculate_mileage(df: pd.DataFrame) -> dict[str, Any]:
    if "odometer" not in df.columns:
        return {
            "km_run": 0.0,
            "start_odometer": None,
            "end_odometer": None,
        }

    df = df.copy()
    df = df[df["odometer"] != 0]

    if df.empty:
        return {"km_run": 0.0}

    if "_time" in df.columns:
        df["_time"] = pd.to_datetime(df["_time"], errors="coerce")
        df = df.sort_values("_time")

    df["odometer"] = pd.to_numeric(df["odometer"], errors="coerce")
    df = df.dropna(subset=["odometer"])

    if df.empty:
        return {"km_run": 0.0}

    start = float(df["odometer"].iloc[0])
    end = float(df["odometer"].iloc[-1])

    km_run = max(0, min(end - start, 500))

    return {
        "km_run": round(km_run, 2),
        "start_odometer": start,
        "end_odometer": end,
    }


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Map inconsistent supplier column names to canonical keys used by filters / charts.
    Does not drop original semantics beyond first-wins rename.
    """
    out = df.copy()
    lower_map = {str(c).strip().lower(): c for c in out.columns}

    def has(name: str) -> bool:
        return name.lower() in lower_map

    renames: dict[str, str] = {}

    if "_time" not in out.columns:
        for alt in ("_time", "time", "timestamp", "ts", "datetime", "date"):
            if alt in lower_map:
                renames[lower_map[alt]] = "_time"
                break

    # Canonical lowercase column name `imei` (Parquet may use IMEI / Imei / etc.).
    imei_src = lower_map.get("imei")
    if imei_src is not None:
        if imei_src != "imei":
            renames[imei_src] = "imei"
    else:
        for alt in ("device_id", "vehicle_id"):
            if alt in lower_map:
                renames[lower_map[alt]] = "imei"
                break

    if not has("odometer"):
        for alt in ("v_odometer", "mileage", "odo", "odometer_km"):
            if alt in lower_map:
                renames[lower_map[alt]] = "odometer"
                break

    if not has("soc"):
        for alt in ("battery_soc", "state_of_charge", "batt_soc"):
            if alt in lower_map:
                renames[lower_map[alt]] = "soc"
                break

    if not has("associate"):
        for alt in ("battery_associate", "assoc_id", "associate_id"):
            if alt in lower_map:
                renames[lower_map[alt]] = "associate"
                break

    if renames:
        out = out.rename(columns=renames)

    return out


def normalize_imei_token(v: Any) -> Optional[str]:
    """Normalize user / API IMEI tokens and dataframe cell values for equality checks."""
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    s = str(v).strip()
    if not s or s.lower() in ("nan", "none", "<na>", "nat"):
        return None
    s = s.replace(",", "")
    try:
        f = float(s)
        if abs(f - round(f)) < 1e-6:
            return str(int(round(f)))
    except ValueError:
        pass
    return s or None


def canonicalize_imei_series(s: pd.Series) -> pd.Series:
    """IMEI column as comparable strings (handles int/float/string, strips .0)."""
    if s is None or len(s) == 0:
        return s
    return s.map(lambda x: normalize_imei_token(x) or "")


def ensure_telemetry_identity_columns(df: pd.DataFrame) -> pd.DataFrame:
    """After load/merge: enforce `imei` name + dtype-safe string form for filtering."""
    if df is None or df.empty:
        return df
    out = normalize_columns(df.copy())
    lower_map = {str(c).strip().lower(): c for c in out.columns}
    src = lower_map.get("imei")
    if src is not None and src != "imei":
        out = out.rename(columns={src: "imei"})
    if "imei" in out.columns:
        out["imei"] = canonicalize_imei_series(out["imei"])
    return out


def restrict_to_requested_telemetry_columns(
    df: pd.DataFrame,
    *,
    all_columns: bool,
    columns: list[str],
    analysis: Optional[str],
) -> pd.DataFrame:
    """Keep identity + time + supplier + requested measurements (explicit column asks)."""
    if df is None or df.empty or all_columns:
        return df
    want_meas = [str(c).lower().strip() for c in (columns or []) if str(c).strip()]
    if not want_meas:
        return df
    if analysis == "mileage" and "odometer" not in want_meas and "odometer" in df.columns:
        want_meas = list(dict.fromkeys(want_meas + ["odometer"]))
    if analysis == "soc_drop" and "soc" not in want_meas and "soc" in df.columns:
        want_meas = list(dict.fromkeys(["soc"] + want_meas))
    base: list[str] = []
    for c in ("_time", "imei", "supplier", "associate"):
        if c in df.columns and c not in base:
            base.append(c)
    keep = list(base)
    for c in want_meas:
        if c in df.columns and c not in keep:
            keep.append(c)
    return df[[c for c in keep if c in df.columns]].copy()


def clean_telemetry_frame(df: pd.DataFrame) -> pd.DataFrame:
    """
    Remove pandas/CSV artifacts: Unnamed:* columns, stripped names, all-null cols, duplicate headers.
    Call after every read_csv / read_parquet and after concat.
    """
    if df is None or df.empty:
        return df

    out = df.copy()
    out.columns = pd.Index([str(c).strip() for c in out.columns])

    mask_unnamed = out.columns.str.match(r"^Unnamed", case=False, na=False)
    out = out.loc[:, ~mask_unnamed]

    out = out.loc[:, ~out.columns.duplicated(keep="first")]
    out = out.dropna(axis=1, how="all")
    return out


# Demo / Studio mode: keep UI and downloads fast; full warehouse scans are not required.
DEMO_ROW_CAP = 5000
DEMO_PREVIEW_ROWS = 100
DEMO_FULL_PREVIEW_ROWS = 5000
DEMO_MAX_EXPORT_COLUMNS = 20
_UI_BANNED_COLUMNS = frozenset(
    {
        "table",
        "result",
        "_measurement",
        "_start",
        "_stop",
    }
)


def is_meaningful_ui_column(name: str) -> bool:
    """False for Influx/system-style columns we never want in pickers or NL hints."""
    s = str(name).strip()
    if not s:
        return False
    sl = s.lower()
    if sl in _UI_BANNED_COLUMNS:
        return False
    if s.startswith("_") and sl != "_time":
        return False
    return True


def prune_columns_for_ui(df: pd.DataFrame) -> pd.DataFrame:
    """Drop technical / system columns; keep _time and normal measurements."""
    if df is None or df.empty:
        return df
    keep = [c for c in df.columns if is_meaningful_ui_column(str(c))]
    if not keep:
        return df.copy()
    return df.loc[:, keep].copy()


def apply_demo_row_cap(df: pd.DataFrame, cap: int = DEMO_ROW_CAP) -> tuple[pd.DataFrame, int]:
    """Trim to at most `cap` rows (preserving order). Returns (df, rows_before_cap)."""
    if df is None or df.empty:
        return df, 0
    n = len(df)
    if n <= cap:
        return df.reset_index(drop=True), n
    return df.iloc[:cap].reset_index(drop=True), n


def _parse_hour_filename(name: str) -> Optional[pd.Timestamp]:
    m = re.match(r"^(\d{4})(\d{2})(\d{2})(\d{2})\.parquet$", name, re.I)
    if not m:
        return None
    y, mo, d, h = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))
    try:
        return pd.Timestamp(year=y, month=mo, day=d, hour=h)
    except ValueError:
        return None


def _infer_supplier_from_relative(rel: Path, *, data_root: Optional[Path] = None) -> str:
    """
    Supplier tag for merged rows.
    - Legacy layout: parquet/<supplier>/...
    - Hive under a dataset folder (e.g. data/parquet/trakmate_data/YYYY/MM/DD/*.parquet): use folder name.
    """
    parts = rel.parts
    if len(parts) >= 2 and parts[0].lower() == "parquet":
        return parts[1]
    if parts and re.match(r"^\d{4}$", str(parts[0])) and data_root is not None:
        return data_root.name
    return rel.stem


def collect_parquet_manifest(data_root: Path) -> pd.DataFrame:
    """One row per parquet: path, supplier (from path or file stem), hour_start from filename if hive layout."""
    rows: list[dict[str, Any]] = []
    if not data_root.is_dir():
        return pd.DataFrame(columns=["path", "supplier", "hour_start"])

    for p in data_root.rglob("*.parquet"):
        try:
            rel = p.relative_to(data_root)
        except ValueError:
            continue
        supplier = _infer_supplier_from_relative(rel, data_root=data_root)
        hour_start = _parse_hour_filename(p.name)
        rows.append({"path": str(p.resolve()), "supplier": supplier, "hour_start": hour_start})

    return pd.DataFrame(rows)


def union_columns_from_paths(paths: list[str], max_files: int = 48) -> list[str]:
    cols: set[str] = set()
    try:
        import pyarrow.parquet as pq

        for p in paths[:max_files]:
            try:
                for n in pq.read_schema(p).names:
                    if n and not str(n).startswith("Unnamed"):
                        cols.add(n)
            except Exception:
                continue
    except ImportError:
        for p in paths[:max_files]:
            try:
                df = clean_telemetry_frame(pd.read_parquet(p))
                cols.update(c for c in df.columns if not str(c).startswith("Unnamed"))
            except Exception:
                continue
    return sorted(cols)


def _anchor_end(manifest: pd.DataFrame) -> pd.Timestamp:
    hs = manifest["hour_start"].dropna()
    if not hs.empty:
        return pd.Timestamp(hs.max()) + pd.Timedelta(hours=1)
    return pd.Timestamp.now()


def select_paths_for_window(
    manifest: pd.DataFrame,
    window_start: pd.Timestamp,
    window_end: pd.Timestamp,
    supplier: Optional[str],
    max_files: int = 800,
) -> list[str]:
    if manifest.empty:
        return []

    m = manifest.copy()
    if supplier:
        m = m[m["supplier"].str.lower() == supplier.strip().lower()]

    hierarchical = m["hour_start"].notna()
    sub = m[hierarchical & (m["hour_start"] >= window_start) & (m["hour_start"] < window_end)]
    paths = sub["path"].tolist()

    flat = m[~hierarchical]
    if supplier:
        flat = flat[flat["supplier"].str.lower() == supplier.strip().lower()]
    if flat.empty:
        return paths[:max_files]

    flat_paths = flat["path"].tolist()
    if not paths:
        return flat_paths[:max_files]
    return (paths + flat_paths)[:max_files]


def compute_time_window(
    manifest: pd.DataFrame,
    *,
    days: int = 1,
    hours: Optional[int] = None,
    date_iso: Optional[str] = None,
    calendar: Optional[str] = None,
) -> tuple[pd.Timestamp, pd.Timestamp, str]:
    """
    Returns (window_start, window_end, label) using max bucket in manifest as anchor.
    """
    anchor = _anchor_end(manifest)
    label_parts: list[str] = []

    if date_iso:
        try:
            d0 = pd.Timestamp(date_iso).normalize()
            day_end = d0 + pd.Timedelta(days=1)
            if hours is not None and int(hours) > 0:
                h = int(hours)
                t1 = min(anchor, day_end)
                t0 = t1 - pd.Timedelta(hours=h)
                if t0 < d0:
                    t0 = d0
                return t0, t1, f"{date_iso} · last {h} hour(s)"
            return d0, day_end, f"calendar day {date_iso}"
        except Exception:
            pass

    if calendar == "today":
        t1 = anchor
        t0_day = anchor.normalize()
        if hours is not None and int(hours) > 0:
            h = int(hours)
            t0 = max(t0_day, t1 - pd.Timedelta(hours=h))
            return t0, t1, f"today · last {h} hour(s) (data clock)"
        return t0_day, t1, "today (data clock)"
    if calendar == "yesterday":
        t1 = anchor.normalize()
        t0_day = t1 - pd.Timedelta(days=1)
        if hours is not None and int(hours) > 0:
            h = int(hours)
            t0 = max(t0_day, t1 - pd.Timedelta(hours=h))
            return t0, t1, f"yesterday · last {h} hour(s) (data clock)"
        return t0_day, t1, "yesterday (data clock)"

    if hours is not None and int(hours) > 0:
        t1 = anchor
        t0 = anchor - pd.Timedelta(hours=int(hours))
        return t0, t1, f"last {int(hours)} hour(s)"

    d = max(1, int(days))
    t1 = anchor
    t0 = anchor - pd.Timedelta(days=d)
    return t0, t1, f"last {d} day(s)"


def load_parquet_paths(
    paths: list[str],
    manifest: Optional[pd.DataFrame] = None,
    *,
    revision: int = 0,
    cache_shards: bool = False,
) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    path_to_sup: dict[str, str] = {}
    if manifest is not None and not manifest.empty:
        for _, row in manifest.iterrows():
            path_to_sup[str(Path(row["path"]).resolve())] = str(row["supplier"])

    for p in paths:
        path = Path(p)
        try:
            if cache_shards:
                from parquet_shard_cache import read_parquet_shard_cached

                # Copy so we never mutate the Streamlit-cached frame when attaching supplier.
                df = read_parquet_shard_cached(str(path.resolve()), int(revision)).copy()
            else:
                df = pd.read_parquet(path)
                df = normalize_columns(df)
                df = clean_telemetry_frame(df)
        except Exception:
            continue
        sup = path_to_sup.get(str(path.resolve()))
        if sup is None:
            sup = path.stem
        if "supplier" not in df.columns:
            df["supplier"] = sup
        if "_time" in df.columns:
            df["_time"] = pd.to_datetime(df["_time"], errors="coerce", utc=True)
            df = df.dropna(subset=["_time"]).sort_values("_time")
        frames.append(df)

    if not frames:
        return pd.DataFrame()
    merged = pd.concat(frames, ignore_index=True, join="outer", sort=False)
    merged = clean_telemetry_frame(merged)
    if "_time" in merged.columns:
        merged["_time"] = pd.to_datetime(merged["_time"], errors="coerce", utc=True)
        merged = merged.sort_values("_time", na_position="last")
    merged = prune_columns_for_ui(merged)
    merged = ensure_telemetry_identity_columns(merged)
    return merged


def load_all_parquets(
    data_dir: str | Path,
    *,
    manifest: Optional[pd.DataFrame] = None,
    window_start: Optional[pd.Timestamp] = None,
    window_end: Optional[pd.Timestamp] = None,
    supplier: Optional[str] = None,
    max_files: int = 800,
    revision: int = 0,
    cache_shards: bool = False,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """
    Load parquet data. If manifest + window provided, only touches hourly files in range.
    Returns (dataframe, load_meta).
    """
    root = Path(data_dir)
    if manifest is None or manifest.empty:
        manifest = collect_parquet_manifest(root)

    meta: dict[str, Any] = {
        "files_considered": len(manifest),
        "files_loaded": 0,
        "paths_used": [],
        "time_window_label": "",
        "window_start": None,
        "window_end": None,
        "records_merged": 0,
    }

    if manifest.empty:
        return pd.DataFrame(), meta

    if window_start is not None and window_end is not None:
        paths = select_paths_for_window(manifest, window_start, window_end, supplier, max_files=max_files)
        meta["time_window_label"] = f"{window_start} → {window_end}"
        meta["window_start"] = str(window_start)
        meta["window_end"] = str(window_end)
    else:
        paths = manifest["path"].tolist()[:max_files]

    meta["paths_used"] = paths
    meta["files_loaded"] = len(paths)

    if not paths:
        return pd.DataFrame(), meta

    df = load_parquet_paths(
        paths,
        manifest=manifest,
        revision=int(revision),
        cache_shards=cache_shards,
    )
    meta["records_merged"] = int(len(df))
    return df, meta


def normalize_time_column(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if "_time" in out.columns:
        out["_time"] = pd.to_datetime(out["_time"], errors="coerce", utc=True)
    return out


def filter_by_imei(df: pd.DataFrame, imei: Optional[str]) -> tuple[pd.DataFrame, bool]:
    if imei is None or str(imei).strip() == "":
        return df, True

    df = ensure_telemetry_identity_columns(df)
    if "imei" not in df.columns:
        print("[DataPulse] IMEI filter: no `imei` column after normalization — returning empty.", flush=True)
        return df.iloc[0:0].copy(), False

    needle = normalize_imei_token(imei)
    if not needle:
        return df, True

    n_before = len(df)
    print(f"[DataPulse] Filtering IMEI: {needle!r}", flush=True)
    print(f"[DataPulse] Rows before IMEI filter: {n_before}", flush=True)
    keys = canonicalize_imei_series(df["imei"])
    sub = df.loc[keys == needle].copy()
    n_after = len(sub)
    print(f"[DataPulse] Rows after IMEI filter: {n_after}", flush=True)
    return sub, n_after > 0


def filter_by_supplier(df: pd.DataFrame, supplier: Optional[str]) -> pd.DataFrame:
    if not supplier or str(supplier).strip() == "":
        return df
    if "supplier" not in df.columns:
        return df.iloc[0:0].copy()
    s = str(supplier).strip().lower()
    return df[df["supplier"].astype(str).str.lower() == s]


def filter_by_associate(df: pd.DataFrame, associate: Optional[str]) -> pd.DataFrame:
    if not associate or str(associate).strip() == "":
        return df
    if "associate" not in df.columns:
        return df.iloc[0:0].copy()
    a = str(associate).strip()
    return df[df["associate"].astype(str).str.strip() == a]


def filter_by_time_bounds(df: pd.DataFrame, t0: pd.Timestamp, t1: pd.Timestamp) -> pd.DataFrame:
    if df.empty or "_time" not in df.columns:
        return df
    d = normalize_time_column(df)
    # Influx / Parquet often yields UTC-aware _time; window bounds from manifest are naive.
    # Compare in UTC to avoid: TypeError between datetime64[ns, UTC] and Timestamp.
    col = pd.to_datetime(d["_time"], errors="coerce", utc=True)
    t0c = pd.Timestamp(t0)
    t1c = pd.Timestamp(t1)
    if t0c.tzinfo is None:
        t0c = t0c.tz_localize("UTC")
    else:
        t0c = t0c.tz_convert("UTC")
    if t1c.tzinfo is None:
        t1c = t1c.tz_localize("UTC")
    else:
        t1c = t1c.tz_convert("UTC")
    mask = (col >= t0c) & (col < t1c) & col.notna()
    return d.loc[mask].copy()


def filter_by_recent_days(df: pd.DataFrame, days: int) -> pd.DataFrame:
    if df.empty or "_time" not in df.columns:
        return df

    d = normalize_time_column(df)
    end = d["_time"].max()
    if pd.isna(end):
        return d

    start = end - pd.Timedelta(days=max(1, int(days)))
    return d[d["_time"] >= start]


def filter_by_recent_hours(df: pd.DataFrame, hours: int) -> pd.DataFrame:
    if df.empty or "_time" not in df.columns:
        return df

    d = normalize_time_column(df)
    end = d["_time"].max()
    if pd.isna(end):
        return d

    start = end - pd.Timedelta(hours=max(1, int(hours)))
    return d[d["_time"] >= start]


def sort_by_time(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty or "_time" not in df.columns:
        return df
    return normalize_time_column(df).sort_values("_time", na_position="last")


def select_columns_for_display(
    df: pd.DataFrame,
    columns: list[str],
    always_include: Optional[list[str]] = None,
) -> pd.DataFrame:
    extra = always_include or ["imei", "_time", "supplier"]
    want: list[str] = []
    for c in extra + list(columns):
        if c in df.columns and c not in want:
            want.append(c)
    if not want:
        return df
    return df[[c for c in want if c in df.columns]]


def prepare_csv_export(
    df_work: pd.DataFrame,
    requested_cols: list[str],
    analysis: Optional[str] = None,
) -> pd.DataFrame:
    base = select_columns_for_display(df_work, requested_cols)
    if base.empty:
        return base

    meas = [c for c in requested_cols if c in base.columns and c not in ("imei", "_time", "supplier")]
    if meas:
        base = base.dropna(how="all", subset=meas)

    out = base.copy()
    mode = (analysis or "").strip().lower()

    if mode == "mileage":
        stats = calculate_mileage(df_work)
        for key, val in stats.items():
            out[key] = val
    elif mode == "soc_drop":
        out["soc_consumed"] = detect_soc_consumption(df_work)

    return out


def detect_soc_drops_rows(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty or "soc" not in df.columns:
        return df.iloc[0:0].copy()

    d = sort_by_time(df.copy())
    d["soc"] = pd.to_numeric(d["soc"], errors="coerce")
    d = d.dropna(subset=["soc"])
    if len(d) < 2:
        return df.iloc[0:0].copy()

    prev = d["soc"].shift(1)
    drops = d[d["soc"] < prev]
    return drops


def build_ai_insights(df: pd.DataFrame) -> list[str]:
    """Lightweight heuristic insights for demo."""
    tips: list[str] = []
    if df.empty:
        return ["No rows in this slice — widen the time window or relax filters."]

    if "soc" in df.columns:
        soc = pd.to_numeric(df["soc"], errors="coerce").dropna()
        if len(soc) > 2:
            c = detect_soc_consumption(df)
            if c > 5:
                tips.append(f"💡 High SOC consumption signal: **{c:.1f}** points lost (positive deltas).")
            if float(soc.min()) < 15:
                tips.append("💡 SOC dipped **below 15%** — check charging / load events.")

    if "odometer" in df.columns:
        m = calculate_mileage(df)
        if m.get("km_run", 0) > 200:
            tips.append(f"💡 Large odometer delta in window: **{m['km_run']} km** (capped in engine at 500).")

    if "speed" in df.columns:
        sp = pd.to_numeric(df["speed"], errors="coerce").dropna()
        if not sp.empty and float(sp.max()) > 120:
            tips.append("💡 **Speed spikes** above 120 detected — validate GPS / sensor noise.")

    if not tips:
        tips.append("💡 Slice looks nominal — export CSV for deeper offline validation.")
    return tips


def business_summary_line(
    *,
    supplier: Optional[str],
    imei: Optional[str],
    win_label: str,
    soc_consumed_pts: Optional[float],
    km_run: float,
) -> str:
    sup = supplier or "all suppliers"
    im = imei or "all IMEIs"
    if soc_consumed_pts is not None:
        soc_txt = f"consumed **{soc_consumed_pts:.1f}** SOC pts"
    else:
        soc_txt = "SOC n/a"
    return f"**{sup}** | IMEI **{im}** → {soc_txt} and ran **{km_run} km** ({win_label})."
