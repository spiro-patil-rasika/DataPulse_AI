# DataPulse AI

**Zero-code telemetry validation using natural language and AI.**  
Ask questions in plain English (or voice), get filtered Parquet telemetry, KPIs, charts, and CSV export—no SQL or scripts.

---

## Features

- **Natural-language queries** — time ranges (hours, days, calendar dates, yesterday/today), IMEI, supplier, associate IDs, and measurement columns (SOC, speed, odometer, etc.).
- **OpenAI-powered intent parsing** with **rule-based fallback** when the API key is missing or the sidebar forces rules-only mode.
- **Voice input** (optional; see [Voice](#voice-input-optional)).
- **Hackathon demo helpers** — quick time presets, optional IMEI field, and one-click example queries in the Streamlit UI.
- **Efficient Parquet loading** — window-aware hourly shard selection under `data/parquet/`.
- **Exports** — run artifacts (e.g. CSV) saved per query via `export_outputs`.

---

## Requirements

- **Python 3.11+** (3.12 recommended; voice extras can be picky on 3.13 + Windows)
- **Telemetry data** as hourly Parquet files (see [Data layout](#data-layout))

---

## Quick start

```bash
cd DataPulse_AI
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux

pip install -r requirements.txt
copy .env.example .env          # if you use an example; otherwise create .env (see below)
streamlit run app.py
```

Open the URL Streamlit prints (usually `http://localhost:8501`).

---

## Environment variables

Create a `.env` file in the project root (same folder as `app.py`). Common variables:

| Variable | Purpose |
|----------|---------|
| `OPENAI_API_KEY` | Enables OpenAI for NL → structured intent (JSON). Without it, the app uses the **rule-based parser** only. |
| `OPENAI_MODEL` | Optional override (default is a small GPT model suitable for parsing). |

Other keys may appear in your local `.env` for voice or cloud STT—see `voice_module.py` for details.

---

## Data layout

Hourly Parquet files are expected under:

`data/parquet/<dataset_name>/YYYY/MM/DD/YYYYMMDDHH.parquet`

The dataset folder name is set in **`telemetry_config.py`** (`PARQUET_DATASET_NAME`, default `trakmate_data`). Adjust if your fleet folder differs.

Ingest / sample helpers live under **`scripts/`** (e.g. CSV → Parquet, sample data generation).

---

## Usage

1. **Type** a question in the chat box, or use **Quick demo** buttons / **Try these queries**.
2. Optionally set **Enter IMEI (optional)** — it is appended to quick/example queries when not already in the text.
3. Review the **intent line** (what will be fetched), then the table, KPIs, charts, and downloads.

**Examples**

- `Get SOC data for last 2 days`
- `Show data for imei 123 for last 5 hours`
- `Give all data for 2026-04-18`
- `Get speed and SOC for last 3 hours`

**Advanced (sidebar)**

- Toggle **Force rule-based parser** to skip OpenAI.
- **Show parsed JSON in chat** for debugging intent.

---

## Voice input (optional)

Install extra deps (PyAudio can be awkward on Windows—see `requirements-voice.txt`):

```bash
pip install -r requirements-voice.txt
```

Then use **Start / Stop** in the voice bar inside the app. Transcription depends on your `voice_module` configuration.

---

## Presentation deck (optional)

To regenerate the hackathon-style `.pptx`:

```bash
pip install python-pptx
python scripts/generate_hackathon_deck.py
```

Output: `DataPulse_AI_Hackathon_Deck.pptx` (edit presenter/hackathon names at the top of the script).

---

## Project structure

| Path | Role |
|------|------|
| `app.py` | Streamlit entrypoint, pipeline orchestration, demo UI |
| `ai_parser.py` | NL → structured intent (OpenAI + rules + IMEI recovery) |
| `data_processor.py` | Parquet load/merge, time/IMEI/supplier filters, metrics helpers |
| `data_loader.py` | Cached manifest + `load_telemetry_for_parsed` |
| `telemetry_config.py` | Parquet root path and dataset name |
| `ui_components.py` | Layout, charts, export UI |
| `voice_module.py` | Microphone + transcription hooks |
| `export_outputs.py` | Persist run artifacts |
| `parquet_shard_cache.py` | Cached shard reads for Streamlit |
| `scripts/` | Ingest, samples, deck generator |

---

## Troubleshooting

- **No rows / empty slice** — Confirm Parquet files exist under `data/parquet/<dataset>/`, widen the time window, or relax IMEI/supplier filters.
- **IMEI filter seems wrong** — Check console logs for `[DataPulse] Filtering IMEI` and row counts before/after filter. Ensure the Parquet column normalizes to `imei` (case-insensitive source names are handled).
- **Reload data after file changes** — Use **Reload data** in the sidebar to bump the cache revision.
- **UI / Python edits not showing in the browser** — (1) **Save the file** (Streamlit runs what is on disk; an unsaved Cursor buffer is ignored). (2) On OneDrive, wait for sync or compare line count on disk vs the editor. (3) `app.py` reloads **`ui_components`** on each run so UI changes apply without restarting; for other modules (`data_processor`, `ai_parser`, …) stop Streamlit (**Ctrl+C**) and run `streamlit run app.py` again, or touch `app.py` after edits so the process picks them up. (4) Do a hard refresh in the browser (**Ctrl+Shift+R**).
- **Broken imports after pasting a “patch”** — This repo uses `data_loader`, `ai_parser`, `export_outputs`, and `ui_components`. Names like `data_cache`, `ui`, `intent_parser`, or `telemetry_pipeline` are not part of this project and will fail on import.

---

## License / attribution

Use and adapt for your hackathon or internal demos as needed; add your org’s license when you publish the repo.
