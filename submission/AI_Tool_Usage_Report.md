# AI-Assisted Development Tool Usage Report

**Project:** Drone Security Analyst Agent (FlytBase AI Engineer Assignment)

---

## 1. Overview

In alignment with the assignment's emphasis on modern AI-assisted software engineering, an autonomous AI coding agent inside the **Antigravity IDE** environment assisted throughout architecture design, implementation, automated testing, diagram generation, and technical documentation, with strict human-auditable engineering standards and deterministic verification.

---

## 2. How AI Tools Accelerated Each Development Phase

| Development Phase | AI Assistance Applied | Verification & Engineering Controls Applied |
| :--- | :--- | :--- |
| **Requirement Analysis & Traceability** | Parsed the 3-page FlytBase assignment PDF and structured the 13-point `Requirement_Traceability_Matrix.md` before writing code. | Verified every requirement against the official PDF pages (telemetry, video, extraction, context, indexing, alerts, QA, summarization, tests, documentation). |
| **Architecture & Schema Design** | Designed the 7-stage modular pipeline (`src/`) and normalized 6-table SQLite schema (`telemetry`, `frames`, `detected_objects`, `object_tracks`, `events`, `alerts`) with foreign keys and SQL indexes. | Validated relational integrity (`PRAGMA foreign_keys = ON`) and persistence across application restarts via Pytest. |
| **Vision & Simulation Layer** | Generated `DroneTelemetrySimulator`, `VideoFrameProcessor` (synthetic aerial PNG renderer, OpenCV MP4 clip writer/extractor), and `VLMAnalyzer` (Hugging Face BLIP + OpenCV heuristic fallback). | Enforced strict separation of `simulated`, `vlm_transformers`, and `cv_heuristic` tags; prohibited fabricating object labels or license plates when VLM weights are offline. |
| **Context Management & Alert Rules** | Drafted `ContextManager` state transitions (`inside`/`exited`/`loitering`) and `SecurityAlertEngine` Rules A–E with composite `dedup_key` deduplication. | Tested edge cases: multi-zone single visit must yield `entry_count = 1`, re-entry after exit yields `entry_count = 2`, and repeated frames never create duplicate alerts. |
| **AI Security Analyst Agent** | Built `SecurityAnalystAgent` using `langchain-core` `ChatPromptTemplate`, conversational follow-up state, and parameterized SQLite queries. | Caught and fixed a routing bug during automated testing where `"Did it exit?"` initially routed to entry-count instead of exit timestamps (`08:25:00`). |
| **Streamlit SOC Dashboard** | Created the 9-page dark SOC interface (`app.py`, `src/ui/styles.py`, `src/ui/components.py`) with Plotly telemetry maps, timelines, frame explorer, and live alert actions. | Launched the live Streamlit server and captured genuine headless Chrome screenshots across 7 pages to verify rendering and layout. |
| **Automated QA & Documentation** | Authored 21 Pytest unit/integration tests, Matplotlib diagram generators, and HTML-to-PDF technical report scripts. | Executed the full `pytest` suite locally and audited every claim, path, and count in the final report against actual command output. |

---

## 3. Concrete Debugging Example from AI-Assisted Workflow

During initial Pytest execution (`tests/test_agent_and_summary.py`), 20 of 21 tests passed, while `test_followup_questions_preserve_context` failed on step 3 (`"Did it exit?"`):
- **Root Cause:** The follow-up routing rule in `src/agent/analyst_agent.py` matched `last_intent == "object_entry_count"` before checking for explicit `"exit"` keywords, returning the entry summary instead of the exit timestamp (`08:25:00`).
- **Resolution:** Added an explicit exit/movement follow-up branch ahead of entry-count routing so follow-up questions about exits retrieve exact `activity == "exiting"` records and cite `FRM-0007` (`08:25:00`).
- **Verification:** Re-ran `pytest -v` and confirmed all 21/21 test cases passed.

---

## 4. Reflection on Productivity & Limitations

- **Productivity Gain:** AI-assisted scaffolding compressed multi-layer boilerplate (SQLite schema, Plotly figures, Streamlit multi-page layout, and Pytest fixtures) so engineering focus stayed on domain logic: visit grouping, alert deduplication, anti-hallucination grounding, and honest VLM fallback.
- **Human/Verifier Oversight:** Automated tests, headless browser rendering checks, and visual diagram inspections were essential to catch subtle defects (the follow-up exit routing bug and an overflowing table header box in `database_er_diagram.png`).
