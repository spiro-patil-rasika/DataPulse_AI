"""
DataPulse AI — Streamlit entry (Electric Intelligence premium UI).
"""
from __future__ import annotations

import html as html_module
import re
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv

import importlib
import ui_components as _ui_mod

importlib.reload(_ui_mod)

from ai_parser import parse_query_openai
from data_loader import (
    DATA_DIR,
    clear_data_cache,
    get_available_columns,
    load_telemetry_for_parsed,
    parquet_file_count,
)
from data_processor import (
    DEMO_ROW_CAP,
    apply_demo_row_cap,
    calculate_mileage,
    clean_telemetry_frame,
    detect_soc_consumption,
    detect_soc_drops_rows,
    ensure_telemetry_identity_columns,
    filter_by_associate,
    filter_by_imei,
    filter_by_supplier,
    filter_by_time_bounds,
    prepare_csv_export,
    prune_columns_for_ui,
    restrict_to_requested_telemetry_columns,
    sort_by_time,
)
from export_outputs import save_run_artifacts
from telemetry_config import parquet_relative_hint
from ui_components import (
    format_assistant_reply,
    inject_premium_css,
    render_brand_sidebar,
    render_chat_history,
    render_hero,
    render_judge_welcome,
    render_results_dashboard,
    render_voice_waveform,
)
from voice_module import continuous_listen_and_transcribe
from voice_tts import speak_safe

_APP_DIR = Path(__file__).resolve().parent
load_dotenv(_APP_DIR / ".env", override=False)


def init_session() -> None:
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "data_revision" not in st.session_state:
        st.session_state.data_revision = 0
    if "last_pkg" not in st.session_state:
        st.session_state.last_pkg = None
    if "schedule_voice" not in st.session_state:
        st.session_state.schedule_voice = False
    if "cancel_voice" not in st.session_state:
        st.session_state.cancel_voice = False
    if "voice_status" not in st.session_state:
        st.session_state.voice_status = "Ready"
    if "pending_chat_prompt" not in st.session_state:
        st.session_state.pending_chat_prompt = None
    if "_voice_submitted_prompt" not in st.session_state:
        st.session_state._voice_submitted_prompt = None
    if "voice_poll_active" not in st.session_state:
        st.session_state.voice_poll_active = False
    if "_query_counter" not in st.session_state:
        st.session_state._query_counter = 0


def _scroll_main_to_bottom() -> None:
    """Scroll main pane to bottom so latest chat / results are visible."""
    components.html(
        """<script>
        const w = window.parent;
        try {
          const doc = w.document;
          const main = doc.querySelector('section.main');
          if (!main) return;
          const y = main.scrollHeight;
          main.scrollTo({ top: y, behavior: 'auto' });
          setTimeout(() => { main.scrollTo({ top: main.scrollHeight, behavior: 'auto' }); }, 150);
        } catch (e) {}
        </script>""",
        height=0,
        width=0,
    )


def _map_voice_error(err: str) -> str:
    low = (err or "").lower()
    if "mic not detected" in low or "pyaudio" in low or "no default input device" in low:
        return "Mic not detected"
    if "could not understand" in low:
        return "Could not understand audio"
    if "microphone error" in low:
        return "Mic not detected"
    if "install speechrecognition" in low:
        return err.strip() if err else "Voice unavailable"
    return (err or "").strip() or "Try again"


def _fmt_query_ts() -> str:
    s = datetime.now().strftime("%I:%M %p")
    if len(s) >= 2 and s[0] == "0" and s[1] != ":":
        return s[1:]
    return s


def merge_optional_imei_query(base_query: str, extra_imei: str) -> str:
    q = (base_query or "").strip()
    ex = (extra_imei or "").strip()
    if not ex or not q:
        return q
    if re.search(rf"\b(?:imei|device)\s*[:\s#-]*{re.escape(ex)}\b", q, re.I):
        return q
    if re.search(rf"(?<![0-9]){re.escape(ex)}(?![0-9])", q) and (
        "imei" in q.lower() or "device" in q.lower()
    ):
        return q
    return f"{q} for IMEI {ex}"


def parse_user_intent(
    query: str,
    *,
    use_ai: bool,
    data_revision: int,
) -> tuple[dict[str, Any], str, str, list[str]]:
    avail = get_available_columns(DATA_DIR, data_revision)
    parsed_in = parse_query_openai(query.strip(), use_ai=use_ai, available_columns=avail)
    intent_summary = str(parsed_in.pop("_intent_summary", "") or "").strip()
    parser_used = str(parsed_in.pop("_debug_parser", "") or "").strip()
    parsed = parsed_in
    return parsed, intent_summary, parser_used, avail


def execute_telemetry_pipeline(
    parsed: dict[str, Any],
    query: str,
    *,
    intent_summary: str,
    parser_used: str,
    data_revision: int,
    avail_columns: list[str],
) -> dict[str, Any]:
    df, load_meta, avail2 = load_telemetry_for_parsed(parsed, data_root=DATA_DIR, revision=data_revision)
    avail = avail2 or avail_columns
    df = ensure_telemetry_identity_columns(df)

    if df.empty:
        err_msg = (
            "No data available for selected date."
            if parsed.get("date_iso")
            else f"No rows in the selected slice. Check Parquet under `{parquet_relative_hint()}`."
        )
        return {
            "error": err_msg,
            "parsed": parsed,
            "user_query": query.strip(),
            "intent_summary": intent_summary,
            "parser_used": parser_used,
        }

    ws = load_meta.get("window_start")
    we = load_meta.get("window_end")
    if ws and we:
        t0 = pd.Timestamp(ws)
        t1 = pd.Timestamp(we)
        df = filter_by_time_bounds(df, t0, t1)

    # Full calendar day only when user asked for a date without "last N hours" on that day.
    date_iso_s = parsed.get("date_iso")
    h_raw = parsed.get("hours")
    try:
        has_hours = h_raw is not None and str(h_raw).strip() != "" and int(h_raw) > 0
    except (TypeError, ValueError):
        has_hours = False
    if date_iso_s and str(date_iso_s).strip() and not has_hours:
        di = str(date_iso_s).strip()
        print("User requested date:", di, flush=True)
        d0 = pd.Timestamp(di).normalize()
        t_day0 = d0.tz_localize("UTC") if d0.tzinfo is None else d0.tz_convert("UTC")
        t_day1 = t_day0 + pd.Timedelta(days=1)
        df = filter_by_time_bounds(df, t_day0, t_day1)
        load_meta["window_start"] = str(d0)
        load_meta["window_end"] = str(d0 + pd.Timedelta(days=1))
        load_meta["time_window_label"] = f"calendar day {di}"
        if not df.empty and "_time" in df.columns:
            ts_col = pd.to_datetime(df["_time"], utc=True, errors="coerce")
            print("Min timestamp:", ts_col.min(), flush=True)
            print("Max timestamp:", ts_col.max(), flush=True)
        if df.empty:
            return {
                "error": "No data available for selected date.",
                "parsed": parsed,
                "user_query": query.strip(),
                "intent_summary": intent_summary,
                "parser_used": parser_used,
            }

    df = filter_by_supplier(df, parsed.get("supplier"))
    df = filter_by_associate(df, parsed.get("associate"))
    df_imei, imei_ok = filter_by_imei(df, parsed.get("imei"))

    if parsed.get("imei") and not imei_ok:
        return {
            "error": (
                f"No data found for IMEI **{parsed['imei']}** in this slice "
                "(check id, time window, or coverage)."
            ),
            "parsed": parsed,
            "user_query": query.strip(),
            "intent_summary": intent_summary,
            "parser_used": parser_used,
        }

    df_work = sort_by_time(df_imei)
    df_work = clean_telemetry_frame(df_work)
    df_work = prune_columns_for_ui(df_work)
    if df_work.empty:
        empty_msg = (
            "No data available for selected date."
            if parsed.get("date_iso")
            else "Empty result after filters."
        )
        return {
            "error": empty_msg,
            "parsed": parsed,
            "user_query": query.strip(),
            "intent_summary": intent_summary,
            "parser_used": parser_used,
        }

    raw_analysis = parsed.get("analysis")
    if raw_analysis is None or (isinstance(raw_analysis, str) and not str(raw_analysis).strip()):
        analysis: str | None = None
    else:
        analysis = str(raw_analysis).strip().lower()
        if analysis not in ("soc", "soc_drop", "mileage"):
            analysis = None

    df_work = restrict_to_requested_telemetry_columns(
        df_work,
        all_columns=bool(parsed.get("all_columns")),
        columns=list(parsed.get("columns") or []),
        analysis=analysis,
    )

    df_work, rows_before_cap = apply_demo_row_cap(df_work, cap=DEMO_ROW_CAP)
    load_meta["rows_before_cap"] = int(rows_before_cap)
    load_meta["demo_row_cap"] = DEMO_ROW_CAP
    load_meta["row_cap_applied"] = rows_before_cap > DEMO_ROW_CAP

    skip = {"imei", "_time", "supplier"}
    if parsed.get("all_columns"):
        display_cols = [c for c in df_work.columns if c.lower() not in skip]
    else:
        want = [c for c in (parsed.get("columns") or []) if c and c in df_work.columns]
        if want:
            display_cols = want
        else:
            display_cols = [c for c in df_work.columns if c not in ("imei", "_time", "supplier")]

    if not display_cols:
        display_cols = [c for c in df_work.columns if c not in ("imei", "_time", "supplier")]

    missing = [c for c in (parsed.get("columns") or []) if c and c not in df_work.columns]

    df_view = clean_telemetry_frame(prepare_csv_export(df_work, display_cols, analysis or ""))
    consumed = detect_soc_consumption(df_work) if analysis == "soc_drop" else None
    drops = detect_soc_drops_rows(df_work) if analysis == "soc_drop" else None
    stats = calculate_mileage(df_work) if analysis == "mileage" else None
    soc_drop_alert = False
    if analysis == "soc_drop":
        soc_drop_alert = (drops is not None and not drops.empty) or (consumed or 0) > 0

    parts = ["telemetry"]
    if parsed.get("imei"):
        parts.append(f"imei{parsed['imei']}")
    if parsed.get("supplier"):
        parts.append(str(parsed["supplier"]))
    if display_cols:
        parts.append("-".join(display_cols[:5]))
    safe_name = "_".join(parts).replace(" ", "") + ".csv"

    load_meta["record_count"] = int(len(df_work))

    return {
        "parsed": parsed,
        "user_query": query.strip(),
        "analysis": analysis,
        "missing": missing,
        "display_cols": display_cols,
        "df_view": df_view,
        "df_work": df_work,
        "consumed": consumed,
        "drops": drops,
        "stats": stats,
        "soc_drop_alert": soc_drop_alert,
        "safe_name": safe_name,
        "warn_imei": parsed.get("imei") is None,
        "load_meta": load_meta,
        "available_columns": avail,
        "intent_summary": intent_summary,
        "parser_used": parser_used,
    }


def run_full_pipeline(
    prompt_merged: str,
    *,
    show_json: bool,
    use_ai: bool,
    rev: int,
    tts_from_voice: bool = False,
) -> None:
    if tts_from_voice:
        speak_safe("Command received. Fetching your data.")

    with st.spinner("🧠 Processing your query..."):
        t_start = time.perf_counter()
        parsed, intent_summary, parser_used, avail = parse_user_intent(
            prompt_merged, use_ai=use_ai, data_revision=rev
        )
        pkg = execute_telemetry_pipeline(
            parsed,
            prompt_merged,
            intent_summary=intent_summary,
            parser_used=parser_used,
            data_revision=rev,
            avail_columns=avail,
        )
    elapsed_ms = int((time.perf_counter() - t_start) * 1000)

    intent = (pkg.get("intent_summary") or "").strip()
    head = f"**{intent}**\n\n" if intent else ""

    if pkg.get("error"):
        if tts_from_voice:
            speak_safe("Sorry — I could not complete that request.")
            st.session_state.voice_status = "Ready"
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": head
                + format_assistant_reply(
                    "Could not complete this run.",
                    pkg["parsed"],
                    show_json=show_json,
                    elapsed_ms=elapsed_ms,
                )
                + f"\n\n{pkg['error']}",
            }
        )
        st.session_state.last_pkg = None
    else:
        n = len(pkg["df_view"])
        files_n = int(pkg["load_meta"].get("files_loaded") or 0)
        out_dir = save_run_artifacts(pkg)
        summary_body = (
            f"Loaded **{n:,}** rows from **{files_n}** file(s). "
            f"Export: `{out_dir.name}/result.csv`"
        )
        if tts_from_voice:
            speak_safe("Your data is ready. Displaying results.")
            st.session_state.voice_status = "✅ Command received"
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": head
                + format_assistant_reply(
                    summary_body,
                    pkg["parsed"],
                    show_json=show_json,
                    elapsed_ms=elapsed_ms,
                ),
                "pkg": pkg,
            }
        )
        st.session_state.last_pkg = pkg


def _voice_poll_cleanup() -> None:
    for k in ("voice_poll_active", "_voice_bg_thread", "_voice_holder", "_voice_stop_ev"):
        st.session_state.pop(k, None)


def _voice_worker_body(holder: dict[str, Any], stop_ev: threading.Event) -> None:
    try:
        txt, err = continuous_listen_and_transcribe(stop_ev)
        holder["txt"] = txt
        holder["err"] = err
    except Exception as e:  # noqa: BLE001 — surface mic/thread errors in UI
        holder["txt"] = None
        holder["err"] = str(e)


def maybe_finalize_voice_poll() -> None:
    """Poll background mic thread; may call st.rerun()."""
    if not st.session_state.get("voice_poll_active"):
        return

    th = st.session_state.get("_voice_bg_thread")
    holder = st.session_state.get("_voice_holder")
    stop_ev = st.session_state.get("_voice_stop_ev")
    if th is None or holder is None or stop_ev is None:
        _voice_poll_cleanup()
        return

    if st.session_state.get("cancel_voice"):
        stop_ev.set()
        th.join(timeout=45.0)
        _voice_poll_cleanup()
        st.session_state.cancel_voice = False
        st.session_state.voice_status = "Ready"
        st.rerun()

    if th.is_alive():
        st.session_state.voice_status = "🎤 Listening..."
        time.sleep(0.38)
        st.rerun()

    txt = holder.get("txt")
    err = holder.get("err")
    _voice_poll_cleanup()

    if err:
        st.session_state.voice_status = "Ready"
        st.error(f"{_map_voice_error(err)} — Try again.")
        st.rerun()

    if not txt:
        st.session_state.voice_status = "Ready"
        st.warning("Could not understand audio — Try again.")
        st.rerun()

    st.session_state.voice_status = "🧠 Processing..."
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": (
                f'<div class="dp-you-said">🎤 <strong>You said:</strong> '
                f"{html_module.escape(txt)}</div>"
            ),
        }
    )
    imei_extra = str(st.session_state.get("dp_filter_imei", "") or "").strip()
    merged = merge_optional_imei_query(txt, imei_extra)
    st.session_state._from_voice_query = True
    st.session_state.pending_chat_prompt = merged
    st.rerun()


def start_voice_background_if_scheduled() -> None:
    if st.session_state.get("voice_poll_active"):
        return
    if not st.session_state.get("schedule_voice"):
        return

    st.session_state.schedule_voice = False
    holder: dict[str, Any] = {"txt": None, "err": None}
    stop_ev = threading.Event()

    th = threading.Thread(
        target=_voice_worker_body,
        args=(holder, stop_ev),
        daemon=True,
    )
    st.session_state._voice_holder = holder
    st.session_state._voice_stop_ev = stop_ev
    st.session_state._voice_bg_thread = th
    st.session_state.voice_poll_active = True
    st.session_state.voice_status = "🎤 Listening..."
    th.start()
    st.rerun()


def render_sidebar() -> None:
    render_brand_sidebar(
        parquet_relative_hint,
        parquet_file_count,
        DATA_DIR,
        clear_data_cache,
    )


def render_demo_query_strip() -> None:
    st.markdown('<div class="dp-section-h">Quick demo</div>', unsafe_allow_html=True)
    with st.container():
        st.markdown('<div class="dp-demo-card">', unsafe_allow_html=True)
        c_imei, c_b1, c_b2, c_b3, c_b4 = st.columns([2.3, 1, 1, 1, 1])
        with c_imei:
            st.text_input(
                "Enter IMEI (optional)",
                placeholder="e.g. 123456789012345",
                key="dp_filter_imei",
                help="Appended to quick actions & examples when not already in the text.",
                label_visibility="collapsed",
            )
        extra = str(st.session_state.get("dp_filter_imei") or "").strip()

        def _queue(q: str) -> None:
            st.session_state.pending_chat_prompt = merge_optional_imei_query(q, extra)

        with c_b1:
            if st.button("⏱ 1 Hour", use_container_width=True, key="dp_qa_1h"):
                _queue("get all data for last 1 hour")
        with c_b2:
            if st.button("⏱ 2 Hours", use_container_width=True, key="dp_qa_2h"):
                _queue("get all data for last 2 hours")
        with c_b3:
            if st.button("📅 Yesterday", use_container_width=True, key="dp_qa_y"):
                _queue("get all data for yesterday")
        with c_b4:
            if st.button("📅 2 Days", use_container_width=True, key="dp_qa_2d"):
                _queue("get all data for last 2 days")
        st.markdown("</div>", unsafe_allow_html=True)

    examples: list[tuple[str, str]] = [
        ("🔋 SOC for last 2 days", "Get SOC data for last 2 days"),
        ("📊 All data for 2026-04-18", "Show data for 2026-04-18"),
        ("🚗 Speed + SOC, last 3 hours", "Get speed and SOC for last 3 hours"),
        ("🔎 IMEI 123, yesterday", "Give all data for IMEI 123 for yesterday"),
        ("📈 Full data, last 5 hours", "Get full data for last 5 hours"),
        ("📋 All parameters, yesterday", "Show all parameters for yesterday"),
        ("🆔 IMEI 123, last 2 hours", "Get imei 123 data for last 2 hours"),
        ("📅 IMEI 123 on 2026-04-18", "Get all data for imei 123 for 2026-04-18"),
    ]
    with st.expander("💡 Try one of these queries — click to run instantly", expanded=False):
        st.caption("Optional IMEI field (above) is appended when set.")
        ex_cols = st.columns(2)
        for i, (label, query_text) in enumerate(examples):
            with ex_cols[i % 2]:
                if st.button(label, key=f"dp_ex_{i}", use_container_width=True):
                    st.session_state.pending_chat_prompt = merge_optional_imei_query(
                        query_text,
                        str(st.session_state.get("dp_filter_imei") or "").strip(),
                    )


def handle_voice_bar() -> None:
    c1, c2, c3 = st.columns([1, 1, 5])
    with c1:
        if st.button("🎤 Start", use_container_width=True, key="vstart"):
            st.session_state.schedule_voice = True
            st.rerun()
    with c2:
        if st.button("⏹ Stop", use_container_width=True, key="vstop"):
            st.session_state.cancel_voice = True
            st.rerun()

    status = str(st.session_state.get("voice_status", "") or "")
    busy_listen = status.startswith(("🔴", "🎤", "⏳"))
    display = html_module.escape(status) if status else "Voice input idle"
    with c3:
        cls = "dp-voice-status listening" if busy_listen else "dp-voice-status"
        st.markdown(
            f'<div class="dp-voice-wrap"><div class="{cls}">{display}</div></div>',
            unsafe_allow_html=True,
        )

    render_voice_waveform(active=bool(st.session_state.get("voice_poll_active")))

    if st.session_state.get("cancel_voice") and not st.session_state.get("voice_poll_active"):
        st.session_state.schedule_voice = False
        st.session_state.cancel_voice = False
        st.session_state.voice_status = "Ready"
        st.rerun()


def main() -> None:
    st.set_page_config(
        page_title="DataPulse AI · Telemetry Copilot",
        page_icon="⚡",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    init_session()
    inject_premium_css()
    render_sidebar()
    render_hero()
    render_judge_welcome()
    render_demo_query_strip()
    handle_voice_bar()
    maybe_finalize_voice_poll()
    start_voice_background_if_scheduled()
    render_chat_history(st.session_state.messages)

    prompt = st.chat_input(
        "Ask anything about your telemetry — e.g. 'SOC for IMEI 123 last 2 days'"
    )
    if st.session_state.get("pending_chat_prompt"):
        prompt = st.session_state.pop("pending_chat_prompt")

    if prompt:
        imei_extra = str(st.session_state.get("dp_filter_imei", "") or "").strip()
        prompt_merged = merge_optional_imei_query(prompt, imei_extra)
        voice_dup = st.session_state.pop("_voice_submitted_prompt", None)
        tts_from_voice = bool(st.session_state.pop("_from_voice_query", False))
        if tts_from_voice:
            st.session_state.voice_status = "🧠 Processing..."
        else:
            st.session_state.voice_status = "Ready"
        if voice_dup != prompt:
            st.session_state._query_counter = int(st.session_state.get("_query_counter", 0)) + 1
            qi = int(st.session_state._query_counter)
            ts_part = html_module.escape(_fmt_query_ts())
            user_html = (
                f'<div class="dp-query-ts">Query {qi} — {ts_part}</div>'
                f'<div class="dp-user-qtext">{html_module.escape(prompt_merged)}</div>'
            )
            st.session_state.messages.append({"role": "user", "content": user_html})

        use_ai = not bool(st.session_state.get("force_rule_parser_toggle", False))
        rev = int(st.session_state.data_revision)
        show_json = bool(st.session_state.get("show_parse_json", False))

        run_full_pipeline(
            prompt_merged,
            show_json=show_json,
            use_ai=use_ai,
            rev=rev,
            tts_from_voice=tts_from_voice,
        )
        st.session_state._dp_scroll_pending = True
        if not tts_from_voice:
            st.session_state.voice_status = "Ready"
        st.rerun()

    if st.session_state.pop("_dp_scroll_pending", None):
        _scroll_main_to_bottom()


if __name__ == "__main__":
    main()
