# Automated Testing & Quality Assurance Report

**Project:** Drone Security Analyst Agent (FlytBase AI Engineer Assignment)  
**Test Framework:** Pytest 9.2.0 (`pytest-cov` 7.1.0)  
**Python Runtime:** Python 3.12.13 (`.venv`)  
**Platform:** Windows (win32)

---

## 1. Test Environment & Isolation Strategy

- **Isolated Temporary SQLite Databases:** Every test receives a fresh temporary directory (`tmp_path`) via `tests/conftest.py` (`temp_settings`, `pipeline`, `seeded_pipeline`), ensuring zero state leakage between tests and zero mutation of `data/drone_security.db`.
- **Offline Honest Vision Mode:** Unit tests configure `vlm_mode="heuristic"` and `allow_hf_download=False` to verify deterministic behavior without requiring network access or downloaded weights.
- **Configuration File:** `pytest.ini` configures `testpaths = tests` and verbose tracebacks (`-v --tb=short`).

---

## 2. Test Case Matrix & Actual Results

All **22 test cases** across 5 test modules executed cleanly with **22 PASSED, 0 FAILED**:

| # | Test File | Test Function | Expected Behavior | Actual Outcome |
| :--- | :--- | :--- | :--- | :--- |
| 1 | `test_telemetry_and_db.py` | `test_telemetry_covers_all_monitoring_zones` | Patrol cycle covers Main Gate, Parking Area, Garage, Warehouse, Restricted Zone | **PASSED** |
| 2 | `test_telemetry_and_db.py` | `test_frame_successfully_stored` | Frame + linked telemetry saved and retrievable by object search | **PASSED** |
| 3 | `test_telemetry_and_db.py` | `test_search_by_object` | Object query returns 6 Ford F150 frames and 1 white delivery van event | **PASSED** |
| 4 | `test_telemetry_and_db.py` | `test_search_by_timestamp` | Time-window query (`08:00`–`09:00`) returns 4 morning frames | **PASSED** |
| 5 | `test_telemetry_and_db.py` | `test_historical_event_retrieval` | Location (`Main Gate`) returns 5 events; suspicious filter returns >= 3 | **PASSED** |
| 6 | `test_telemetry_and_db.py` | `test_database_persistence_across_restarts` | Re-instantiating `DroneSecurityPipeline` preserves all 12 frames, 12 events, 5 alerts | **PASSED** |
| 7 | `test_telemetry_and_db.py` | `test_indexing_scalability_benchmark` | Isolated 200-frame ingestion + indexed object & time-window query benchmark | **PASSED** |
| 8 | `test_extraction_and_context.py` | `test_vehicle_correctly_identified_in_simulated_data` | Identifies `blue`, `Ford F150`, `vehicle`, and keeps `identifier=None` | **PASSED** |
| 9 | `test_extraction_and_context.py` | `test_multiple_observations_no_duplicate_entries` | 3 consecutive sightings across Main Gate/Parking/Garage yield `entry_count == 1` and 1 `group_id` | **PASSED** |
| 10 | `test_extraction_and_context.py` | `test_repeated_confirmed_entries_counted_correctly` | 6 simulated frames (enter -> exit -> re-enter) yield `confirmed`, `entry_count == 2`, `exit_count == 1` | **PASSED** |
| 11 | `test_extraction_and_context.py` | `test_real_footage_distinguishes_possible_visual_match` | Non-simulated VLM vehicle observations track as `possible_match` | **PASSED** |
| 12 | `test_alerts.py` | `test_loitering_alert_generated` | Dwell >= 300s at Main Gate triggers `PERSON_LOITERING` (`HIGH`) | **PASSED** |
| 13 | `test_alerts.py` | `test_midnight_alert_generated` | Nighttime Main Gate person triggers `MIDNIGHT_ACTIVITY` | **PASSED** |
| 14 | `test_alerts.py` | `test_restricted_zone_alert_generated` | Restricted Zone entry triggers `RESTRICTED_ZONE_INTRUSION` (`CRITICAL`) | **PASSED** |
| 15 | `test_alerts.py` | `test_low_battery_alert_generated` | Telemetry battery < 20% triggers `LOW_DRONE_BATTERY` | **PASSED** |
| 16 | `test_alerts.py` | `test_repeated_vehicle_entry_alert_and_deduplication` | 2nd confirmed entry triggers 1 `REPEATED_VEHICLE_ENTRY`; extra frame does not duplicate; status updates to `RESOLVED` | **PASSED** |
| 17 | `test_agent_and_summary.py` | `test_ai_agent_database_grounded_answers` | Answers detected objects, midnight people, high-priority alerts, summary, busiest zone, Main Gate, last vehicle, suspicious events; rejects unobserved queries | **PASSED** |
| 18 | `test_agent_and_summary.py` | `test_followup_questions_preserve_context` | Follow-ups (`"How many vehicles entered today?"` -> `"What about the blue truck?"` -> `"Did it exit?"`) preserve entity context and cite `08:25:00` | **PASSED** |
| 19 | `test_agent_and_summary.py` | `test_video_summarization` | Generates 1-sentence summary mentioning blue Ford F150 twice & Restricted Zone + 17 timeline items | **PASSED** |
| 20 | `test_vision_and_edge_cases.py` | `test_opencv_video_extraction_and_honest_vlm_fallback` | Extracts 3 frames from MP4 via OpenCV; labels each `cv_heuristic` with valid image file | **PASSED** |
| 21 | `test_vision_and_edge_cases.py` | `test_image_upload_cv_heuristic_analysis` | Dark image upload accurately tagged `night / low-light` in `cv_heuristic` mode | **PASSED** |
| 22 | `test_vision_and_edge_cases.py` | `test_invalid_inputs_handled` | Empty prompt returns `empty_input`; missing/corrupt MP4 raises `FileNotFoundError`/`ValueError`; invalid alert status raises `ValueError` | **PASSED** |

---

## 3. Edge Cases & Known Limitations

- **Edge Cases Verified:**
  - Empty or whitespace-only agent queries return a helpful guidance prompt instead of crashing.
  - Corrupt/non-video binary files raise clean `ValueError` exceptions during OpenCV ingestion.
  - Unobserved entities (e.g., *"Did a purple helicopter land on the roof?"*) return `evidence_count = 0` without hallucination.
  - Consecutive frames of a vehicle moving across property zones do not inflate `entry_count`.
- **Known Limitations:**
  - In offline environments without cached Hugging Face weights, `VLMAnalyzer` runs OpenCV lighting/color heuristics (`cv_heuristic`) rather than BLIP captioning.
  - Streamlit UI rendering is validated via live headless Chrome screenshot capture (`scripts/capture_screenshots.py`) rather than browser DOM unit tests.
