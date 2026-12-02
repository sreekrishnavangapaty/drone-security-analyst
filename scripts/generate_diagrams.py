"""Generate crisp, publication-grade PNG diagrams for the submission package."""

from __future__ import annotations

from pathlib import Path
from typing import Tuple

import matplotlib.patches as patches
import matplotlib.pyplot as plt

DIAGRAMS_DIR = Path(__file__).resolve().parent.parent / "submission" / "diagrams"


def _setup_fig(title: str, subtitle: str, figsize: Tuple[float, float] = (12, 7.2)):
    fig, ax = plt.subplots(figsize=figsize, dpi=220)
    fig.patch.set_facecolor("#0f172a")
    ax.set_facecolor("#0f172a")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    ax.text(
        50,
        95.5,
        title,
        ha="center",
        va="center",
        fontsize=15,
        fontweight="bold",
        color="#f8fafc",
        fontfamily="sans-serif",
    )
    ax.text(
        50,
        91.5,
        subtitle,
        ha="center",
        va="center",
        fontsize=9.5,
        color="#94a3b8",
        fontfamily="sans-serif",
    )
    return fig, ax


def _box(
    ax,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    body: str = "",
    facecolor: str = "#1e293b",
    edgecolor: str = "#38bdf8",
    title_color: str = "#f8fafc",
):
    rect = patches.FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.6,rounding_size=1.8",
        facecolor=facecolor,
        edgecolor=edgecolor,
        linewidth=1.6,
    )
    ax.add_patch(rect)
    if body:
        ax.text(
            x + w / 2,
            y + h * 0.66,
            title,
            ha="center",
            va="center",
            fontsize=9.5,
            fontweight="bold",
            color=title_color,
        )
        ax.text(
            x + w / 2,
            y + h * 0.30,
            body,
            ha="center",
            va="center",
            fontsize=7.6,
            color="#cbd5e1",
        )
    else:
        ax.text(
            x + w / 2,
            y + h / 2,
            title,
            ha="center",
            va="center",
            fontsize=9.5,
            fontweight="bold",
            color=title_color,
        )


def _arrow(ax, x1: float, y1: float, x2: float, y2: float, label: str = "", color: str = "#38bdf8"):
    ax.annotate(
        "",
        xy=(x2, y2),
        xytext=(x1, y1),
        arrowprops=dict(arrowstyle="-|>,head_width=0.5,head_length=0.8", color=color, lw=1.6),
    )
    if label:
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        ax.text(
            mx,
            my + 1.5,
            label,
            ha="center",
            va="center",
            fontsize=7.4,
            color="#e2e8f0",
            bbox=dict(boxstyle="round,pad=0.2", facecolor="#0f172a", edgecolor="none"),
        )


def draw_system_architecture() -> Path:
    fig, ax = _setup_fig(
        "System Architecture — Drone Security Analyst Agent",
        "Modular End-to-End Pipeline from Docked Drone Telemetry & Video to Alerts, QA & Summarization",
        figsize=(12, 8),
    )
    _box(ax, 34, 79, 32, 8.5, "1. Drone Telemetry Simulator", "GPS, Altitude, Speed, Battery %, 5 Zones", edgecolor="#22c55e")
    _box(ax, 34, 67, 32, 8.5, "2. Video Frame Processor", "Simulated Feed | Image Upload | OpenCV MP4", edgecolor="#38bdf8")
    _box(ax, 34, 55, 32, 8.5, "3. Vision-Language Analysis", "HF BLIP Captioning + Honest CV Heuristic Fallback", edgecolor="#38bdf8")
    _box(ax, 34, 43, 32, 8.5, "4. Object & Event Extraction", "Vehicles, People, Color, Model, Activity, Zone", edgecolor="#a855f7")
    _box(ax, 34, 31, 32, 8.5, "5. Context Management", "Track History, Visit Grouping, Entry/Exit State", edgecolor="#a855f7")
    _box(ax, 30, 18.5, 40, 8.5, "6. SQLite Frame Indexing Database", "Normalized Tables + SQL Temporal/Spatial Indexes", facecolor="#172554", edgecolor="#60a5fa")

    _box(ax, 6, 4.5, 27, 9.5, "7A. Security Alert Engine", "Rules A–E + Dedup Guard -> Alert UI", facecolor="#2c141c", edgecolor="#ef4444")
    _box(ax, 36.5, 4.5, 27, 9.5, "7B. AI Security Analyst", "LangChain Prompt + Follow-up Context", facecolor="#132a2e", edgecolor="#14b8a6")
    _box(ax, 67, 4.5, 27, 9.5, "7C. Video Summarizer", "1-Sentence Summary + Event Timeline", facecolor="#272013", edgecolor="#f59e0b")

    for y_top, y_bot in [(79, 75.5), (67, 63.5), (55, 51.5), (43, 39.5), (31, 27)]:
        _arrow(ax, 50, y_top, 50, y_bot)

    _arrow(ax, 38, 18.5, 20, 14, color="#ef4444")
    _arrow(ax, 50, 18.5, 50, 14, color="#14b8a6")
    _arrow(ax, 62, 18.5, 80, 14, color="#f59e0b")

    out = DIAGRAMS_DIR / "system_architecture.png"
    fig.savefig(out, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    return out


def draw_data_flow() -> Path:
    fig, ax = _setup_fig(
        "Data Flow & Identifier Linkage",
        "Correlating Telemetry, Frames, Object Tracks, Visit Groups, Events, and Alerts",
        figsize=(12, 6.8),
    )
    _box(ax, 3, 62, 20, 16, "Telemetry Stream", "telemetry_id\nzone, timestamp\nbattery_pct, GPS", edgecolor="#22c55e")
    _box(ax, 27.5, 62, 20, 16, "Video / Frame Feed", "frame_id\ntelemetry_id (FK)\nsource_mode, image", edgecolor="#38bdf8")
    _box(ax, 52, 62, 20, 16, "Entity Extractor", "object_type, color\nvehicle_type, activity\nis_suspicious", edgecolor="#a855f7")
    _box(ax, 76.5, 62, 20, 16, "Context Manager", "track_id, group_id\nentry_count, state\nconfirmed/possible", edgecolor="#f59e0b")

    _arrow(ax, 23, 70, 27.5, 70, "tel_id")
    _arrow(ax, 47.5, 70, 52, 70, "caption")
    _arrow(ax, 72, 70, 76.5, 70, "entities")

    _box(ax, 25, 34, 50, 14, "SQLite Persistent Store (drone_security.db)", "Indexed by timestamp, zone, track_id, group_id, event_category, severity", facecolor="#172554", edgecolor="#60a5fa")
    _arrow(ax, 38, 62, 42, 48, "frame_id")
    _arrow(ax, 86, 62, 62, 48, "event_id / track_id")

    _box(ax, 8, 9, 26, 14, "Security Alert Engine", "alert_id -> frame_id\ndedup_key protection", facecolor="#2c141c", edgecolor="#ef4444")
    _box(ax, 38, 9, 26, 14, "Streamlit SOC UI", "9 Interactive Views\nPlotly + Frame Cards", facecolor="#1e293b", edgecolor="#38bdf8")
    _box(ax, 68, 9, 26, 14, "AI Analyst & Summary", "SQL-Grounded Answers\n1-Sentence Summary", facecolor="#132a2e", edgecolor="#14b8a6")

    _arrow(ax, 36, 34, 21, 23, color="#ef4444")
    _arrow(ax, 50, 34, 51, 23, color="#38bdf8")
    _arrow(ax, 64, 34, 81, 23, color="#14b8a6")

    out = DIAGRAMS_DIR / "data_flow.png"
    fig.savefig(out, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    return out


def draw_video_pipeline() -> Path:
    fig, ax = _setup_fig(
        "Video Processing & Vision-Language Pipeline",
        "Strict Separation Between Simulated Scenarios, BLIP VLM Inference, and Honest CV Fallback",
        figsize=(12, 6.8),
    )
    _box(ax, 4, 66, 26, 15, "Path A: Simulated Dataset", "12-Frame 24h Scenario\nSynthetic Aerial PNGs\nsource_mode = simulated", edgecolor="#6366f1")
    _box(ax, 37, 66, 26, 15, "Path B: Image Upload", "PNG / JPG / WEBP Snapshot\nSaved to data/uploads/", edgecolor="#38bdf8")
    _box(ax, 70, 66, 26, 15, "Path C: Video Upload", "MP4 / AVI / MOV\nOpenCV cv2.VideoCapture\nSampled Every N Seconds", edgecolor="#22c55e")

    _box(ax, 37, 42, 26, 14, "VLMAnalyzer", "1. Try HF BLIP Captioning\n2. Else OpenCV Heuristic\n(Never Fabricates Labels)", facecolor="#132a2e", edgecolor="#14b8a6")
    _arrow(ax, 50, 66, 50, 56)
    _arrow(ax, 83, 66, 63, 49)

    _box(ax, 25, 16, 50, 15, "ObjectEventExtractor & Frame Indexer", "Extracts vehicle color/model, person, activity, zone\nStores confidence + uncertainty_note in SQLite", facecolor="#172554", edgecolor="#60a5fa")
    _arrow(ax, 17, 66, 34, 31, "deterministic")
    _arrow(ax, 50, 42, 50, 31, "VLM / CV caption")

    out = DIAGRAMS_DIR / "video_processing_pipeline.png"
    fig.savefig(out, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    return out


def draw_ai_agent_workflow() -> Path:
    fig, ax = _setup_fig(
        "AI Security Analyst Agent Workflow",
        "Conversational Follow-Up Context Resolution Grounded Strictly in SQLite Records",
        figsize=(12, 6.8),
    )
    _box(ax, 5, 65, 22, 16, "1. User Question", "\"How many vehicles entered?\"\nFollow-up: \"What about blue truck?\"", edgecolor="#38bdf8")
    _box(ax, 34, 65, 26, 16, "2. Context Resolver", "Reads session memory:\nlast_intent, last_object,\nlast_location, last_time", edgecolor="#a855f7")
    _box(ax, 67, 65, 28, 16, "3. Intent & Parameter Router", "Summary | Alerts | Midnight\nZone Activity | Entry Count\nLocation | Keyword Search", edgecolor="#f59e0b")

    _arrow(ax, 27, 73, 34, 73)
    _arrow(ax, 60, 73, 67, 73)

    _box(ax, 24, 36, 52, 15, "4. SQLite Grounded Retrieval + LangChain Prompt", "Executes parameterized queries on frames, events, object_tracks, alerts\nReturns empty/not-found honestly if 0 records match", facecolor="#172554", edgecolor="#60a5fa")
    _arrow(ax, 81, 65, 60, 51)

    _box(ax, 14, 9, 32, 15, "5A. Grounded Answer", "Cites exact counts, timestamps,\nzones, and frame IDs", facecolor="#132a2e", edgecolor="#14b8a6")
    _box(ax, 54, 9, 32, 15, "5B. Evidence & Memory Update", "Displays raw SQLite evidence JSON\nUpdates follow-up state + DB log", facecolor="#1e293b", edgecolor="#22c55e")

    _arrow(ax, 42, 36, 30, 24)
    _arrow(ax, 58, 36, 70, 24)

    out = DIAGRAMS_DIR / "ai_agent_workflow.png"
    fig.savefig(out, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    return out


def draw_database_er() -> Path:
    fig, ax = _setup_fig(
        "SQLite Database Entity-Relationship Diagram",
        "Normalized Relational Schema with Foreign Keys and Temporal/Spatial/Object Indexes",
        figsize=(12, 7.6),
    )
    _box(ax, 4, 62, 26, 21, "telemetry (PK: telemetry_id)", "drone_id, timestamp [IDX]\nlatitude, longitude, altitude\nspeed, battery_pct, zone [IDX]\nflight_status", edgecolor="#22c55e")
    _box(ax, 37, 62, 28, 21, "frames (PK: frame_id)", "telemetry_id (FK), timestamp [IDX]\nzone [IDX], source_mode\ndescription, detected_objects_json\nevent_category [IDX], image_path", edgecolor="#38bdf8")
    _box(ax, 72, 62, 24, 21, "object_tracks (PK: track_id)", "canonical_label [IDX]\nobject_type, color, vehicle_type\nfirst_seen, last_seen\nentry_count, exit_count, state", edgecolor="#f59e0b")

    _box(ax, 4, 20, 31, 23, "detected_objects (PK: detection_id)", "frame_id (FK -> frames)\ntrack_id (FK -> object_tracks)\nobject_type [IDX], color\nvehicle_type, identifier\nconfidence, match_type", edgecolor="#a855f7")
    _box(ax, 39, 20, 29, 23, "events (PK: event_id)", "frame_id (FK), telemetry_id (FK)\ntrack_id (FK), group_id [IDX]\ntimestamp [IDX], location [IDX]\nactivity, event_category\nis_suspicious [IDX], match_type", edgecolor="#60a5fa")
    _box(ax, 72, 20, 24, 23, "alerts (PK: alert_id)", "event_id (FK), frame_id (FK)\ntelemetry_id (FK)\ntimestamp [IDX], severity [IDX]\ntriggering_rule, status [IDX]\ndedup_key (UNIQUE)", edgecolor="#ef4444")

    _arrow(ax, 30, 72, 37, 72, "1:N")
    _arrow(ax, 44, 62, 22, 43, "1:N")
    _arrow(ax, 51, 62, 51, 43, "1:N")
    _arrow(ax, 82, 62, 59, 43, "1:N")
    _arrow(ax, 68, 31, 72, 31, "0..N")

    out = DIAGRAMS_DIR / "database_er_diagram.png"
    fig.savefig(out, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    return out


def draw_alert_workflow() -> Path:
    fig, ax = _setup_fig(
        "Security Alert Generation & Deduplication Workflow",
        "Deterministic Evaluation of Rules A–E with SQLite Unique Dedup Key Protection",
        figsize=(12, 7.0),
    )
    _box(ax, 4, 68, 24, 14, "Incoming Telemetry & Events", "TelemetryRecord + StructuredEvent\n+ Context Dwell Time & Entry Count", edgecolor="#38bdf8")

    _box(ax, 35, 76, 29, 8, "Rule A: Person Loitering", "dwell >= loitering_threshold_seconds -> HIGH", edgecolor="#f97316")
    _box(ax, 35, 65, 29, 8, "Rule B: Midnight Gate Activity", "Main Gate person & hour in night window -> HIGH", edgecolor="#f97316")
    _box(ax, 35, 54, 29, 8, "Rule C: Repeated Vehicle Entry", "confirmed entries >= threshold -> MEDIUM", edgecolor="#eab308")
    _box(ax, 35, 43, 29, 8, "Rule D: Restricted Intrusion", "location == Restricted Zone -> CRITICAL", edgecolor="#ef4444")
    _box(ax, 35, 32, 29, 8, "Rule E: Low Drone Battery", "battery_pct < low_battery_threshold -> MED/HIGH", edgecolor="#22c55e")

    for ry in (80, 69, 58, 47, 36):
        _arrow(ax, 28, 74, 35, ry)

    _box(ax, 71, 51, 25, 19, "Deduplication Guard", "Composite dedup_key\n(rule + track/zone + window)\nINSERT OR IGNORE in SQLite", facecolor="#172554", edgecolor="#60a5fa")
    for ry in (80, 69, 58, 47, 36):
        _arrow(ax, 64, ry, 71, 60)

    _box(ax, 71, 17, 25, 17, "Alert Dashboard & Lifecycle", "OPEN -> ACKNOWLEDGED -> RESOLVED\nLinked Frame + Recommended Action", facecolor="#2c141c", edgecolor="#ef4444")
    _arrow(ax, 83.5, 51, 83.5, 34)

    out = DIAGRAMS_DIR / "alert_generation_workflow.png"
    fig.savefig(out, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    return out


def main() -> None:
    DIAGRAMS_DIR.mkdir(parents=True, exist_ok=True)
    files = [
        draw_system_architecture(),
        draw_data_flow(),
        draw_video_pipeline(),
        draw_ai_agent_workflow(),
        draw_database_er(),
        draw_alert_workflow(),
    ]
    for f in files:
        print(f"Generated diagram: {f}")


if __name__ == "__main__":
    main()
