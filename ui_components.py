"""
Premium Electric Intelligence UI for DataPulse AI (Streamlit).
"""
from __future__ import annotations

import html as html_module
import json
import os
from pathlib import Path
from typing import Any, List, Optional

import pandas as pd
import streamlit as st

from data_processor import (
    DEMO_FULL_PREVIEW_ROWS,
    DEMO_PREVIEW_ROWS,
    build_ai_insights,
    business_summary_line,
    calculate_mileage,
    detect_soc_consumption,
    prepare_csv_export,
)


def inject_premium_css() -> None:
    st.markdown(
        r"""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');

  :root {
    --bg-0: #0B0F2A;
    --bg-1: #121735;
    --card: #1A1F3D;
    --accent: #3B82F6;
    --accent-glow: #22D3EE;
    --text: #FFFFFF;
    --text-2: #C7D2FE;
    --text-3: #94A3B8;
    --border: rgba(255, 255, 255, 0.08);
    --border-input: rgba(255, 255, 255, 0.1);
    --border-2: rgba(255, 255, 255, 0.14);
    --ink: #FFFFFF;
    --muted: #C7D2FE;
    --muted-2: #94A3B8;
    --paper: #1A1F3D;
    --violet: #3B82F6;
    --violet-2: #22D3EE;
    --cyan: #22D3EE;
    --cyan-2: #67E8F9;
    --amber: #F59E0B;
    --green: #34D399;
    --danger: #F87171;
  }

  html, body, [class*="css"] {
    font-family: 'Plus Jakarta Sans', system-ui, sans-serif !important;
    color: var(--text) !important;
  }

  .stApp {
    background: linear-gradient(180deg, #0B0F2A 0%, #121735 100%) !important;
  }

  section.main > div { max-width: 1200px; padding-bottom: 5rem; }

  [data-testid="stSidebar"] {
    background: #0B0F2A !important;
    border-right: 1px solid var(--border) !important;
  }
  [data-testid="stSidebar"] .block-container { padding-top: 1.25rem; }
  [data-testid="stSidebar"] p, [data-testid="stSidebar"] span, [data-testid="stSidebar"] label {
    color: var(--text) !important;
  }
  [data-testid="stSidebar"] .stMarkdown { color: var(--text-2) !important; }

  .dp-brand {
    display: flex; align-items: center; gap: 0.7rem;
    padding: 0.3rem 0 1rem;
    border-bottom: 1px solid var(--border);
    margin-bottom: 1rem;
  }
  .dp-brand-mark {
    width: 42px; height: 42px; border-radius: 12px;
    background: linear-gradient(135deg, var(--accent) 0%, var(--accent-glow) 100%);
    display: grid; place-items: center;
    font-size: 22px;
    box-shadow: 0 0 28px rgba(59, 130, 246, 0.55);
  }
  .dp-brand-text .bt1 {
    font-weight: 800; font-size: 1.08rem; color: var(--text);
    letter-spacing: -0.01em; line-height: 1.1;
  }
  .dp-brand-text .bt2 {
    font-size: 0.75rem; color: var(--text-2);
    letter-spacing: 0.12em; text-transform: uppercase; font-weight: 700;
  }

  .dp-pill {
    display: inline-flex; align-items: center; gap: 0.4rem;
    padding: 0.3rem 0.65rem; border-radius: 999px;
    font-size: 0.82rem; font-weight: 600;
    background: var(--card);
    border: 1px solid var(--border);
    color: var(--text-2);
  }
  .dp-pill.ok    { color: #6EE7B7; border-color: rgba(52, 211, 153, 0.45); background: rgba(6, 95, 70, 0.35); }
  .dp-pill.warn  { color: #FCD34D; border-color: rgba(251, 191, 36, 0.45); background: rgba(120, 53, 15, 0.4); }
  .dp-pill.live  { color: var(--accent-glow); border-color: rgba(34, 211, 238, 0.45); background: rgba(34, 211, 238, 0.12); }
  .dp-pill .dot {
    width: 7px; height: 7px; border-radius: 50%;
    background: currentColor;
    box-shadow: 0 0 10px currentColor;
    animation: dp-pulse 1.8s ease-in-out infinite;
  }
  @keyframes dp-pulse { 0%,100%{opacity:1} 50%{opacity:0.35} }

  .dp-hero {
    position: relative;
    padding: 2.2rem 2rem 1.8rem;
    margin: 0.3rem 0 1.4rem;
    border-radius: 16px;
    border: 1px solid var(--border);
    background: #1A1F3D;
    box-shadow: 0 8px 40px rgba(0, 0, 0, 0.35), 0 0 60px rgba(59, 130, 246, 0.12);
    overflow: hidden;
  }
  .dp-hero-top {
    display: flex; align-items: center; gap: 0.7rem;
    margin-bottom: 1rem;
  }
  .dp-hero-logo {
    width: 46px; height: 46px; border-radius: 13px;
    background: linear-gradient(135deg, var(--accent) 0%, var(--accent-glow) 100%);
    display: grid; place-items: center;
    font-size: 24px;
    box-shadow: 0 0 32px rgba(59, 130, 246, 0.55);
  }
  .dp-hero-title {
    font-weight: 800; font-size: 1.45rem;
    letter-spacing: -0.02em;
    background: linear-gradient(90deg, #3B82F6, #22D3EE);
    -webkit-background-clip: text;
    background-clip: text;
    -webkit-text-fill-color: transparent;
    color: transparent;
    filter: drop-shadow(0 0 18px rgba(59, 130, 246, 0.55)) drop-shadow(0 0 28px rgba(34, 211, 238, 0.25));
  }
  .dp-hero-title span {
    background: linear-gradient(90deg, #3B82F6, #22D3EE);
    -webkit-background-clip: text;
    background-clip: text;
    -webkit-text-fill-color: transparent;
    color: transparent;
  }
  .dp-hero-headline {
    font-size: clamp(1.95rem, 4.2vw, 2.85rem);
    font-weight: 800;
    letter-spacing: -0.035em;
    line-height: 1.08;
    margin: 0.2rem 0 0.55rem;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
  }
  .dp-hero-sub {
    font-size: 1.05rem;
    color: var(--text-2);
    max-width: 780px;
    margin: 0 0 1.1rem;
    line-height: 1.6;
    font-weight: 500;
  }
  .dp-chip-row { display: flex; flex-wrap: wrap; gap: 0.5rem; margin-bottom: 0.35rem; }
  .dp-chip {
    display: inline-flex; align-items: center; gap: 0.45rem;
    padding: 0.45rem 0.85rem; border-radius: 999px;
    font-size: 0.82rem; font-weight: 600;
    background: var(--card);
    border: 1px solid var(--border);
    color: var(--text-2);
    transition: transform 0.18s ease, border-color 0.18s ease;
  }
  .dp-chip:hover { transform: translateY(-1px); border-color: rgba(59, 130, 246, 0.55); color: #FFFFFF; }
  .dp-chip .em { color: var(--accent-glow); font-weight: 700; }

  .dp-judge-wrap {
    display: grid; grid-template-columns: repeat(4, 1fr); gap: 0.75rem;
    margin: 0.4rem 0 1.6rem;
  }
  .dp-step {
    padding: 1rem 1rem;
    border-radius: 16px;
    background: #1A1F3D;
    border: 1px solid var(--border);
    position: relative;
    box-shadow: 0 4px 24px rgba(0, 0, 0, 0.25);
  }
  .dp-step .n {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.75rem;
    color: var(--accent-glow);
    letter-spacing: 0.1em;
    font-weight: 700;
    margin-bottom: 0.25rem;
  }
  .dp-step .t {
    font-weight: 800; color: #FFFFFF; font-size: 1rem;
    margin-bottom: 0.25rem;
  }
  .dp-step .d { font-size: 0.88rem; color: var(--text-2); line-height: 1.5; }
  .dp-step::after {
    content: "→";
    position: absolute;
    right: -14px; top: 50%; transform: translateY(-50%);
    color: var(--accent);
    font-weight: 800;
    text-shadow: 0 0 12px rgba(59, 130, 246, 0.7);
  }
  .dp-step:last-child::after { display: none; }
  @media (max-width: 900px) {
    .dp-judge-wrap { grid-template-columns: repeat(2, 1fr); }
    .dp-step:nth-child(2)::after { display: none; }
  }

  .dp-section-h {
    display: flex; align-items: center; gap: 0.6rem;
    font-size: 0.82rem; letter-spacing: 0.15em; text-transform: uppercase;
    color: var(--text-2); font-weight: 800;
    margin: 1.2rem 0 0.55rem;
  }
  .dp-section-h::before {
    content: ""; width: 18px; height: 2px;
    background: linear-gradient(90deg, #3B82F6, #22D3EE);
    border-radius: 2px;
  }

  .dp-demo-card {
    padding: 1rem 1.1rem;
    border-radius: 16px;
    background: #1A1F3D;
    border: 1px solid var(--border);
    margin-bottom: 1rem;
    box-shadow: 0 4px 24px rgba(0, 0, 0, 0.28);
  }

  .stButton > button {
    background: #1A1F3D !important;
    color: #FFFFFF !important;
    border: 1px solid var(--border) !important;
    border-radius: 12px !important;
    font-weight: 600 !important;
    transition: all 0.18s ease !important;
  }
  .stButton > button:hover {
    background: #252a4d !important;
    border-color: rgba(59, 130, 246, 0.45) !important;
    color: #FFFFFF !important;
    transform: translateY(-1px);
  }
  .stButton > button[kind="primary"] {
    background: linear-gradient(90deg, #3B82F6, #22D3EE) !important;
    border: none !important;
    color: #FFFFFF !important;
    box-shadow: 0 6px 28px rgba(59, 130, 246, 0.45), 0 0 24px rgba(34, 211, 238, 0.2) !important;
  }
  .stButton > button[kind="primary"]:hover { filter: brightness(1.12); }

  .stTextInput > div > div > input,
  .stNumberInput input {
    background: #0B0F2A !important;
    border: 1px solid var(--border-input) !important;
    border-radius: 12px !important;
    color: #FFFFFF !important;
    font-size: 0.95rem !important;
  }
  .stTextInput input::placeholder,
  textarea::placeholder {
    color: #94A3B8 !important;
    opacity: 1 !important;
  }
  .stTextInput > div > div > input:focus { border-color: rgba(59, 130, 246, 0.65) !important; }

  .dp-voice-wrap {
    display: flex; align-items: center; gap: 0.75rem;
    padding: 0.75rem 1rem;
    border-radius: 16px;
    background: #1A1F3D;
    border: 1px solid var(--border);
    margin-bottom: 0.6rem;
    box-shadow: 0 4px 24px rgba(0, 0, 0, 0.28);
  }
  .dp-voice-status {
    flex: 1;
    font-size: 0.95rem;
    color: #FFFFFF;
    font-weight: 600;
  }
  .dp-voice-status.listening {
    color: #FCA5A5;
    display: inline-flex; align-items: center; gap: 0.5rem;
  }
  .dp-voice-status.listening::before {
    content: ""; width: 10px; height: 10px; border-radius: 50%;
    background: #ef4444;
    box-shadow: 0 0 0 0 rgba(239,68,68,0.7);
    animation: dp-ring 1.2s cubic-bezier(0.4,0,0.6,1) infinite;
  }
  @keyframes dp-ring {
    0%   { box-shadow: 0 0 0 0   rgba(239,68,68,0.7); }
    70%  { box-shadow: 0 0 0 14px rgba(239,68,68,0); }
    100% { box-shadow: 0 0 0 0   rgba(239,68,68,0); }
  }

  .dp-meta {
    display: flex; flex-wrap: wrap; gap: 0.4rem 0.8rem;
    padding: 0.75rem 1rem;
    border-radius: 16px;
    background: #1A1F3D;
    border: 1px solid var(--border);
    margin: 0.4rem 0 1rem;
    font-size: 0.9rem;
    color: var(--text-2);
  }
  .dp-meta strong { color: #FFFFFF; }
  .dp-meta .sep  { color: var(--text-3); }
  .dp-meta .tag  {
    color: var(--accent-glow);
    background: rgba(34, 211, 238, 0.12);
    border: 1px solid rgba(34, 211, 238, 0.35);
    padding: 0.05rem 0.45rem; border-radius: 6px; font-weight: 700;
  }

  .dp-bizline {
    font-size: 1.08rem;
    font-weight: 600;
    color: #FFFFFF;
    padding: 1.1rem 1.25rem;
    border-radius: 16px;
    background: linear-gradient(135deg, rgba(59, 130, 246, 0.18), rgba(34, 211, 238, 0.1));
    border: 1px solid var(--border);
    margin: 0.4rem 0 1.1rem;
    line-height: 1.55;
  }

  .dp-kpi-wrap {
    display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.75rem;
    margin: 0.2rem 0 1rem;
  }
  @media (max-width: 720px) { .dp-kpi-wrap { grid-template-columns: 1fr; } }
  .dp-kpi {
    padding: 1.2rem 1.1rem;
    border-radius: 16px;
    background: #1A1F3D;
    border: 1px solid var(--border);
    position: relative;
    overflow: hidden;
    transition: transform 0.2s ease, border-color 0.2s ease;
  }
  .dp-kpi:hover { transform: translateY(-2px); border-color: rgba(59, 130, 246, 0.45); }
  .dp-kpi::after {
    content: "";
    position: absolute; top: 0; left: 0; right: 0; height: 3px;
    background: linear-gradient(90deg, #3B82F6, #22D3EE);
  }
  .dp-kpi .lbl {
    font-size: 0.78rem;
    color: var(--text-2);
    letter-spacing: 0.12em;
    text-transform: uppercase;
    font-weight: 600;
    margin-bottom: 0.35rem;
  }
  .dp-kpi .val {
    font-size: 2.1rem; font-weight: 800;
    color: #FFFFFF; letter-spacing: -0.02em; line-height: 1;
  }
  .dp-kpi .unit {
    font-size: 0.9rem; color: var(--text-2); font-weight: 600;
    margin-left: 0.25rem;
  }
  .dp-kpi .sub {
    margin-top: 0.4rem;
    font-size: 0.85rem; color: var(--text-3);
  }

  .dp-time-badge {
    display: inline-flex; align-items: center; gap: 0.45rem;
    padding: 0.3rem 0.7rem; border-radius: 999px;
    background: rgba(34, 211, 238, 0.12);
    border: 1px solid rgba(34, 211, 238, 0.4);
    color: var(--accent-glow);
    font-size: 0.8rem; font-weight: 700;
    font-family: 'JetBrains Mono', monospace;
    margin-top: 0.4rem;
  }

  .dp-you-said {
    background: rgba(26, 31, 61, 0.95);
    border: 1px solid rgba(59, 130, 246, 0.35);
    border-radius: 16px;
    padding: 0.85rem 1rem;
    color: #FFFFFF;
    font-size: 1rem;
    line-height: 1.45;
    margin-bottom: 0.35rem;
    box-shadow: 0 0 20px rgba(59, 130, 246, 0.15);
  }

  .dp-voice-wave {
    display: flex;
    align-items: flex-end;
    justify-content: center;
    gap: 4px;
    height: 36px;
    margin: 0.35rem 0 0.75rem;
  }
  .dp-voice-wave span {
    display: block;
    width: 5px;
    height: 10px;
    background: linear-gradient(180deg, #3B82F6, #22D3EE);
    border-radius: 3px;
    animation: dp-wave 0.9s ease-in-out infinite;
  }
  .dp-voice-wave span:nth-child(1) { animation-delay: 0s; }
  .dp-voice-wave span:nth-child(2) { animation-delay: 0.1s; }
  .dp-voice-wave span:nth-child(3) { animation-delay: 0.2s; }
  .dp-voice-wave span:nth-child(4) { animation-delay: 0.3s; }
  .dp-voice-wave span:nth-child(5) { animation-delay: 0.4s; }
  @keyframes dp-wave {
    0%, 100% { height: 8px; opacity: 0.85; }
    50% { height: 28px; opacity: 1; }
  }

  .dp-mic-pulse button {
    animation: dp-mic-glow 1.2s ease-in-out infinite !important;
    box-shadow: 0 0 0 0 rgba(59, 130, 246, 0.45) !important;
  }
  @keyframes dp-mic-glow {
    0%, 100% { box-shadow: 0 0 0 0 rgba(59, 130, 246, 0.4); }
    50% { box-shadow: 0 0 0 10px rgba(34, 211, 238, 0); }
  }

  [data-testid="stChatMessage"] {
    border-radius: 16px !important;
    border: 1px solid var(--border) !important;
    background: #111827 !important;
    color: #E2E8F0 !important;
  }
  /* Do not force white on every span — breaks syntax-highlighted JSON/code (white on white). */
  [data-testid="stChatMessage"] p,
  [data-testid="stChatMessage"] li,
  [data-testid="stChatMessage"] .stMarkdown > p {
    color: #FFFFFF !important;
  }
  [data-testid="stChatMessage"] .stMarkdown {
    color: #E2E8F0 !important;
  }

  /* Code / JSON: always dark surface + readable text (chat + main) */
  pre, code {
    background: #0B0F2A !important;
    color: #E2E8F0 !important;
    font-size: 14px !important;
    border-radius: 12px !important;
  }
  pre {
    padding: 12px !important;
    border: 1px solid rgba(255, 255, 255, 0.1) !important;
    overflow-x: auto !important;
  }
  code {
    padding: 0.15em 0.4em !important;
  }

  [data-testid="stCodeBlock"],
  [data-testid="stCodeBlock"] > div,
  [data-testid="stCodeBlock"] pre {
    background: #0B0F2A !important;
    color: #E2E8F0 !important;
    border-radius: 12px !important;
  }
  [data-testid="stCodeBlock"] pre code,
  [data-testid="stCodeBlock"] code {
    background: transparent !important;
    color: #E2E8F0 !important;
  }

  [data-testid="stJson"],
  [data-testid="stJson"] > div,
  [data-testid="stJson"] pre {
    background: #0B0F2A !important;
    color: #E2E8F0 !important;
    border-radius: 12px !important;
  }
  [data-testid="stJson"] span,
  [data-testid="stJson"] code {
    color: #E2E8F0 !important;
    background: transparent !important;
  }

  /* Prism / highlight.js tokens inside chat code */
  [data-testid="stChatMessage"] .hljs-keyword,
  [data-testid="stChatMessage"] .hljs-attr,
  [data-testid="stChatMessage"] .hljs-attribute,
  section.main .hljs-keyword,
  section.main .hljs-attr,
  section.main .hljs-attribute {
    color: #38BDF8 !important;
  }
  [data-testid="stChatMessage"] .hljs-string,
  [data-testid="stChatMessage"] .hljs-number,
  [data-testid="stChatMessage"] .hljs-literal,
  section.main .hljs-string,
  section.main .hljs-number,
  section.main .hljs-literal {
    color: #E2E8F0 !important;
  }
  [data-testid="stChatMessage"] pre .hljs,
  section.main pre .hljs {
    background: #0B0F2A !important;
    color: #E2E8F0 !important;
  }
  div[data-testid="stChatInput"] textarea {
    border-radius: 16px !important;
    background: #0B0F2A !important;
    color: #FFFFFF !important;
    border: 1px solid rgba(255, 255, 255, 0.1) !important;
    font-size: 1rem !important;
  }
  div[data-testid="stChatInput"] textarea::placeholder {
    color: #94A3B8 !important;
    opacity: 1 !important;
  }
  div[data-testid="stChatInput"] textarea:focus {
    border: 1px solid #3B82F6 !important;
    box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.2) !important;
    outline: none !important;
  }
  /* Chat send: match dark theme (no white chip) */
  div[data-testid="stChatInput"] button,
  div[data-testid="stChatInput"] [data-testid="stChatInputSubmitButton"] {
    background: #0B0F2A !important;
    color: #FFFFFF !important;
    border: 1px solid rgba(255, 255, 255, 0.1) !important;
    border-radius: 12px !important;
  }
  div[data-testid="stChatInput"] button:hover,
  div[data-testid="stChatInput"] [data-testid="stChatInputSubmitButton"]:hover {
    border-color: rgba(59, 130, 246, 0.55) !important;
    background: #121735 !important;
  }

  .dp-query-ts {
    font-size: 0.78rem;
    font-weight: 700;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--text-3);
    margin-bottom: 0.45rem;
  }
  .dp-user-qtext {
    font-size: 1rem;
    font-weight: 600;
    color: #FFFFFF;
    line-height: 1.45;
  }

  [data-testid="stCaption"], .stCaption, [data-testid="stCaption"] p {
    color: var(--text-2) !important;
    font-size: 0.9rem !important;
    opacity: 1 !important;
  }

  [data-testid="stDataFrame"] {
    border-radius: 16px !important;
    border: 1px solid var(--border) !important;
    overflow: hidden;
  }

  [data-testid="stExpander"] {
    border-radius: 16px !important;
    border: 1px solid var(--border) !important;
    background: #1A1F3D !important;
  }
  [data-testid="stExpander"] p, [data-testid="stExpander"] summary, [data-testid="stExpander"] span {
    color: var(--text-2) !important;
  }

  section.main .stMarkdown, section.main .stMarkdown p {
    color: #FFFFFF !important;
  }
  section.main .stMarkdown strong {
    color: #FFFFFF !important;
  }

  [data-testid="stMetricLabel"] { color: var(--text-2) !important; }
  [data-testid="stMetricValue"] { color: #FFFFFF !important; }

  label[data-testid="stWidgetLabel"] p, label[data-testid="stWidgetLabel"] {
    color: var(--text-2) !important;
  }

  section.main .stMarkdown code,
  section.main .stMarkdown pre {
    background: #0B0F2A !important;
    color: #E2E8F0 !important;
    border: 1px solid rgba(255, 255, 255, 0.1) !important;
    border-radius: 12px !important;
    font-size: 14px !important;
  }
  section.main .stMarkdown pre {
    padding: 12px !important;
  }

  footer, #MainMenu, [data-testid="stToolbar"] { visibility: hidden; height: 0; }
  header[data-testid="stHeader"] { background: transparent; }

  .dp-mono-hint {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.82rem;
    color: var(--text-2);
  }
</style>
        """,
        unsafe_allow_html=True,
    )


def render_voice_waveform(*, active: bool) -> None:
    if not active:
        return
    st.markdown(
        """
<div class="dp-voice-wave" aria-hidden="true">
  <span></span><span></span><span></span><span></span><span></span>
</div>
        """,
        unsafe_allow_html=True,
    )


def render_hero() -> None:
    ai_on = bool(os.getenv("OPENAI_API_KEY", "").strip())
    if ai_on:
        chip0 = '<span class="dp-chip">🧠 <span class="em">OpenAI</span>&nbsp;active</span>'
    else:
        chip0 = '<span class="dp-chip">🧠 Rule-based parser</span>'
    st.markdown(
        f"""
<div class="dp-hero">
  <div class="dp-hero-top">
    <div class="dp-hero-logo">⚡</div>
    <div class="dp-hero-title">DataPulse <span>AI</span></div>
  </div>
  <h1 class="dp-hero-headline">Ask your telemetry anything.<br/>Get answers in seconds.</h1>
  <p class="dp-hero-sub">
    Plain-language queries over hourly parquet telemetry — your question sets the
    time range, filters, and columns. No SQL. No code. No waiting on a developer.
  </p>
  <div class="dp-chip-row">
    {chip0}
    <span class="dp-chip">💬 Natural language</span>
    <span class="dp-chip">🎤 Voice enabled</span>
    <span class="dp-chip">📦 Parquet engine</span>
    <span class="dp-chip">📥 One-click CSV</span>
  </div>
</div>
        """,
        unsafe_allow_html=True,
    )


def render_judge_welcome() -> None:
    if st.session_state.get("messages"):
        return
    st.markdown(
        """
<div class="dp-judge-wrap">
  <div class="dp-step">
    <div class="n">STEP 01</div>
    <div class="t">You ask</div>
    <div class="d">Type or speak a question in plain English — no syntax to learn.</div>
  </div>
  <div class="dp-step">
    <div class="n">STEP 02</div>
    <div class="t">AI understands</div>
    <div class="d">OpenAI converts intent into a clean JSON plan: metric, device, range.</div>
  </div>
  <div class="dp-step">
    <div class="n">STEP 03</div>
    <div class="t">Engine fetches</div>
    <div class="d">Hourly parquet partitions are scanned, merged, and filtered on the fly.</div>
  </div>
  <div class="dp-step">
    <div class="n">STEP 04</div>
    <div class="t">Answer lands</div>
    <div class="d">Table, charts, KPIs — plus a one-click CSV export of your slice.</div>
  </div>
</div>
        """,
        unsafe_allow_html=True,
    )


def render_brand_sidebar(
    parquet_relative_hint_fn,
    parquet_file_count_fn,
    DATA_DIR: Path,
    clear_data_cache_fn,
) -> None:
    st.sidebar.markdown(
        """
<div class="dp-brand">
  <div class="dp-brand-mark">⚡</div>
  <div class="dp-brand-text">
    <div class="bt1">DataPulse AI</div>
    <div class="bt2">Telemetry copilot</div>
  </div>
</div>
        """,
        unsafe_allow_html=True,
    )

    ai_on = bool(os.getenv("OPENAI_API_KEY", "").strip())
    if ai_on:
        st.sidebar.markdown(
            '<span class="dp-pill ok"><span class="dot"></span> AI parser online</span>',
            unsafe_allow_html=True,
        )
    else:
        st.sidebar.markdown(
            '<span class="dp-pill warn"><span class="dot"></span> Rule-based only</span>',
            unsafe_allow_html=True,
        )
        st.sidebar.caption("Add `OPENAI_API_KEY` to `.env` for full AI parsing.")

    st.sidebar.markdown("&nbsp;")
    st.sidebar.markdown(
        '<span class="dp-pill live"><span class="dot"></span> Data source</span>',
        unsafe_allow_html=True,
    )
    st.sidebar.markdown(
        f'<p class="dp-mono-hint">{html_module.escape(parquet_relative_hint_fn())}</p>',
        unsafe_allow_html=True,
    )
    st.sidebar.metric("Parquet files", parquet_file_count_fn(DATA_DIR))

    if st.sidebar.button("🔄 Reload data", use_container_width=True, type="primary"):
        st.session_state.data_revision = int(st.session_state.get("data_revision", 0)) + 1
        clear_data_cache_fn()
        st.rerun()

    st.sidebar.divider()
    with st.sidebar.expander("⚙️ Advanced", expanded=False):
        st.checkbox(
            "Show parsed JSON in chat",
            value=False,
            key="show_parse_json",
            help="Reveal the structured intent the AI produces for each query — useful for demo.",
        )
        st.toggle(
            "Force rule-based parser",
            value=False,
            help="Skip OpenAI even when a key is set.",
            key="force_rule_parser_toggle",
        )

    st.sidebar.divider()
    st.sidebar.caption("Built for **Hackathon 2026** · AI Innovation Challenge")


def render_chat_history(messages: List[dict[str, Any]]) -> None:
    dash_idx = 0
    for idx, msg in enumerate(messages):
        role = msg.get("role", "assistant")
        if role == "user" and idx > 0:
            st.markdown("---")
        with st.chat_message(role):
            content = msg.get("content", "")
            if role == "assistant":
                st.caption("Assistant")
                st.markdown(content, unsafe_allow_html=True)
                pkg = msg.get("pkg")
                if pkg is not None and isinstance(pkg, dict) and not pkg.get("error"):
                    render_results_dashboard(pkg, result_index=dash_idx)
                    dash_idx += 1
            else:
                st.caption("You")
                st.markdown(content, unsafe_allow_html=True)


def format_assistant_reply(
    summary: str,
    parsed: dict[str, Any],
    *,
    show_json: bool = False,
    elapsed_ms: Optional[int] = None,
) -> str:
    pub = {k: v for k, v in parsed.items() if not str(k).startswith("_")}
    parts: list[str] = [summary]
    if elapsed_ms is not None:
        parts.append(
            f'<div class="dp-time-badge">⚡ Answered in {elapsed_ms:,} ms</div>'
        )
    if show_json:
        parts.append(f"```json\n{json.dumps(pub, indent=2, default=str)}\n```")
    return "\n\n".join(parts)


def render_meta_chips(pkg: dict[str, Any]) -> None:
    df_work: pd.DataFrame = pkg["df_work"]
    meta = pkg.get("load_meta") or {}
    parsed = pkg.get("parsed") or {}

    win_label = str(meta.get("time_window_label") or "")
    n_files = int(meta.get("files_loaded") or 0)
    n_rows = int(meta.get("record_count") or len(df_work))
    n_merged = int(meta.get("records_merged") or 0)
    sup_q = parsed.get("supplier") or "all suppliers"
    tr = ""
    if meta.get("window_start") and meta.get("window_end"):
        tr = f"{meta['window_start']} → {meta['window_end']}"

    bits: list[str] = [
        f'<span class="tag">{n_files}</span> parquet file(s)'
    ]
    if parsed.get("supplier"):
        bits.append(f'supplier <strong>{html_module.escape(str(sup_q))}</strong>')
    if tr:
        bits.append(f'window <strong>{html_module.escape(tr)}</strong>')
    bits.append(f'<strong>{n_rows:,}</strong> rows')
    if n_merged and n_merged != n_rows:
        bits.append(f'merged <strong>{n_merged:,}</strong>')
    if meta.get("row_cap_applied"):
        bits.append(
            f'<span style="color:var(--amber);">demo cap</span> '
            f'<strong>{n_rows:,}</strong>/<strong>'
            f'{int(meta.get("rows_before_cap") or n_rows):,}</strong>'
        )
    meta_html = '<span class="sep">·</span>'.join(f"<span>{b}</span>" for b in bits)
    st.markdown(f'<div class="dp-meta">{meta_html}</div>', unsafe_allow_html=True)


def _export_column_options(df: pd.DataFrame) -> list[str]:
    if df is None or df.empty:
        return []
    out: list[str] = []
    for c in df.columns:
        if str(c).strip().lower().startswith("unnamed"):
            continue
        col = df[c]
        if hasattr(col, "notna") and int(col.notna().sum()) == 0:
            continue
        out.append(c)
    return out


def _chart_df(df: pd.DataFrame, *, max_points: int = 1500) -> pd.DataFrame | None:
    if df.empty or "_time" not in df.columns:
        return None
    d = df.copy()
    d["_time"] = pd.to_datetime(d["_time"], errors="coerce")
    d = d.dropna(subset=["_time"]).sort_values("_time")
    if len(d) > max_points:
        d = d.iloc[-max_points:]
    return d


def render_results_dashboard(pkg: dict[str, Any], *, result_index: int = 0) -> None:
    df_work: pd.DataFrame = pkg["df_work"]
    df_view: pd.DataFrame = pkg["df_view"]
    meta = pkg.get("load_meta") or {}
    avail = pkg.get("available_columns") or []
    parsed = pkg.get("parsed") or {}

    win_label = str(meta.get("time_window_label") or "")

    render_meta_chips(pkg)

    st.markdown('<div class="dp-section-h">Summary</div>', unsafe_allow_html=True)

    km = float(calculate_mileage(df_work).get("km_run") or 0)
    soc_pts = detect_soc_consumption(df_work) if "soc" in df_work.columns else None
    n = len(df_work)

    summary_md = business_summary_line(
        supplier=parsed.get("supplier"),
        imei=parsed.get("imei"),
        win_label=win_label or "selected window",
        soc_consumed_pts=soc_pts,
        km_run=km,
    )
    st.markdown(f'<div class="dp-bizline">{summary_md}</div>', unsafe_allow_html=True)

    soc_txt = "—" if soc_pts is None else f"{float(soc_pts):.1f}"
    st.markdown(
        f"""
<div class="dp-kpi-wrap">
  <div class="dp-kpi">
    <div class="lbl">Distance</div>
    <div class="val">{km}<span class="unit">km</span></div>
    <div class="sub">computed from odometer series</div>
  </div>
  <div class="dp-kpi">
    <div class="lbl">SOC consumed</div>
    <div class="val">{soc_txt}<span class="unit">pts</span></div>
    <div class="sub">battery delta across window</div>
  </div>
  <div class="dp-kpi">
    <div class="lbl">Records</div>
    <div class="val">{n:,}</div>
    <div class="sub">after filters &amp; merging</div>
  </div>
</div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander(
        "🔍 Column hints (from warehouse)",
        expanded=False,
        key=f"dp_exp_colhints_{result_index}",
    ):
        st.caption(", ".join(avail[:40]) or "—")

    with st.expander(
        "💡 Quick insights",
        expanded=False,
        key=f"dp_exp_insights_{result_index}",
    ):
        for tip in build_ai_insights(df_work)[:4]:
            st.markdown(f"· {tip}")

    if pkg.get("analysis") == "soc_drop" and pkg.get("soc_drop_alert"):
        st.warning("⚠️ Abnormal SOC drop pattern detected — inspect events below.")

    if pkg.get("analysis") == "soc_drop" and pkg.get("drops") is not None and not pkg["drops"].empty:
        with st.expander(
            "SOC decrease events",
            expanded=False,
            key=f"dp_exp_socdrop_{result_index}",
        ):
            st.dataframe(
                prepare_csv_export(pkg["drops"], ["soc"], "soc").head(100),
                use_container_width=True,
                height=200,
            )

    st.markdown('<div class="dp-section-h">Preview</div>', unsafe_allow_html=True)
    if df_view.empty:
        st.error("No rows to display or export for this query.")
    else:
        st.caption(
            f"Table shows first **{DEMO_PREVIEW_ROWS}** rows. "
            f"Exports use the full in-memory slice (max **{DEMO_FULL_PREVIEW_ROWS:,}** rows in demo mode)."
        )
        st.dataframe(
            df_view.head(DEMO_PREVIEW_ROWS),
            use_container_width=True,
            height=360,
        )
        with st.expander(
            f"Show full preview (up to {DEMO_FULL_PREVIEW_ROWS:,} rows)",
            expanded=False,
            key=f"dp_exp_fullprev_{result_index}",
        ):
            st.dataframe(
                df_view.head(DEMO_FULL_PREVIEW_ROWS),
                use_container_width=True,
                height=480,
            )

    with st.expander(
        "📈 Charts",
        expanded=False,
        key=f"dp_exp_charts_{result_index}",
    ):
        ch = _chart_df(df_work)
        if ch is not None and not ch.empty:
            chu = ch.drop_duplicates(subset=["_time"], keep="last").set_index("_time")
            skip_plot = frozenset({"_time", "imei", "supplier"})
            want = [c for c in (pkg.get("display_cols") or []) if c in chu.columns and c not in skip_plot]
            plot_cols: list[str] = []
            for c in want:
                s = pd.to_numeric(chu[c], errors="coerce")
                if int(s.notna().sum()) > 1:
                    plot_cols.append(c)
            if not plot_cols:
                for c in chu.columns:
                    if c in skip_plot:
                        continue
                    s = pd.to_numeric(chu[c], errors="coerce")
                    if int(s.notna().sum()) > 1:
                        plot_cols.append(c)
                    if len(plot_cols) >= 4:
                        break
            if plot_cols:
                st.caption("Series follow the columns selected for your query (up to four charts).")
                c_left, c_right = st.columns(2)
                for i, col in enumerate(plot_cols[:4]):
                    s = pd.to_numeric(chu[col], errors="coerce").dropna()
                    if len(s) < 2:
                        continue
                    tgt = c_left if i % 2 == 0 else c_right
                    with tgt:
                        st.caption(f"**{col}** vs time")
                        st.line_chart(s.astype(float))
            else:
                st.caption("No numeric time series columns in this slice for charts.")
        else:
            st.caption("No time series in this slice for charts.")

    st.markdown('<div class="dp-section-h">Export</div>', unsafe_allow_html=True)
    if df_view.empty:
        st.caption("No rows in this slice — CSV export is disabled.")
    else:
        opts_all = _export_column_options(df_view)
        if not opts_all:
            opts_all = [c for c in df_view.columns.tolist() if c in df_view.columns]
        q = st.text_input(
            "Search columns to export",
            value="",
            key=f"dp_column_search_{result_index}",
            placeholder="Type to filter the list (e.g. soc, odo)",
        ).strip()
        ql = q.lower()
        opts = [c for c in opts_all if ql in str(c).lower()] if ql else list(opts_all)
        if not opts and ql:
            st.caption("No column names matched — showing the first exportable columns instead.")
            opts = list(opts_all)[:60]
        if len(opts) > 80:
            opts = opts[:80]
            st.caption("Showing first 80 matches — refine search to narrow further.")

        default_pick = [c for c in (pkg.get("display_cols") or []) if c in opts][:15]
        if not default_pick:
            default_pick = opts[: min(12, len(opts))]

        pick = st.multiselect(
            "Columns for CSV export (max 20 selected)",
            options=opts,
            default=[c for c in default_pick if c in opts][:20],
            max_selections=20,
            key=f"telemetry_export_columns_{result_index}",
        )

        csv_full_bytes = df_view.to_csv(index=False).encode("utf-8")
        if pick:
            use_cols = [c for c in pick if c in df_view.columns]
            sub = df_view[use_cols] if use_cols else df_view
            csv_sel_bytes = sub.to_csv(index=False).encode("utf-8")
        else:
            csv_sel_bytes = csv_full_bytes

        d1, d2 = st.columns(2)
        with d1:
            st.download_button(
                "⬇ Download CSV (all visible columns)",
                data=csv_full_bytes,
                file_name="datapulse_export.csv",
                mime="text/csv",
                use_container_width=True,
                disabled=len(csv_full_bytes) == 0,
                key=f"dp_dl_full_csv_{result_index}",
                type="primary",
            )
        with d2:
            st.download_button(
                "⬇ Download CSV (selected columns)",
                data=csv_sel_bytes,
                file_name="datapulse_export_selected.csv",
                mime="text/csv",
                use_container_width=True,
                disabled=len(csv_sel_bytes) == 0,
                key=f"dp_dl_selected_csv_{result_index}",
            )
