# Architecture and Design Document

**Project:** Drone Security Analyst Agent (FlytBase AI Engineer Assignment)

---

## 1. High-Level System Architecture

The Drone Security Analyst Agent implements an autonomous, modular pipeline designed for a **docked perimeter surveillance drone** (`FLYT-DOCK-01`) monitoring a fixed estate across five zones: **Main Gate**, **Parking Area**, **Garage**, **Warehouse**, and **Restricted Zone**.

![System Architecture](diagrams/system_architecture.png)

```mermaid
flowchart TD
    T["1. Drone Telemetry Simulator<br/>(GPS, Altitude, Speed, Battery, Zone)"] --> TP["Telemetry Processor"]
    V["2. Video Frame Processor<br/>(Simulated Feed | Image Upload | OpenCV MP4)"] --> VLM["3. Vision-Language Analysis<br/>(HF BLIP + Honest CV Heuristic Fallback)"]
    TP --> DB
    VLM --> EXT["4. Object & Event Extraction<br/>(Vehicle Color/Model, Person, Activity, Confidence)"]
    EXT --> CTX["5. Context Management<br/>(Object Tracks, Visit Grouping, Entry/Exit State)"]
    CTX --> DB["6. SQLite Frame Indexing Database<br/>(Normalized Schema + Temporal/Spatial Indexes)"]
    DB --> ALERT["7A. Security Alert Engine<br/>(Rules A-E + Dedup Guard)"]
    DB --> AGENT["7B. AI Security Analyst Agent<br/>(LangChain Prompt + Follow-up Context)"]
    DB --> SUM["7C. Video Summarizer<br/>(1-Sentence Summary + Chronological Timeline)"]
    ALERT --> UI["Alert Dashboard"]
    AGENT --> QA["Conversational QA"]
```

---

## 2. Component Architecture

| Layer | Module | Responsibility |
| :--- | :--- | :--- |
| **Configuration** | `config/settings.py` | Zone coordinates, `.env` loading, configurable alert thresholds (`AlertConfig`) |
| **Schemas** | `src/models/schemas.py` | Typed dataclasses: `TelemetryRecord`, `FrameRecord`, `ExtractedEntity`, `StructuredEvent`, `ObjectTrack`, `SecurityAlert`, `AgentResponse` |
| **Telemetry** | `src/telemetry/simulator.py` | `DroneTelemetrySimulator` generating patrol cycles and 24-hour demo schedules |
| **Vision** | `src/vision/vlm_analyzer.py`, `src/vision/frame_processor.py` | `VLMAnalyzer` (Hugging Face BLIP + OpenCV fallback) & `VideoFrameProcessor` (simulated frames, image upload, OpenCV MP4 extraction) |
| **Extraction** | `src/extraction/extractor.py` | `ObjectEventExtractor` parsing vehicles, colors, models, persons, legible IDs, locations, activities, and suspicious flags |
| **Context** | `src/context/context_manager.py` | `ContextManager` tracking cross-frame identities, visit groups, entry/exit counts, and `confirmed` vs `possible_match` status |
| **Storage & Indexing** | `src/database/db_manager.py` | `DatabaseManager` managing SQLite tables, foreign keys, indexes, and forensic queries |
| **Alerts** | `src/alerts/alert_engine.py` | `SecurityAlertEngine` evaluating Rules A–E with `dedup_key` protection |
| **AI Agent & Summary** | `src/agent/analyst_agent.py`, `src/agent/summarizer.py` | `SecurityAnalystAgent` (LangChain prompt + SQL-grounded retrieval + follow-up memory) & `VideoSummarizer` |
| **Orchestration** | `src/pipeline.py` | `DroneSecurityPipeline` coordinating ingestion through alert generation |
| **Presentation** | `app.py`, `src/ui/*` | 9-page dark-themed Streamlit Security Operations Center (SOC) dashboard |

---

## 3. Data Flow & Identifier Linkage

Every observation links across subsystems using deterministic primary and foreign keys:

![Data Flow](diagrams/data_flow.png)

1. `telemetry_id` (`TEL-0004`) captures drone coordinates, altitude, speed, battery percentage, flight status, and zone at timestamp `T`.
2. `frame_id` (`FRM-0004`) references `telemetry_id` and records `source_mode` (`simulated`, `vlm_transformers`, or `cv_heuristic`), description, detected objects JSON, and image path.
3. `track_id` (`TRK-VEH-80951E`) links recurring appearances of the same object across frames, while `group_id` (`GRP-TRK-VEH-80951E-V1`) groups continuous frames of one property visit.
4. `event_id` (`EVT-FRM-0004-1`) ties `frame_id`, `telemetry_id`, `track_id`, and `group_id` together with structured activity and suspiciousness metadata.
5. `alert_id` (`ALT-...`) links back to triggering `event_id`, `frame_id`, and `telemetry_id`.

---

## 4. Video Processing Workflow

![Video Processing Pipeline](diagrams/video_processing_pipeline.png)

- **Strict Provenance Separation:** Simulated scenario frames are tagged `source_mode = "simulated"`, Hugging Face BLIP captions are tagged `source_mode = "vlm_transformers"`, and offline OpenCV statistical descriptions are tagged `source_mode = "cv_heuristic"`.
- **Anti-Fabrication Guarantee:** When BLIP weights are unavailable offline, `VLMAnalyzer` inspects brightness (night vs daylight), edge density, and dominant HSV color without inventing unverified object classes or license plates.

---

## 5. Database Indexing & Entity-Relationship Design

![Database ER Diagram](diagrams/database_er_diagram.png)

```mermaid
erDiagram
    TELEMETRY ||--o{ FRAMES : "telemetry_id"
    FRAMES ||--o{ DETECTED_OBJECTS : "frame_id"
    FRAMES ||--o{ EVENTS : "frame_id"
    OBJECT_TRACKS ||--o{ DETECTED_OBJECTS : "track_id"
    OBJECT_TRACKS ||--o{ EVENTS : "track_id"
    EVENTS ||--o{ ALERTS : "event_id"
    FRAMES ||--o{ ALERTS : "frame_id"
    TELEMETRY ||--o{ ALERTS : "telemetry_id"
```

SQL indexes (`idx_frames_ts`, `idx_frames_zone`, `idx_frames_category`, `idx_events_ts`, `idx_events_loc`, `idx_events_type`, `idx_events_track`, `idx_events_group`, `idx_alerts_severity`) allow sub-millisecond forensic retrieval across thousands of indexed frames without scanning raw media files.

---

## 6. Context Management

To prevent counting consecutive frames of one vehicle visit as multiple entries:
- `ContextManager` tracks `current_state` (`observed`, `inside`, `exited`, `loitering`).
- Entering transitions `current_state` to `inside`, increments `entry_count`, and starts a new `group_id` (`V1`).
- Subsequent sightings in `Parking Area` and `Garage` preserve `current_state = inside` and reuse `V1` without incrementing `entry_count`.
- Exiting at `Main Gate` increments `exit_count` and sets `current_state = exited`.
- A subsequent re-entry at `12:00:00` transitions `exited -> inside`, increments `entry_count` to `2`, and creates `V2`.
- Real VLM footage without legible license plates uses `match_type = "possible_match"`, distinguishing heuristic visual similarity from confirmed identity.

---

## 7. Security Alert Generation Workflow

![Alert Generation Workflow](diagrams/alert_generation_workflow.png)

All five configurable rules (`PERSON_LOITERING`, `MIDNIGHT_ACTIVITY`, `REPEATED_VEHICLE_ENTRY`, `RESTRICTED_ZONE_INTRUSION`, `LOW_DRONE_BATTERY`) generate structured alerts protected by a SQLite `UNIQUE` constraint on `dedup_key`, ensuring repeated frames in the same incident never flood operators with duplicate alerts.

---

## 8. AI Security Analyst Agent Workflow

![AI Agent Workflow](diagrams/ai_agent_workflow.png)

The agent maintains per-session memory (`last_intent`, `last_object_query`, `last_location`, `last_time_filter`) so elliptical follow-up questions (*"How many vehicles entered today?"* -> *"What about the blue truck?"* -> *"Did it exit?"*) resolve cleanly against actual SQLite query results with inspectable raw evidence records.
