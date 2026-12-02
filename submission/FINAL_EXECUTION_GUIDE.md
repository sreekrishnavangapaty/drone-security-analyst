# Final Execution & Demonstration Guide (Windows PowerShell)

Follow these step-by-step instructions to open, configure, run, demonstrate, and test the **Drone Security Analyst Agent** on Windows.

---

## 1. Open the Project & Activate Virtual Environment

```powershell
cd "C:\Users\drvij\.gemini\antigravity\scratch\drone-security-analyst"
.\.venv\Scripts\Activate.ps1
```
*(If PowerShell blocks script activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` first, or invoke Python directly via `.\.venv\Scripts\python.exe`.)*

---

## 2. Install Dependencies (Only Needed on a Fresh Machine)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

---

## 3. Configure Environment Variables

```powershell
Copy-Item .env.example .env
```
Default values in `.env.example` work out-of-the-box with **zero paid API keys**.
- `VLM_MODE=auto` tries Hugging Face BLIP (`Salesforce/blip-image-captioning-base`) and falls back automatically to `cv_heuristic` if offline.
- Set `VLM_MODE=heuristic` and `ALLOW_HF_DOWNLOAD=false` to force instant offline heuristic mode.

---

## 4. Initialize & Seed the Database

```powershell
.\.venv\Scripts\python.exe scripts\seed_demo_data.py
```
This initializes `data/drone_security.db`, generates 12 synthetic aerial drone frames + 1 sample MP4 patrol clip in `data/sample_frames/`, processes all 12 frames with telemetry, and generates 5 security alerts.

---

## 5. Run the Streamlit Dashboard

```powershell
.\.venv\Scripts\streamlit.exe run app.py
```
Your browser will open `http://localhost:8501`.

---

## 6. Feature-by-Feature Demonstration Steps

1. **Overview Dashboard:** Review the KPI strip, Executive Summary banner, Event Timeline scatter plot, and Zone Activity bar chart.
2. **Drone Telemetry:** Filter by zone and click **"Simulate New Multi-Zone Patrol Cycle"** to append live patrol records and inspect the property coordinate map.
3. **Video Analysis:**
   - Show the **Simulated Patrol Dataset** tab (`Simulated Feed` badge).
   - Switch to **Upload Image (VLM / CV)** to analyze any `.png`/`.jpg` snapshot.
   - Switch to **Upload Video (OpenCV Extraction)** and click **"Process Built-in Sample Patrol MP4"** to demonstrate real OpenCV frame extraction.
4. **Frame Explorer:** Search `Ford F150`, filter by `Main Gate`, or filter by timestamp range (`08:00:00` to `09:00:00`).
5. **Event History:** Show `Object Observation History` proving `blue ford f150` has `total_observations = 6`, `entry_count = 2`, `exit_count = 1`, and grouped visits (`V1`, `V2`).
6. **Security Alerts:** Review `CRITICAL` (Restricted Zone), `HIGH` (Midnight Gate, Loitering), `MEDIUM` (Repeated Entry), and Low Battery alerts. Test **Ack** / **Resolve** buttons.
7. **AI Security Analyst:** Run *"How many vehicles entered today?"*, follow up with *"What about the blue truck?"*, then *"Did it exit?"* and open the **Grounded DB Evidence** expander.
8. **Video Summary:** Inspect the 1-sentence summary, unified timeline, and Markdown/JSON export buttons.
9. **System Settings:** Adjust thresholds (e.g., Loitering Threshold, Low Battery %) and click **Save Alert Configuration**.

---

## 7. Execute Automated Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## 8. Troubleshooting

| Issue | Resolution |
| :--- | :--- |
| `python` resolves to Microsoft Store alias | Always use `.\.venv\Scripts\python.exe` after activating `.venv` |
| Streamlit asks for email on first launch | `.streamlit/config.toml` already disables telemetry; press Enter if prompted |
| BLIP model download is slow or offline | Set `VLM_MODE=heuristic` and `ALLOW_HF_DOWNLOAD=false` in `.env` |
| Need a clean demo reset | Click **Reseed Simulated Demonstration Dataset** in **System Settings** or re-run `scripts\seed_demo_data.py` |
