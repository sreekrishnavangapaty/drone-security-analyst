# Demo Video Recording & Voiceover Script (5–8 Minutes)

**Target Duration:** ~6 minutes 30 seconds *(satisfies the 5 to 8 minute requirement)*  
**Required Split (per FlytBase 2026 Brief):**
- **~80% Product Demo (~5 min 00 sec):** Live deployed app walkthrough — video processing, context summaries, agent recommendations, scalability benchmark, frame descriptions, and generated captions.
- **~20% Your Engineering Process (~1 min 30 sec):** Problem breakdown before prompting, your first prompt, how you guided AI tools in the IDE/terminal, debugging caught by tests, and verification thinking.

**Format:** Screen recording (1080p) with your own voiceover, shared as a viewable-by-anyone link (Google Drive, unlisted YouTube, or Loom). *Videos without voiceover are rejected.*

---

## PART A — LIVE APPLICATION DEMO (~80% | 0:00 – 5:05)

### 0:00 – 0:35 | 1. Introduction & Deployed App Overview
- **Screen Action:** Open your live **deployed Streamlit URL** on the **Overview Dashboard**.
- **Voiceover:**
  > "Hi, I'm presenting my FlytBase Agentic AI Engineer assignment: the **Drone Security Analyst Agent**. Docked autonomous drones generate continuous telemetry and video streams, but property owners need immediate threat detection and searchable historical answers—not hours of raw video scrubbing. Here is our deployed prototype monitoring five property zones: Main Gate, Parking Area, Garage, Warehouse, and Restricted Zone. On the Overview Dashboard, we immediately see 12 indexed frames, 5 tracked entities, 5 open alerts, an executive 1-sentence summary, and interactive Plotly timelines."

### 0:35 – 1:15 | 2. Telemetry Simulation & Perimeter Mapping
- **Screen Action:** Click **Drone Telemetry**. Point to the GPS Perimeter Map and Battery/Altitude chart, then click **"Simulate New Multi-Zone Patrol Cycle"**.
- **Voiceover:**
  > "In Drone Telemetry, we track `FLYT-DOCK-01` across GPS coordinates, altitude, speed, battery percentage, and flight status. Clicking 'Simulate New Multi-Zone Patrol Cycle' generates a fresh patrol across all five zones and persists it directly to SQLite, while automatically checking battery health rules."

### 1:15 – 2:10 | 3. Video Processing, OpenCV Extraction & Honest VLM Separation
- **Screen Action:** Click **Video Analysis**. Show the **Simulated Patrol Dataset** tab (`Simulated Feed` badges + synthetic aerial HUD frames). Then switch to **Upload Video (OpenCV Extraction)** and click **"Process Built-in Sample Patrol MP4"** (or upload an image under **Upload Image**).
- **Voiceover:**
  > "In Video Analysis, the system strictly separates simulated data from real media analysis. The Simulated Dataset tab shows our 24-hour perimeter scenario with synthetic aerial previews. Under Upload Video, OpenCV extracts frames at configurable time intervals and runs our Vision-Language Analyzer—using Hugging Face BLIP when weights are available locally, or falling back transparently to OpenCV lighting and color heuristics without ever fabricating unverified object classes or license plates."

### 2:10 – 3:05 | 4. Cross-Frame Context Management & Frame-by-Frame Indexing + Scale
- **Screen Action:** Click **Event History** to show `Object Observation History` (`blue ford f150`: 6 observations, 2 entries, 1 exit). Then click **Frame Explorer**, search `Ford F150`, and open the **"Why Frame-by-Frame Indexing Matters & Live Scalability Benchmark"** expander. Select `1000` frames and click **"Run Isolated Indexing Scalability Benchmark"**.
- **Voiceover:**
  > "A core requirement is cross-frame context. In Event History, notice the blue Ford F150 appears across six frames—entering at 08:15, moving through Parking Area and Garage, exiting at 08:25, and re-entering at 12:00. Our Context Manager groups the morning visit and midday visit accurately into 2 confirmed entries rather than 6. Moving to Frame Explorer, every frame is indexed in SQLite by timestamp, zone, and objects. To verify scalability, let's run the isolated 1,000-frame benchmark right here—it ingests and indexes 1,000 frames in fractions of a second and executes forensic object and time-window queries in just a few milliseconds."

### 3:05 – 3:45 | 5. Security Alert Engine & Recommendations
- **Screen Action:** Click **Security Alerts**. Show `CRITICAL` (`RESTRICTED_ZONE_INTRUSION`), `HIGH` (`MIDNIGHT_ACTIVITY`, `PERSON_LOITERING`), `MEDIUM` (`REPEATED_VEHICLE_ENTRY`), and `LOW_DRONE_BATTERY`. Click **Ack** on one alert.
- **Voiceover:**
  > "In Security Alerts, five configurable deterministic rules fire with operator recommendations and SQLite `dedup_key` deduplication so repeated frames don't flood guards. We see our critical restricted-zone intrusion, after-midnight loitering at the Main Gate, repeated confirmed vehicle entry, and low-battery return-to-launch warning, with persistent Acknowledge and Resolve actions."

### 3:45 – 5:05 | 6. AI Security Analyst, Follow-up Questions & Video Summary
- **Screen Action:** Click **AI Security Analyst**. Run:
  1. `"How many vehicles entered today?"`
  2. `"What about the blue truck?"`
  3. `"Did it exit?"`
  Expand **Grounded DB Evidence**, then switch to **Video Summary** to show the 1-sentence summary and timeline exports.
- **Voiceover:**
  > "In the AI Security Analyst tab, every answer is grounded strictly in SQLite queries—zero hallucination. When I ask 'How many vehicles entered today?', it reports 3 entries across 2 vehicles. Following up with 'What about the blue truck?' and 'Did it exit?' preserves conversational entity context and returns the exact entry timestamps `08:15` and `12:00` plus the `08:25` exit, with inspectable JSON database evidence underneath. Finally, Video Summary gives property owners a one-sentence shift recap and downloadable timeline."

---

## PART B — YOUR ENGINEERING PROCESS (~20% | 5:05 – 6:30)

### 5:05 – 6:30 | 7. Thinking Before Prompting, First Prompt, IDE Workflow & Verification
- **Screen Action:** Switch to your **IDE** (showing `submission/Requirement_Traceability_Matrix.md` and `src/` folder structure) and **Terminal** (running `.\.venv\Scripts\python.exe -m pytest -v`), plus optionally show `submission/diagrams/system_architecture.png`.
- **Voiceover:**
  > "Finally, I want to briefly walk through my engineering process. Before writing a single line of code or prompting the AI, I broke the problem down into a Requirement Traceability Matrix—separating ingestion, vision analysis, cross-frame state management, SQLite indexing, and rule evaluation so we wouldn't conflate simulated descriptions with real VLM inference. My initial prompt directed the AI coding assistant to scaffold this modular architecture, define clean typed schemas, and enforce anti-fabrication rules. As the AI generated each component, I directed and verified its output in the IDE and terminal—for instance, writing 22 automated Pytest cases actually caught a subtle follow-up routing bug where asking 'Did it exit?' matched entry-count intent before checking exit keywords. Fixing that precedence and re-running the full Pytest suite ensured every behavior in the deployed app is backed by deterministic tests. Thank you!"
