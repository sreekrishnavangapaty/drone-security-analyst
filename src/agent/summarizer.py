"""Database-grounded video and monitoring period summarization."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Any, Dict, List

from src.database.db_manager import DatabaseManager


@dataclass
class VideoSummaryResult:
    """Structured one-sentence executive summary and detailed event timeline."""

    one_sentence_summary: str
    monitoring_period: str
    total_frames: int
    total_events: int
    total_alerts: int
    important_objects: List[Dict[str, Any]]
    key_activities: List[str]
    security_incidents: List[Dict[str, Any]]
    detailed_timeline: List[Dict[str, Any]]


class VideoSummarizer:
    """Generates accurate summaries directly from stored SQLite frames, tracks, events, and alerts."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def generate_summary(self) -> VideoSummaryResult:
        """Build a 1-sentence summary and detailed timeline grounded in SQLite."""
        frames = self.db.query_frames(limit=1000)
        events = self.db.search_events(limit=1000)
        tracks = [t for t in self.db.get_object_tracks() if t["track_id"] != "TRK-SYSTEM"]
        alerts = self.db.query_alerts(limit=1000)

        if not frames and not events:
            return VideoSummaryResult(
                one_sentence_summary="No monitoring frames or events are currently stored in the database.",
                monitoring_period="N/A",
                total_frames=0,
                total_events=0,
                total_alerts=0,
                important_objects=[],
                key_activities=[],
                security_incidents=[],
                detailed_timeline=[],
            )

        timestamps = [f["timestamp"] for f in frames] or [e["timestamp"] for e in events]
        start_ts, end_ts = min(timestamps), max(timestamps)
        monitoring_period = f"{start_ts} to {end_ts}"

        clauses: List[str] = []
        # Highlight vehicles with entry counts
        vehicle_tracks = [t for t in tracks if t["object_type"] == "vehicle"]
        for vt in vehicle_tracks:
            label = vt["canonical_label"]
            entries = vt["entry_count"]
            if entries == 1:
                clauses.append(f"a {label} entered once")
            elif entries == 2:
                clauses.append(f"a {label} entered twice")
            elif entries > 2:
                clauses.append(f"a {label} entered {entries} times")
            else:
                clauses.append(f"a {label} was observed at {vt['last_zone']}")

        # Highlight non-suspicious and suspicious person observations
        person_tracks = [t for t in tracks if t["object_type"] == "person"]
        for pt in person_tracks:
            zone = pt["last_zone"]
            if pt["current_state"] == "loitering":
                clauses.append(f"a person loitered near the {zone.lower()}")
            elif zone == "Restricted Zone":
                clauses.append("an unauthorized person intruded into the restricted zone")
            else:
                clauses.append(f"a person was detected near the {zone.lower()}")

        # Highlight key alert types if not already mentioned
        alert_rules = {a["triggering_rule"] for a in alerts}
        if "LOW_DRONE_BATTERY" in alert_rules:
            clauses.append("a low-battery return-to-launch warning was triggered")

        if not clauses:
            clauses.append(f"{len(frames)} monitoring frames were indexed with no anomalous objects")

        if len(clauses) == 1:
            body = clauses[0]
        elif len(clauses) == 2:
            body = f"{clauses[0]} and {clauses[1]}"
        else:
            body = ", ".join(clauses[:-1]) + f", and {clauses[-1]}"

        one_sentence = f"During the monitored period ({start_ts} to {end_ts}), {body}."

        # Build detailed timeline combining events and alerts
        timeline: List[Dict[str, Any]] = []
        for ev in events:
            timeline.append(
                {
                    "timestamp": ev["timestamp"],
                    "type": "EVENT",
                    "zone": ev["location"],
                    "frame_id": ev["frame_id"],
                    "track_id": ev["track_id"],
                    "group_id": ev["group_id"],
                    "summary": (
                        f"{ev['object_description']} — {ev['activity']} "
                        f"at {ev['location']} ({ev['event_category']})"
                    ),
                    "suspicious": bool(ev["is_suspicious"]),
                }
            )
        for al in alerts:
            timeline.append(
                {
                    "timestamp": al["timestamp"],
                    "type": f"ALERT ({al['severity']})",
                    "zone": al["location"],
                    "frame_id": al["frame_id"] or "-",
                    "track_id": "-",
                    "group_id": al["triggering_rule"],
                    "summary": al["description"],
                    "suspicious": True,
                }
            )
        timeline.sort(key=lambda item: item["timestamp"])

        activity_counts = Counter(
            ev["event_category"] for ev in events if ev["object_type"] != "system"
        )
        key_activities = [
            f"{cat.replace('_', ' ').title()}: {cnt} event(s)"
            for cat, cnt in activity_counts.most_common()
        ]

        return VideoSummaryResult(
            one_sentence_summary=one_sentence,
            monitoring_period=monitoring_period,
            total_frames=len(frames),
            total_events=len(events),
            total_alerts=len(alerts),
            important_objects=tracks,
            key_activities=key_activities,
            security_incidents=alerts,
            detailed_timeline=timeline,
        )
