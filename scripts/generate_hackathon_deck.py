"""
Generate DataPulse AI hackathon pitch deck (professional .pptx).
Run from project root: python scripts/generate_hackathon_deck.py
"""
from __future__ import annotations

import sys
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

# --- Brand (blue / purple AI theme) ---
C_BG_DARK = RGBColor(8, 10, 22)
C_BG_CARD = RGBColor(18, 22, 38)
C_ACCENT = RGBColor(129, 140, 248)  # indigo-400
C_ACCENT_2 = RGBColor(167, 139, 250)  # violet-400
C_TEXT = RGBColor(244, 244, 245)
C_MUTED = RGBColor(161, 161, 170)
C_BAR = RGBColor(99, 102, 241)

ROOT = Path(__file__).resolve().parents[1]
OUT_PATH = ROOT / "DataPulse_AI_Hackathon_Deck.pptx"

# Customizable (edit before export)
PRESENTER_NAME = "Rasika Ravindra Patil"
HACKATHON_NAME = "FOTA · EQUITANE Innovation Hackathon"


def _set_slide_dark_bg(slide) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = C_BG_DARK


def _add_left_accent_bar(slide) -> None:
    sh = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(0.22), Inches(7.5)
    )
    sh.fill.solid()
    sh.fill.fore_color.rgb = C_BAR
    sh.line.fill.background()


def _add_title_block(
    slide,
    title: str,
    *,
    subtitle: str | None = None,
    size: int = 40,
    top: float = 0.55,
) -> None:
    box = slide.shapes.add_textbox(Inches(0.55), Inches(top), Inches(12.2), Inches(1.4))
    tf = box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(size)
    p.font.bold = True
    p.font.color.rgb = C_TEXT
    p.font.name = "Segoe UI"
    p.alignment = PP_ALIGN.LEFT
    if subtitle:
        p2 = tf.add_paragraph()
        p2.text = subtitle
        p2.font.size = Pt(20)
        p2.font.color.rgb = C_MUTED
        p2.font.name = "Segoe UI"
        p2.space_before = Pt(8)


def _add_bullets(slide, lines: list[str], *, top: float = 1.95, left: float = 0.55) -> None:
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(12.0), Inches(5.0))
    tf = box.text_frame
    tf.word_wrap = True
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = line
        p.font.size = Pt(20)
        p.font.color.rgb = C_TEXT
        p.font.name = "Segoe UI"
        p.level = 0
        p.space_after = Pt(14)
        p.line_spacing = 1.15


def _add_small_footer(slide, text: str) -> None:
    box = slide.shapes.add_textbox(Inches(0.55), Inches(6.95), Inches(12.0), Inches(0.45))
    p = box.text_frame.paragraphs[0]
    p.text = text
    p.font.size = Pt(11)
    p.font.color.rgb = C_MUTED
    p.font.name = "Segoe UI"


def _add_icon_row(slide, items: list[tuple[str, str]], *, top: float = 2.0) -> None:
    """items: (emoji/symbol, label) — short labels under pseudo-icons."""
    n = len(items)
    w = 12.0 / max(n, 1)
    for i, (sym, label) in enumerate(items):
        left = 0.55 + i * w
        box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(w - 0.1), Inches(1.8))
        tf = box.text_frame
        p0 = tf.paragraphs[0]
        p0.text = sym
        p0.font.size = Pt(36)
        p0.alignment = PP_ALIGN.CENTER
        p1 = tf.add_paragraph()
        p1.text = label
        p1.font.size = Pt(14)
        p1.font.bold = True
        p1.font.color.rgb = C_ACCENT
        p1.font.name = "Segoe UI"
        p1.alignment = PP_ALIGN.CENTER
        p1.space_before = Pt(4)


def build() -> Path:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # --- Slide 1: Title ---
    s1 = prs.slides.add_slide(blank)
    _set_slide_dark_bg(s1)
    _add_left_accent_bar(s1)
    _add_title_block(
        s1,
        "DataPulse AI",
        subtitle='"Zero-Code Telemetry Validation using AI"',
        size=48,
        top=1.85,
    )
    meta = s1.shapes.add_textbox(Inches(0.55), Inches(4.35), Inches(12.0), Inches(1.6))
    mt = meta.text_frame
    mt.word_wrap = True
    for i, line in enumerate(
        (
            PRESENTER_NAME,
            HACKATHON_NAME,
            "2026",
        )
    ):
        p = mt.paragraphs[0] if i == 0 else mt.add_paragraph()
        p.text = line
        p.font.size = Pt(22) if i == 0 else Pt(18)
        p.font.bold = i == 0
        p.font.color.rgb = C_ACCENT if i == 0 else C_MUTED
        p.font.name = "Segoe UI"
        p.space_after = Pt(10)

    # Decorative card
    card = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(8.2), Inches(1.2), Inches(4.6), Inches(2.4))
    card.fill.solid()
    card.fill.fore_color.rgb = C_BG_CARD
    card.line.color.rgb = C_ACCENT
    card.line.width = Pt(1)
    tb = card.text_frame
    tb.margin_left = Inches(0.15)
    tb.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tb.paragraphs[0]
    p.text = "AI-native\ntelemetry\nvalidation"
    p.font.size = Pt(20)
    p.font.bold = True
    p.font.color.rgb = C_ACCENT_2
    p.font.name = "Segoe UI"
    p.alignment = PP_ALIGN.CENTER

    # --- Slide 2: Problem ---
    s2 = prs.slides.add_slide(blank)
    _set_slide_dark_bg(s2)
    _add_left_accent_bar(s2)
    _add_title_block(s2, "Problem Statement", subtitle="Why teams struggle with telemetry today", size=36)
    _add_bullets(
        s2,
        [
            "• Telemetry access is complex — queries, schemas, and infra",
            "• InfluxDB and time-series backends hit load and cost limits",
            "• S3 / object storage is powerful but painful to merge manually",
            "• Validation needs engineers — not PMs, QA, or field teams",
        ],
    )
    _add_small_footer(s2, "DataPulse AI")

    # --- Slide 3: Current challenges ---
    s3 = prs.slides.add_slide(blank)
    _set_slide_dark_bg(s3)
    _add_left_accent_bar(s3)
    _add_title_block(s3, "Current Challenges", subtitle="Operational reality at scale", size=36)
    _add_bullets(
        s3,
        [
            "• Many Parquet shards (e.g. 24+ files per day per fleet)",
            "• Manual merge, filter, and time-window stitching",
            "• Slow validation cycles — blocks releases and audits",
            "• Not accessible to non-developers who own the business outcome",
        ],
    )
    _add_small_footer(s3, "DataPulse AI")

    # --- Slide 4: Solution ---
    s4 = prs.slides.add_slide(blank)
    _set_slide_dark_bg(s4)
    _add_left_accent_bar(s4)
    _add_title_block(s4, "Solution Overview", subtitle="Ask in English — get validated data", size=36)
    _add_bullets(
        s4,
        [
            "• AI-powered query layer on top of your warehouse",
            "• Natural language and voice — no SQL, no scripts",
            "• Automated retrieval from hourly Parquet by intent",
            "• Zero coding — instant answers for mixed teams",
        ],
    )
    _add_small_footer(s4, "DataPulse AI")

    # --- Slide 5: Architecture ---
    s5 = prs.slides.add_slide(blank)
    _set_slide_dark_bg(s5)
    _add_left_accent_bar(s5)
    _add_title_block(s5, "How It Works", subtitle="End-to-end architecture", size=36)
    _add_icon_row(
        s5,
        [
            ("💬", "Query\nText / Voice"),
            ("🧠", "AI Parser\nOpenAI"),
            ("📦", "Data Engine\nParquet"),
            ("📊", "Results +\nInsights"),
        ],
        top=2.35,
    )
    flow = s5.shapes.add_textbox(Inches(0.55), Inches(4.55), Inches(12.0), Inches(1.8))
    fp = flow.text_frame.paragraphs[0]
    fp.text = "Structured JSON intent → selective file load → filters → charts & CSV export"
    fp.font.size = Pt(18)
    fp.font.color.rgb = C_MUTED
    fp.font.name = "Segoe UI"
    fp.alignment = PP_ALIGN.CENTER
    _add_small_footer(s5, "DataPulse AI")

    # --- Slide 6: Key features ---
    s6 = prs.slides.add_slide(blank)
    _set_slide_dark_bg(s6)
    _add_left_accent_bar(s6)
    _add_title_block(s6, "Key Features", subtitle="Built for real validation workflows", size=36)
    _add_bullets(
        s6,
        [
            "• Natural language queries — dates, ranges, IMEI, supplier",
            "• Voice command support (hands-free demos & ops)",
            "• Multi-parameter filtering — SOC, speed, odometer, and more",
            "• Date & time windows — hours, days, calendar days",
            "• CSV export — share evidence without another toolchain",
        ],
    )
    _add_small_footer(s6, "DataPulse AI")

    # --- Slide 7: AI component ---
    s7 = prs.slides.add_slide(blank)
    _set_slide_dark_bg(s7)
    _add_left_accent_bar(s7)
    _add_title_block(s7, "AI Component", subtitle="Flexible understanding, deterministic execution", size=36)
    _add_bullets(
        s7,
        [
            "• OpenAI API — tuned system prompt for telemetry domain",
            "• Natural language → structured JSON (IMEI, supplier, columns, time)",
            "• Rule-based fallback when the API is off — still demo-safe",
            "• Enables synonyms, combined queries, and evolving phrasing",
        ],
    )
    _add_small_footer(s7, "DataPulse AI · OpenAI")

    # --- Slide 8: Demo flow ---
    s8 = prs.slides.add_slide(blank)
    _set_slide_dark_bg(s8)
    _add_left_accent_bar(s8)
    _add_title_block(s8, "Demo Flow", subtitle="Four steps — under a minute", size=36)
    steps = ["① User asks in plain language", "② AI parses intent to JSON", "③ Engine loads only relevant Parquet", "④ Streamlit UI — table, KPIs, charts, download"]
    _add_bullets(s8, [f"• {t}" for t in steps], top=2.1)
    _add_small_footer(s8, "DataPulse AI")

    # --- Slide 9: Example queries ---
    s9 = prs.slides.add_slide(blank)
    _set_slide_dark_bg(s9)
    _add_left_accent_bar(s9)
    _add_title_block(s9, "Example Queries", subtitle="Same engine — different intents", size=36)
    _add_bullets(
        s9,
        [
            '• "Get SOC data for last 2 days"',
            '• "Show speed and mileage for IMEI 123"',
            '• "Give all data for 2026-04-18"',
        ],
        top=2.2,
    )
    note = s9.shapes.add_textbox(Inches(0.55), Inches(4.5), Inches(12.0), Inches(0.9))
    np = note.text_frame.paragraphs[0]
    np.text = "Voice works the same — speak, transcribe, parse, load."
    np.font.size = Pt(16)
    np.font.color.rgb = C_ACCENT
    np.font.italic = True
    np.font.name = "Segoe UI"
    _add_small_footer(s9, "DataPulse AI")

    # --- Slide 10: Business impact ---
    s10 = prs.slides.add_slide(blank)
    _set_slide_dark_bg(s10)
    _add_left_accent_bar(s10)
    _add_title_block(s10, "Business Impact", subtitle="Measurable day-one value", size=36)
    _add_bullets(
        s10,
        [
            "• Cuts manual slicing and ad-hoc scripting effort",
            "• Faster answers — minutes → seconds per question",
            "• No coding — unlocks PM, QA, fleet, and leadership",
            "• Higher productivity — fewer round-trips with data teams",
        ],
    )
    _add_small_footer(s10, "DataPulse AI")

    # --- Slide 11: Technical impact ---
    s11 = prs.slides.add_slide(blank)
    _set_slide_dark_bg(s11)
    _add_left_accent_bar(s11)
    _add_title_block(s11, "Technical Impact", subtitle="Engineering-grade under the hood", size=36)
    _add_bullets(
        s11,
        [
            "• Efficient processing — window-aware Parquet selection",
            "• Scalable layout — hourly shards, supplier hierarchy",
            "• Large dataset friendly — bounded file reads + demo caps",
            "• Clean AI + data boundary — JSON intent, typed pipeline",
        ],
    )
    _add_small_footer(s11, "DataPulse AI")

    # --- Slide 12: Why it wins ---
    s12 = prs.slides.add_slide(blank)
    _set_slide_dark_bg(s12)
    _add_left_accent_bar(s12)
    _add_title_block(s12, "Why This Solution Wins", subtitle="Hackathon-ready — production-minded", size=34)
    _add_bullets(
        s12,
        [
            "• Solves a real pain — telemetry validation at the edge of orgs",
            "• AI where it helps most — language → structure",
            "• Practical — Parquet + Streamlit is deployable tomorrow",
            "• Cross-team — same UI for engineers and stakeholders",
        ],
    )
    _add_small_footer(s12, "DataPulse AI")

    # --- Slide 13: Future scope ---
    s13 = prs.slides.add_slide(blank)
    _set_slide_dark_bg(s13)
    _add_left_accent_bar(s13)
    _add_title_block(s13, "Future Scope", subtitle="Roadmap after MVP", size=36)
    _add_bullets(
        s13,
        [
            "• Real-time streaming integration (Kafka / MQTT)",
            "• Advanced anomaly detection & alerting",
            "• Rich dashboard analytics & saved views",
            "• Multi-user auth, audit trails, and fleet workspaces",
        ],
    )
    _add_small_footer(s13, "DataPulse AI")

    # --- Slide 14: Thank you ---
    s14 = prs.slides.add_slide(blank)
    _set_slide_dark_bg(s14)
    _add_left_accent_bar(s14)
    ty = s14.shapes.add_textbox(Inches(0.55), Inches(2.5), Inches(12.2), Inches(1.5))
    tp = ty.text_frame.paragraphs[0]
    tp.text = "Thank You"
    tp.font.size = Pt(54)
    tp.font.bold = True
    tp.font.color.rgb = C_TEXT
    tp.font.name = "Segoe UI"
    tp.alignment = PP_ALIGN.CENTER
    q = ty.text_frame.add_paragraph()
    q.text = "Questions?"
    q.font.size = Pt(32)
    q.font.color.rgb = C_ACCENT
    q.font.name = "Segoe UI"
    q.alignment = PP_ALIGN.CENTER
    q.space_before = Pt(24)
    sub = s14.shapes.add_textbox(Inches(0.55), Inches(5.1), Inches(12.2), Inches(0.8))
    sp = sub.text_frame.paragraphs[0]
    sp.text = f"{PRESENTER_NAME} · {HACKATHON_NAME}"
    sp.font.size = Pt(18)
    sp.font.color.rgb = C_MUTED
    sp.font.name = "Segoe UI"
    sp.alignment = PP_ALIGN.CENTER

    prs.save(OUT_PATH)
    return OUT_PATH


def main() -> int:
    try:
        path = build()
    except ImportError:
        print("Missing dependency: pip install python-pptx", file=sys.stderr)
        return 1
    print(f"Wrote: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
