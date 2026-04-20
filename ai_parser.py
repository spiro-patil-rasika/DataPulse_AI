"""
Natural-language → structured telemetry intent (OpenAI + rule fallback).
Supports supplier, associate, arbitrary columns, calendar phrases, hours/days.
"""
from __future__ import annotations

import json
import os
import re
from datetime import date
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv

# Ensure .env is loaded even when this module is imported before app.py (non-Streamlit cwd).
load_dotenv(Path(__file__).resolve().parent / ".env", override=False)

from data_processor import normalize_imei_token
from telemetry_config import PARQUET_DATASET_NAME, parquet_relative_hint

DEFAULT_PARSE: dict[str, Any] = {
    "imei": None,
    "supplier": None,
    "associate": None,
    "columns": [],
    "days": 1,
    "hours": None,
    "date_iso": None,
    "calendar": None,
    "all_columns": False,
    "analysis": None,
}


def _system_prompt_dynamic(available_columns: Optional[list[str]]) -> str:
    base = """You convert telemetry questions into ONE JSON object. No markdown — JSON only.

Schema:
{
  "imei": string or null,
  "supplier": string or null (fleet / dataset folder name, not a measurement column),
  "associate": string or null (battery / associate id if mentioned),
  "columns": string[] (measurement field names, lowercase, no duplicates; use [] if unspecified),
  "days": integer >= 1,
  "hours": null or integer (last N hours; if also date_iso, means last N hours within that calendar day),
  "date_iso": null or "YYYY-MM-DD" for one calendar day (also accept YYYY/MM/DD in output, will normalize),
  "calendar": null or "today" or "yesterday",
  "all_columns": boolean (true for "all parameters", "full data", "everything", "entire row", "show all"),
  "analysis": null or "soc" | "soc_drop" | "mileage"
}

Rules (priority for time window: date_iso > calendar > hours > days):
- Specific date: "for 2026-04-18", "on 2024-01-10", "data for April 18 2026" → date_iso "YYYY-MM-DD"; clear calendar unless also saying today/yesterday.
- "yesterday"/"today" → calendar; not both with a concrete date unless user clearly means two things (prefer explicit date).
- "today last 2 hours" / "yesterday past 5 hours" → set calendar **and** hours (narrow window to end of that calendar slice).
- "last 2 hours", "past 5 hours" → hours=2 etc.; days can stay 1.
- "last 2 days", "past 3 days" → days=2/3; hours null unless user also asks hours.
- Combined: "SOC and speed for IMEI 123 last 2 days" → imei, columns ["soc","speed"], days=2, analysis null unless they ask mileage or drops.
- Flexible IMEI phrasing: "imei 123", "device 123", "for 123 for yesterday", "give data for 123 for last 2 hours", "show data for imei 123 for last 5 hours" → imei "123" (digits after imei/device, or "for <digits>" before time phrase).
- If imei is set and user did not name measurements and did not ask for a specific analysis → all_columns true (full row), not a single default like SOC.
- "all data for 2026-04-18 for supplier demo" → date_iso, supplier "demo", all_columns true or columns [].
- "mileage for yesterday for IMEI 456" → analysis mileage, calendar yesterday, imei, include odometer in columns.
- Synonyms (map to columns, not supplier names): "battery usage"/"charge"/"SOC" → soc; "distance"/"km run"/"odometer"/"mileage" → odometer; "velocity"/"speed data" → speed.
- SOC drops / abnormal drop / consumption pattern → analysis soc_drop.
- If user does not list measurements and does not ask for "all" → columns [] (full row in app).
- Unknown vague query → columns [], analysis null, days=1, all_columns false.
"""
    base += (
        f"\nDataset: hourly Parquet under `{parquet_relative_hint()}`. "
        f"Rows are tagged with supplier **{PARQUET_DATASET_NAME}** (folder name). "
        "Leave supplier null unless the user names a specific supplier to filter by; "
        f"use supplier **{PARQUET_DATASET_NAME}** only when they explicitly mean this fleet.\n"
    )
    if available_columns:
        cols = ", ".join(available_columns[:120])
        base += f"\nKnown measurement column names in current warehouse (subset): {cols}\n"
    return base


def _extract_json_object(text: str) -> Optional[dict[str, Any]]:
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    m = re.search(r"\{[\s\S]*\}", text)
    if m:
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            return None
    return None


def _extract_date_iso_from_text(q: str) -> Optional[str]:
    """Find an explicit YYYY-MM-DD (or YYYY/MM/DD) in the raw user query."""
    if not q or not str(q).strip():
        return None
    m = re.search(r"\b(20\d{2}-\d{1,2}-\d{1,2})\b", q)
    if m:
        return _coerce_date_iso(m.group(1))
    m2 = re.search(r"\b(20\d{2})[/\-.](\d{1,2})[/\-.](\d{1,2})\b", q)
    if m2:
        return _coerce_date_iso(f"{m2.group(1)}-{m2.group(2)}-{m2.group(3)}")
    return None


def _coerce_date_iso(s: Optional[str]) -> Optional[str]:
    """Normalize date strings to YYYY-MM-DD (validated calendar date)."""
    if not s or not str(s).strip():
        return None
    t = str(s).strip()
    m = re.match(r"^(\d{4})[/\-.](\d{1,2})[/\-.](\d{1,2})$", t)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            date(y, mo, d)
        except ValueError:
            return None
        return f"{y:04d}-{mo:02d}-{d:02d}"
    m2 = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", t)
    if m2:
        y, mo, d = int(m2.group(1)), int(m2.group(2)), int(m2.group(3))
        try:
            date(y, mo, d)
        except ValueError:
            return None
        return f"{y:04d}-{mo:02d}-{d:02d}"
    return None


def _normalize_parsed(raw: dict[str, Any]) -> dict[str, Any]:
    out = {**DEFAULT_PARSE, **raw}

    for key in ("imei", "supplier", "associate"):
        v = out.get(key)
        if v is not None:
            out[key] = str(v).strip() or None

    if out.get("imei"):
        tok = normalize_imei_token(out["imei"])
        out["imei"] = tok if tok else None

    cols = out.get("columns")
    if cols is None:
        cols = []
    if isinstance(cols, str):
        cols = [x.strip() for x in cols.replace(";", ",").split(",") if x.strip()]
    if not isinstance(cols, list):
        cols = []
    out["columns"] = [str(c).lower().strip() for c in cols if str(c).strip()]

    try:
        d = int(out.get("days", 1))
        out["days"] = max(1, d)
    except (TypeError, ValueError):
        out["days"] = 1

    h = out.get("hours")
    if h is not None and h != "":
        try:
            out["hours"] = max(1, int(h))
        except (TypeError, ValueError):
            out["hours"] = None
    else:
        out["hours"] = None

    di = out.get("date_iso")
    out["date_iso"] = _coerce_date_iso(str(di).strip() if di else None)

    cal = out.get("calendar")
    if cal is not None:
        cal = str(cal).lower().strip()
        out["calendar"] = cal if cal in ("today", "yesterday") else None
    else:
        out["calendar"] = None

    out["all_columns"] = bool(out.get("all_columns"))

    a_raw = out.get("analysis")
    if a_raw is None or (isinstance(a_raw, str) and a_raw.strip().lower() in ("", "null", "none", "undefined")):
        out["analysis"] = None
    else:
        a = str(a_raw).lower().strip()
        if a in ("soc", "soc_drop", "mileage"):
            out["analysis"] = a
        else:
            out["analysis"] = None

    if out["analysis"] == "mileage":
        cols_m = list(out["columns"] or [])
        if "odometer" not in cols_m:
            cols_m.append("odometer")
        out["columns"] = cols_m
    if out["analysis"] == "soc_drop" and "soc" not in out["columns"]:
        out["columns"] = list(dict.fromkeys(["soc"] + list(out["columns"])))

    # IMEI scoped query with no explicit columns → full row (demo / UX default).
    if (
        out.get("imei")
        and not (out.get("columns") or [])
        and not out.get("all_columns")
        and out.get("analysis") is None
    ):
        out["all_columns"] = True

    return out


def build_intent_summary(parsed: dict[str, Any]) -> str:
    """Short, user-facing line describing what the app will load (hackathon-friendly)."""
    analysis = parsed.get("analysis")
    if parsed.get("all_columns"):
        metric = "all available parameters"
    else:
        cols = [c for c in (parsed.get("columns") or []) if c]
        metric = ", ".join(cols) if cols else "the full telemetry row (all columns)"

    verb = "Fetching"
    if analysis == "mileage":
        verb = "Calculating mileage from"
    elif analysis == "soc_drop":
        verb = "Checking SOC drops in"

    parts: list[str] = [verb, f"**{metric}**"]

    if parsed.get("imei"):
        parts.append(f"for IMEI **{parsed['imei']}**")
    if parsed.get("supplier"):
        parts.append(f"for supplier **{parsed['supplier']}**")
    if parsed.get("associate"):
        parts.append(f"(associate **{parsed['associate']}**)")

    h = parsed.get("hours")
    di = parsed.get("date_iso")
    cal = parsed.get("calendar")
    if h and di:
        parts.append(
            f"on **{di}** for the last **{int(h)}** hour(s) within that calendar day"
        )
    elif h and cal:
        parts.append(f"for **{cal}** (last **{int(h)}** hour(s) in that window)")
    elif h:
        parts.append(f"for the last **{int(h)}** hour(s)")
    elif cal:
        parts.append(f"for **{cal}**")
    elif di:
        parts.append(f"for **{di}**")
    else:
        parts.append(f"for the last **{int(parsed.get('days') or 1)}** day(s)")

    return " ".join(parts) + "."


def fetch_status_plain(parsed: dict[str, Any]) -> str:
    """Spinner / status line: same as intent summary without markdown bold markers."""
    return build_intent_summary(parsed).replace("**", "")


def _extract_imei_flexible(q: str) -> Optional[str]:
    """
    Resolve IMEI / device id from flexible NL (hackathon + short demo ids).
    Order: explicit markers → 'for <id>' before time phrases → long digit runs.
    """
    text = q.strip()
    tl = text.lower()

    explicit = [
        r"\bimei\s*[:\s#-]*(\d+)\b",
        r"\b(?:device|handset)\s*(?:id\s*)?[:\s#-]*(\d+)\b",
    ]
    for pat in explicit:
        m = re.search(pat, tl, re.I)
        if m:
            return m.group(1)

    # "for <id> for yesterday|today|last|past|previous|20xx-..."
    tail = [
        r"\bfor\s+(\d{2,})\s+(?:for\s+)?yesterday\b",
        r"\bfor\s+(\d{2,})\s+(?:for\s+)?today\b",
        r"\bfor\s+(\d{2,})\s+(?:for\s+)?(?:(?:last|past|previous)\s+\d+\s*hours?)\b",
        r"\bfor\s+(\d{2,})\s+(?:for\s+)?(?:(?:last|past|previous)\s+\d+\s*days?)\b",
        r"\bfor\s+(\d{2,})\s+(?:for\s+)?(?:20\d{2}[-/]\d{1,2}[-/]\d{1,2})\b",
    ]
    for pat in tail:
        m = re.search(pat, tl, re.I)
        if m:
            gid = m.group(1)
            if len(gid) == 4 and gid.startswith("20"):
                continue
            return gid

    # "get/show/give ... for <id>" (exclude leading date-like 20xx without imei keyword)
    m = re.search(
        r"\b(?:get|show|give|fetch|pull)\s+(?:me\s+)?(?:all\s+|full\s+|the\s+)?(?:data\s+)?for\s+(\d{2,})\b",
        tl,
        re.I,
    )
    if m:
        gid = m.group(1)
        if not (len(gid) == 4 and gid.startswith("20")):
            return gid

    m = re.search(r"\b(\d{10,})\b", text)
    if m:
        return m.group(1)
    m = re.search(r"\b(\d{6,9})\b", text)
    if m:
        return m.group(1)
    return None


def _match_columns_from_text(text: str, available_columns: Optional[list[str]]) -> list[str]:
    if not available_columns:
        return []
    found: list[str] = []
    for c in available_columns:
        cl = c.lower()
        if cl in ("imei", "_time", "supplier"):
            continue
        if re.search(rf"(?<![a-z0-9_]){re.escape(cl)}(?![a-z0-9_])", text, re.I):
            found.append(cl)
    return list(dict.fromkeys(found))


def _infer_keyword_measurement_columns(text: str) -> list[str]:
    """Map common phrases to canonical measurement names (warehouse column names)."""
    out: list[str] = []
    if (
        "battery usage" in text
        or "state of charge" in text
        or "charge level" in text
        or re.search(r"\bsoc\b", text)
    ):
        out.append("soc")
    if (
        "distance run" in text
        or "km run" in text
        or "km driven" in text
        or "distance travelled" in text
        or re.search(r"\bdistance\b", text)
        or "odometer" in text
        or re.search(r"\bodometer\b", text)
        or re.search(r"\bmileage\b", text)
    ):
        out.append("odometer")
    if "speed data" in text or "velocity" in text or re.search(r"\bspeed\b", text):
        out.append("speed")
    if "voltage" in text:
        out.append("voltage")
    if "current" in text and "associate" not in text:
        out.append("current")
    return list(dict.fromkeys(out))


def _safe_default_intent() -> dict[str, Any]:
    """OpenAI/JSON failure: load last 1 day with every column (demo-safe)."""
    return _normalize_parsed(
        {
            **DEFAULT_PARSE,
            "all_columns": True,
            "days": 1,
            "hours": None,
            "date_iso": None,
            "calendar": None,
            "columns": [],
            "analysis": None,
        }
    )


def _rule_based_parse(q: str, available_columns: Optional[list[str]] = None) -> dict[str, Any]:
    text = q.lower()
    out: dict[str, Any] = {**DEFAULT_PARSE}

    imei_guess = _extract_imei_flexible(q)
    if imei_guess:
        out["imei"] = imei_guess

    m_sup = (
        re.search(r"supplier\s+([a-z0-9_-]+)", text, re.I)
        or re.search(r"for\s+supplier\s+([a-z0-9_-]+)", text, re.I)
        or re.search(r"supplier\s*[:=]\s*([a-z0-9_-]+)", text, re.I)
        or re.search(r"\bfor\s+([a-z0-9_-]+)\s+supplier\b", text, re.I)
    )
    if m_sup:
        out["supplier"] = m_sup.group(1).lower()

    m_assoc = re.search(r"associate\s*[: ]*([a-z0-9_-]+)", text, re.I) or re.search(
        r"battery\s*(?:id|associate)?\s*[: ]*([a-z0-9_-]+)", text, re.I
    )
    if m_assoc:
        out["associate"] = m_assoc.group(1)

    m_date = re.search(r"\b(20\d{2}-\d{1,2}-\d{1,2})\b", q) or re.search(
        r"\b(20\d{2}[/\s]\d{1,2}[/\s]\d{1,2})\b", q
    )
    if m_date:
        raw_d = m_date.group(1).replace(" ", "-").replace("/", "-")
        out["date_iso"] = _coerce_date_iso(raw_d) or raw_d

    m_hours = (
        re.search(r"(?:last|past|previous)\s+(\d+)\s*hours?", text)
        or re.search(r"\bfor\s+(\d+)\s*hours?\b", text)
        or re.search(r"(\d+)\s*hours?\s+of\s+data", text)
        or re.search(r"(?:past|last)\s*(\d+)\s*h\b", text)
    )
    if m_hours:
        out["hours"] = max(1, int(m_hours.group(1)))
        out["days"] = 1
    elif "today" in text or re.search(r"\b1\s*day\b", text) or re.search(r"last\s*1\s*day", text):
        out["days"] = 1
        out["hours"] = None
    else:
        out["hours"] = None
        m_days = re.search(r"last\s*(\d+)\s*days?", text) or re.search(
            r"(?:past|for|previous)\s*(\d+)\s*days?", text
        )
        if m_days:
            out["days"] = max(1, int(m_days.group(1)))

    if "yesterday" in text and not out.get("date_iso"):
        out["calendar"] = "yesterday"
    elif "today" in text and not out.get("date_iso"):
        out["calendar"] = "today"
    elif m_hours and "yesterday" not in text and "today" not in text:
        out["calendar"] = None

    if any(
        k in text
        for k in (
            "all parameters",
            "all columns",
            "all fields",
            "everything",
            "full data",
            "full row",
            "entire row",
            "show all",
            "give me all",
            "complete data",
        )
    ):
        out["all_columns"] = True

    matched = _match_columns_from_text(text, available_columns or [])
    keywords = _infer_keyword_measurement_columns(text)
    if matched:
        out["columns"] = list(dict.fromkeys(matched + keywords))
    elif out["all_columns"] and available_columns:
        out["columns"] = [c.lower() for c in available_columns if c.lower() not in ("imei", "_time", "supplier")]
    else:
        out["columns"] = list(dict.fromkeys(keywords))

    if "drop" in text or "consumption" in text or "consumed" in text:
        out["analysis"] = "soc_drop"
        if "soc" not in out["columns"]:
            out["columns"] = ["soc"] + out["columns"]
    elif re.search(r"\bmileage\b", text) or "km run" in text or "how many km" in text or "km driven" in text:
        out["analysis"] = "mileage"
        if "odometer" not in out["columns"]:
            out["columns"] = list(dict.fromkeys(list(out["columns"]) + ["odometer"]))
    else:
        out["analysis"] = None

    return out


def finalize_parsed_intent(user_query: str, raw: dict[str, Any]) -> dict[str, Any]:
    """Normalize JSON/rule output and recover IMEI from text when the model omitted it."""
    base = _normalize_parsed(raw)
    qlow = user_query.lower()
    # Plain "last N hours" (no explicit today/yesterday / calendar date in text) → anchor on
    # latest data only; drop stray calendar/date_iso from the model.
    if base.get("hours") and re.search(
        r"\b(?:last|past|previous)\s+\d+\s*hours?\b", qlow
    ):
        has_cal_word = bool(re.search(r"\b(today|yesterday)\b", qlow))
        has_explicit_date = bool(re.search(r"\b20\d{2}-\d{1,2}-\d{1,2}\b", user_query))
        if not has_cal_word:
            base = _normalize_parsed({**base, "calendar": None})
        if not has_explicit_date and not has_cal_word:
            base = _normalize_parsed({**base, "date_iso": None})
    # Ground on any explicit calendar date in the user string (models often omit date_iso).
    text_date = _extract_date_iso_from_text(user_query)
    if text_date:
        base = _normalize_parsed({**base, "date_iso": text_date, "calendar": None})
    if base.get("imei"):
        return base
    guess = _extract_imei_flexible(user_query)
    if not guess:
        return base
    return _normalize_parsed({**base, "imei": guess})


def _attach_meta(out: dict[str, Any], *, parser: str) -> dict[str, Any]:
    """Internal fields for UI/logging (stripped before JSON export where needed)."""
    out = dict(out)
    out["_debug_parser"] = parser
    out["_intent_summary"] = build_intent_summary(out)
    return out


def parse_query_openai(
    user_query: str,
    model: Optional[str] = None,
    *,
    use_ai: bool = True,
    available_columns: Optional[list[str]] = None,
) -> dict[str, Any]:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()

    if not use_ai:
        print("[DataPulse] Using rule-based parser (OpenAI disabled in sidebar).", flush=True)
        base = finalize_parsed_intent(user_query, _rule_based_parse(user_query, available_columns))
        return _attach_meta(base, parser="rule")

    if not api_key:
        print("[DataPulse] Using rule-based parser (OPENAI_API_KEY not set).", flush=True)
        base = finalize_parsed_intent(user_query, _rule_based_parse(user_query, available_columns))
        return _attach_meta(base, parser="rule")

    print("[DataPulse] Using OpenAI parser.", flush=True)
    try:
        from openai import OpenAI

        client = OpenAI(api_key=api_key)
        m = model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        sys_prompt = _system_prompt_dynamic(available_columns)
        resp = client.chat.completions.create(
            model=m,
            messages=[
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_query},
            ],
            temperature=0,
        )
        content = (resp.choices[0].message.content or "").strip()
        parsed = _extract_json_object(content)
        if not parsed:
            print("[DataPulse] OpenAI returned no JSON; using safe default (all columns, 1 day).", flush=True)
            base = finalize_parsed_intent(user_query, dict(_safe_default_intent()))
            return _attach_meta(base, parser="openai_empty")

        base = finalize_parsed_intent(user_query, parsed)
        return _attach_meta(base, parser="openai")
    except Exception as e:
        print(f"[DataPulse] OpenAI error ({e!r}); using safe default (all columns, 1 day).", flush=True)
        base = finalize_parsed_intent(user_query, dict(_safe_default_intent()))
        return _attach_meta(base, parser="rule_fallback")
