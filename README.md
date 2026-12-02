# Drone Security Analyst Agent (FlytBase AI Engineer Assignment)

An autonomous prototype for a **docked security patrol drone (`FLYT-DOCK-01`)** monitoring a fixed property across five perimeter zones (**Main Gate**, **Parking Area**, **Garage**, **Warehouse**, and **Restricted Zone**).

The system processes drone telemetry and video frames, extracts structured object/activity records, maintains cross-frame tracking context (preventing duplicate entry counts), indexes every frame in SQLite for historical retrieval, triggers deduplicated real-time security alerts, summarizes monitoring periods, and powers a grounded AI Security Analyst Agent with conversational follow-up memory.

---

## Key Features & Value Proposition

- **24/7 Automated Property Monitoring:** Eliminates manual video scrubbing by pairing live/simulated drone telemetry with automated visual event logging.
- **Cross-Domain Frame-by-Frame Indexing (SQLite):** Every frame is indexed by timestamp, zone, detected objects, telemetry link, event category, and source mode for instant forensic queries.
- **Cross-Frame Context Management:** Tracks recurring objects (`blue ford f150`, `person`, `white delivery van`) across zones and groups continuous sightings into single visits (`entry_count` increments only on true new entries after an exit).
- **Honest Vision-Language Separation:** Strictly distinguishes `simulated` feeds, Hugging Face `vlm_transformers` (BLIP) captions, and offline `cv_heuristic` OpenCV analysis—never fabricating detections or license plates.
- **Configurable Security Alert Engine:** Deterministic rules for **Person Loitering**, **Midnight Main Gate Activity**, **Repeated Confirmed Vehicle Entry**, **Restricted-Zone Intrusion**, and **Low Drone Battery**, protected by SQLite `dedup_key` deduplication.
- **AI Security Analyst Agent & Summarizer:** Natural-language Q&A grounded strictly in SQLite data with follow-up context resolution, plus one-sentence and timeline video summarization.
- **9-Page Streamlit SOC Dashboard:** Overview Dashboard, Drone Telemetry, Video Analysis, Frame Explorer, Event History, Security Alerts, AI Security Analyst, Video Summary, and System Settings.

---

## System Architecture

```text
DRONE TELEMETRY ──► TELEMETRY PROCESSOR ──┐
                                          ▼
VIDEO FRAMES ─────► VISION-LANGUAGE (BLIP / CV Fallback) ──► OBJECT & EVENT EXTRACTION ──► CONTEXT MANAGEMENT
                                                                                                   │
                                                                                                   ▼
                                                                                     SQLITE FRAME INDEX DB
                                                                                       │               │
                                                                                       ▼               ▼
                                                                             SECURITY ALERTS    AI ANALYST AGENT
                                                                             & DASHBOARD        & SUMMARIZER
```

Detailed architecture and ER diagrams are available in `submission/Architecture_and_Design.md` and `submission/diagrams/`.

---

## Technology Stack

| Component | Technology | Justification |
| :--- | :--- | :--- |
| **Runtime** | Python 3.12 | Prebuilt wheels for Torch, Transformers, OpenCV, LangChain, and Streamlit |
| **Dashboard & Charts** | Streamlit + Plotly + Custom CSS | Rapid, interactive SOC UI with real-time filtering and responsive layouts |
| **Computer Vision & VLM** | OpenCV (`opencv-python-headless`), Hugging Face `transformers` (`Salesforce/blip-image-captioning-base`), `torch` | Free, local, zero-API-cost image captioning + reliable OpenCV MP4 extraction and pixel fallback |
| **Database** | SQLite 3 (WAL/FK enabled + SQL indexes) | Zero-infrastructure persistent relational storage and sub-millisecond frame indexing |
| **AI Agent** | `langchain` / `langchain-core` + grounded SQL retrieval | Structured prompt orchestration, conversational follow-up state, and zero-hallucination guarantees |
| **Testing** | Pytest + `pytest-cov` | Automated verification of extraction, context tracking, alerts, persistence, and QA |

---

## Folder Structure

```text
drone-security-analyst/
├── app.py                              # 9-page Streamlit SOC dashboard
├── requirements.txt
├── pytest.ini
├── .env.example
├── .gitignore
├── config/
│   └── settings.py                     # Zone coordinates, .env loader, AlertConfig
├── src/
│   ├── pipeline.py                     # End-to-end DroneSecurityPipeline orchestrator
│   ├── models/schemas.py               # Typed domain dataclasses
│   ├── telemetry/simulator.py          # Docked drone telemetry simulator
│   ├── vision/
│   │   ├── frame_processor.py          # Simulated dataset, image upload, OpenCV MP4 extraction
│   │   └── vlm_analyzer.py             # BLIP VLM + honest OpenCV fallback
│   ├── extraction/extractor.py         # Object, color, model, activity, suspiciousness extraction
│   ├── context/context_manager.py      # Object tracks, visit grouping, confirmed vs possible match
│   ├── database/db_manager.py          # SQLite schema, indexes, CRUD, forensic queries
│   ├── alerts/alert_engine.py          # Configurable Rules A–E + deduplication
│   ├── agent/
│   │   ├── analyst_agent.py            # Grounded conversational AI Security Analyst
│   │   └── summarizer.py               # 1-sentence & timeline summarizer
│   └── ui/                             # Custom CSS & Plotly chart helpers
├── scripts/
│   ├── seed_demo_data.py               # Seeds SQLite DB + synthetic sample frames + MP4 clip
│   ├── generate_diagrams.py            # Generates PNG architecture & ER diagrams
│   └── capture_screenshots.py          # Captures headless Chrome screenshots of live app
├── tests/                              # Automated Pytest suite
├── data/                               # SQLite DB & sample frames
└── submission/                         # Technical PDF report, docs, diagrams, screenshots
```

---

## Windows PowerShell Setup & Running Instructions

### 1. Clone and Create Virtual Environment
```powershell
git clone <your-private-repo-url>
cd drone-security-analyst
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
*(Or using `uv`: `uv venv --python 3.12 .venv` followed by `.\.venv\Scripts\Activate.ps1`)*

### 2. Install Dependencies
```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```
*(Optional: to enable local Hugging Face BLIP neural image captioning, also run `pip install -r requirements-vlm.txt` and set `ALLOW_HF_DOWNLOAD=true` in `.env`. On lightweight cloud hosts such as Streamlit Community Cloud, `requirements.txt` alone deploys cleanly without downloading large PyTorch/CUDA binaries.)*

### 3. Configure Environment Variables
```powershell
Copy-Item .env.example .env
```
No paid API keys are required. Leave `OPENAI_API_KEY` and `GOOGLE_API_KEY` blank for 100% free local operation. To run strictly without downloading Hugging Face BLIP weights, set `VLM_MODE=heuristic` and `ALLOW_HF_DOWNLOAD=false` in `.env`.

### 4. Seed Demonstration Dataset
```powershell
python scripts\seed_demo_data.py
```

### 5. Run the Application
```powershell
streamlit run app.py
```
Open your browser at `http://localhost:8501`.

### 6. Run Automated Tests
```powershell
python -m pytest -v
```

---

## Sample Questions for the AI Security Analyst

- *"What objects were detected today?"*
- *"How many vehicles entered today?"* → Follow-up: *"What about the blue truck?"* → *"Did it exit?"*
- *"What happened near the main gate?"*
- *"Were there any people detected after midnight?"*
- *"Were there any high-priority alerts?"*
- *"Summarize today's monitoring activity."*
- *"Which areas had the most activity?"*

---

## Limitations & Future Scope

- **Current Limitations:** Without downloaded BLIP weights or a GPU, real image uploads use lightweight OpenCV lighting/color heuristics (`cv_heuristic`) rather than full semantic captioning. Simulated scenarios rely on curated descriptions paired with synthetic aerial frames.
- **Future Scope:** Real-time RTSP/WebRTC drone stream ingestion, YOLO/RT-DETR bounding-box tracking with ByteTrack re-identification, OCR license plate recognition, and multi-drone fleet coordination via FlytBase APIs.
