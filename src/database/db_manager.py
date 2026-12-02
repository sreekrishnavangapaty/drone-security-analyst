"""SQLite persistence and frame-by-frame indexing layer."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

from config.settings import AlertConfig
from src.models.schemas import (
    FrameRecord,
    ObjectTrack,
    SecurityAlert,
    StructuredEvent,
    TelemetryRecord,
)


class DatabaseManager:
    """Manages SQLite storage, relational integrity, SQL indexes, and historical queries."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._batch_conn: Optional[sqlite3.Connection] = None
        self.initialize_database()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        """Yield a configured SQLite connection with foreign keys enabled."""
        if self._batch_conn is not None:
            yield self._batch_conn
            return
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @contextmanager
    def batch_session(self) -> Iterator[None]:
        """Keep a single transactional SQLite connection open across bulk operations."""
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        self._batch_conn = conn
        try:
            yield
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            self._batch_conn = None
            conn.close()

    def initialize_database(self) -> None:
        """Create normalized tables and SQL indexes if they do not exist."""
        with self.connect() as conn:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS telemetry (
                    telemetry_id TEXT PRIMARY KEY,
                    drone_id TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    latitude REAL NOT NULL,
                    longitude REAL NOT NULL,
                    altitude REAL NOT NULL,
                    speed REAL NOT NULL,
                    battery_pct REAL NOT NULL,
                    zone TEXT NOT NULL,
                    flight_status TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS frames (
                    frame_id TEXT PRIMARY KEY,
                    telemetry_id TEXT,
                    timestamp TEXT NOT NULL,
                    zone TEXT NOT NULL,
                    source_mode TEXT NOT NULL,
                    description TEXT NOT NULL,
                    raw_vlm_caption TEXT,
                    detected_objects_json TEXT NOT NULL DEFAULT '[]',
                    event_category TEXT NOT NULL,
                    image_path TEXT,
                    confidence REAL NOT NULL DEFAULT 0.9,
                    uncertainty_note TEXT,
                    FOREIGN KEY (telemetry_id) REFERENCES telemetry(telemetry_id) ON DELETE SET NULL
                );

                CREATE TABLE IF NOT EXISTS object_tracks (
                    track_id TEXT PRIMARY KEY,
                    canonical_label TEXT NOT NULL,
                    object_type TEXT NOT NULL,
                    color TEXT,
                    vehicle_type TEXT,
                    identifier TEXT,
                    first_seen TEXT NOT NULL,
                    last_seen TEXT NOT NULL,
                    total_observations INTEGER NOT NULL DEFAULT 1,
                    entry_count INTEGER NOT NULL DEFAULT 0,
                    exit_count INTEGER NOT NULL DEFAULT 0,
                    current_state TEXT NOT NULL DEFAULT 'observed',
                    last_zone TEXT NOT NULL,
                    match_type TEXT NOT NULL DEFAULT 'confirmed'
                );

                CREATE TABLE IF NOT EXISTS detected_objects (
                    detection_id TEXT PRIMARY KEY,
                    frame_id TEXT NOT NULL,
                    track_id TEXT,
                    object_type TEXT NOT NULL,
                    color TEXT,
                    vehicle_type TEXT,
                    identifier TEXT,
                    description TEXT NOT NULL,
                    confidence REAL NOT NULL DEFAULT 0.85,
                    match_type TEXT NOT NULL DEFAULT 'confirmed',
                    FOREIGN KEY (frame_id) REFERENCES frames(frame_id) ON DELETE CASCADE,
                    FOREIGN KEY (track_id) REFERENCES object_tracks(track_id) ON DELETE SET NULL
                );

                CREATE TABLE IF NOT EXISTS events (
                    event_id TEXT PRIMARY KEY,
                    frame_id TEXT NOT NULL,
                    telemetry_id TEXT,
                    track_id TEXT NOT NULL,
                    group_id TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    object_type TEXT NOT NULL,
                    object_description TEXT NOT NULL,
                    location TEXT NOT NULL,
                    activity TEXT NOT NULL,
                    event_category TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    uncertainty_note TEXT,
                    is_suspicious INTEGER NOT NULL DEFAULT 0,
                    match_type TEXT NOT NULL DEFAULT 'confirmed',
                    FOREIGN KEY (frame_id) REFERENCES frames(frame_id) ON DELETE CASCADE,
                    FOREIGN KEY (telemetry_id) REFERENCES telemetry(telemetry_id) ON DELETE SET NULL,
                    FOREIGN KEY (track_id) REFERENCES object_tracks(track_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS alerts (
                    alert_id TEXT PRIMARY KEY,
                    event_id TEXT,
                    frame_id TEXT,
                    telemetry_id TEXT,
                    timestamp TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    location TEXT NOT NULL,
                    description TEXT NOT NULL,
                    triggering_rule TEXT NOT NULL,
                    recommended_action TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'OPEN',
                    dedup_key TEXT UNIQUE NOT NULL,
                    FOREIGN KEY (event_id) REFERENCES events(event_id) ON DELETE SET NULL,
                    FOREIGN KEY (frame_id) REFERENCES frames(frame_id) ON DELETE SET NULL,
                    FOREIGN KEY (telemetry_id) REFERENCES telemetry(telemetry_id) ON DELETE SET NULL
                );

                CREATE TABLE IF NOT EXISTS app_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS agent_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    intent TEXT,
                    evidence_count INTEGER DEFAULT 0
                );

                -- Indexes for fast frame-by-frame, temporal, spatial, and object queries
                CREATE INDEX IF NOT EXISTS idx_telemetry_ts ON telemetry(timestamp);
                CREATE INDEX IF NOT EXISTS idx_telemetry_zone ON telemetry(zone);
                CREATE INDEX IF NOT EXISTS idx_frames_ts ON frames(timestamp);
                CREATE INDEX IF NOT EXISTS idx_frames_zone ON frames(zone);
                CREATE INDEX IF NOT EXISTS idx_frames_category ON frames(event_category);
                CREATE INDEX IF NOT EXISTS idx_detections_frame ON detected_objects(frame_id);
                CREATE INDEX IF NOT EXISTS idx_detections_type ON detected_objects(object_type);
                CREATE INDEX IF NOT EXISTS idx_tracks_label ON object_tracks(canonical_label);
                CREATE INDEX IF NOT EXISTS idx_events_ts ON events(timestamp);
                CREATE INDEX IF NOT EXISTS idx_events_loc ON events(location);
                CREATE INDEX IF NOT EXISTS idx_events_type ON events(object_type);
                CREATE INDEX IF NOT EXISTS idx_events_track ON events(track_id);
                CREATE INDEX IF NOT EXISTS idx_events_group ON events(group_id);
                CREATE INDEX IF NOT EXISTS idx_events_suspicious ON events(is_suspicious);
                CREATE INDEX IF NOT EXISTS idx_alerts_ts ON alerts(timestamp);
                CREATE INDEX IF NOT EXISTS idx_alerts_severity ON alerts(severity);
                CREATE INDEX IF NOT EXISTS idx_alerts_status ON alerts(status);
                """
            )

    def reset_all_data(self) -> None:
        """Clear operational tables while preserving schema."""
        with self.connect() as conn:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.executescript(
                """
                DELETE FROM alerts;
                DELETE FROM events;
                DELETE FROM detected_objects;
                DELETE FROM object_tracks;
                DELETE FROM frames;
                DELETE FROM telemetry;
                DELETE FROM agent_history;
                """
            )

    # ------------------------------------------------------------------
    # Settings persistence
    # ------------------------------------------------------------------
    def save_alert_config(self, config: AlertConfig) -> None:
        """Persist alert thresholds to SQLite."""
        payload = {
            "loitering_threshold_seconds": str(config.loitering_threshold_seconds),
            "night_start_hour": str(config.night_start_hour),
            "night_end_hour": str(config.night_end_hour),
            "repeated_entry_threshold": str(config.repeated_entry_threshold),
            "low_battery_threshold": str(config.low_battery_threshold),
        }
        with self.connect() as conn:
            for key, value in payload.items():
                conn.execute(
                    """
                    INSERT INTO app_settings (key, value)
                    VALUES (?, ?)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value
                    """,
                    (key, value),
                )

    def load_alert_config(self, default: Optional[AlertConfig] = None) -> AlertConfig:
        """Load persisted alert thresholds or return defaults."""
        cfg = default or AlertConfig()
        with self.connect() as conn:
            rows = conn.execute("SELECT key, value FROM app_settings").fetchall()
        data = {r["key"]: r["value"] for r in rows}
        return AlertConfig(
            loitering_threshold_seconds=int(
                data.get("loitering_threshold_seconds", cfg.loitering_threshold_seconds)
            ),
            night_start_hour=int(data.get("night_start_hour", cfg.night_start_hour)),
            night_end_hour=int(data.get("night_end_hour", cfg.night_end_hour)),
            repeated_entry_threshold=int(
                data.get("repeated_entry_threshold", cfg.repeated_entry_threshold)
            ),
            low_battery_threshold=float(
                data.get("low_battery_threshold", cfg.low_battery_threshold)
            ),
        )

    # ------------------------------------------------------------------
    # Insert & Upsert operations
    # ------------------------------------------------------------------
    def insert_telemetry(self, record: TelemetryRecord) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO telemetry (
                    telemetry_id, drone_id, timestamp, latitude, longitude,
                    altitude, speed, battery_pct, zone, flight_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.telemetry_id,
                    record.drone_id,
                    record.timestamp,
                    record.latitude,
                    record.longitude,
                    record.altitude,
                    record.speed,
                    record.battery_pct,
                    record.zone,
                    record.flight_status,
                ),
            )

    def insert_frame(self, frame: FrameRecord) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO frames (
                    frame_id, telemetry_id, timestamp, zone, source_mode,
                    description, raw_vlm_caption, detected_objects_json,
                    event_category, image_path, confidence, uncertainty_note
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    frame.frame_id,
                    frame.telemetry_id,
                    frame.timestamp,
                    frame.zone,
                    frame.source_mode,
                    frame.description,
                    frame.raw_vlm_caption,
                    json.dumps(frame.detected_objects),
                    frame.event_category,
                    frame.image_path,
                    frame.confidence,
                    frame.uncertainty_note,
                ),
            )

    def upsert_object_track(self, track: ObjectTrack) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO object_tracks (
                    track_id, canonical_label, object_type, color, vehicle_type,
                    identifier, first_seen, last_seen, total_observations,
                    entry_count, exit_count, current_state, last_zone, match_type
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(track_id) DO UPDATE SET
                    last_seen = excluded.last_seen,
                    total_observations = excluded.total_observations,
                    entry_count = excluded.entry_count,
                    exit_count = excluded.exit_count,
                    current_state = excluded.current_state,
                    last_zone = excluded.last_zone,
                    match_type = excluded.match_type
                """,
                (
                    track.track_id,
                    track.canonical_label,
                    track.object_type,
                    track.color,
                    track.vehicle_type,
                    track.identifier,
                    track.first_seen,
                    track.last_seen,
                    track.total_observations,
                    track.entry_count,
                    track.exit_count,
                    track.current_state,
                    track.last_zone,
                    track.match_type,
                ),
            )

    def insert_detected_object(
        self,
        detection_id: str,
        frame_id: str,
        track_id: Optional[str],
        object_type: str,
        color: Optional[str],
        vehicle_type: Optional[str],
        identifier: Optional[str],
        description: str,
        confidence: float,
        match_type: str = "confirmed",
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO detected_objects (
                    detection_id, frame_id, track_id, object_type, color,
                    vehicle_type, identifier, description, confidence, match_type
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    detection_id,
                    frame_id,
                    track_id,
                    object_type,
                    color,
                    vehicle_type,
                    identifier,
                    description,
                    confidence,
                    match_type,
                ),
            )

    def insert_event(self, event: StructuredEvent) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO events (
                    event_id, frame_id, telemetry_id, track_id, group_id,
                    timestamp, object_type, object_description, location,
                    activity, event_category, confidence, uncertainty_note,
                    is_suspicious, match_type
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.event_id,
                    event.frame_id,
                    event.telemetry_id,
                    event.track_id,
                    event.group_id,
                    event.timestamp,
                    event.object_type,
                    event.object_description,
                    event.location,
                    event.activity,
                    event.event_category,
                    event.confidence,
                    event.uncertainty_note,
                    1 if event.is_suspicious else 0,
                    event.match_type,
                ),
            )

    def insert_alert(self, alert: SecurityAlert) -> bool:
        """Insert alert if dedup_key is unique. Returns True if inserted, False if deduplicated."""
        with self.connect() as conn:
            cursor = conn.execute(
                """
                INSERT OR IGNORE INTO alerts (
                    alert_id, event_id, frame_id, telemetry_id, timestamp,
                    severity, location, description, triggering_rule,
                    recommended_action, status, dedup_key
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    alert.alert_id,
                    alert.event_id,
                    alert.frame_id,
                    alert.telemetry_id,
                    alert.timestamp,
                    alert.severity,
                    alert.location,
                    alert.description,
                    alert.triggering_rule,
                    alert.recommended_action,
                    alert.status,
                    alert.dedup_key,
                ),
            )
            return cursor.rowcount > 0

    def update_alert_status(self, alert_id: str, status: str) -> None:
        """Update status of a security alert (OPEN, ACKNOWLEDGED, RESOLVED)."""
        valid = {"OPEN", "ACKNOWLEDGED", "RESOLVED"}
        if status not in valid:
            raise ValueError(f"Invalid alert status '{status}'. Expected one of {valid}.")
        with self.connect() as conn:
            conn.execute(
                "UPDATE alerts SET status = ? WHERE alert_id = ?",
                (status, alert_id),
            )

    def log_agent_message(
        self,
        session_id: str,
        timestamp: str,
        role: str,
        content: str,
        intent: Optional[str] = None,
        evidence_count: int = 0,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO agent_history (session_id, timestamp, role, content, intent, evidence_count)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (session_id, timestamp, role, content, intent, evidence_count),
            )

    # ------------------------------------------------------------------
    # Historical & Indexed Queries
    # ------------------------------------------------------------------
    def get_telemetry(
        self,
        zone: Optional[str] = None,
        start_ts: Optional[str] = None,
        end_ts: Optional[str] = None,
        limit: int = 500,
    ) -> List[Dict[str, Any]]:
        query = "SELECT * FROM telemetry WHERE 1=1"
        params: List[Any] = []
        if zone and zone != "All":
            query += " AND zone = ?"
            params.append(zone)
        if start_ts:
            query += " AND timestamp >= ?"
            params.append(start_ts)
        if end_ts:
            query += " AND timestamp <= ?"
            params.append(end_ts)
        query += " ORDER BY timestamp ASC LIMIT ?"
        params.append(limit)
        with self.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]

    def query_frames(
        self,
        object_query: Optional[str] = None,
        zone: Optional[str] = None,
        category: Optional[str] = None,
        source_mode: Optional[str] = None,
        start_ts: Optional[str] = None,
        end_ts: Optional[str] = None,
        limit: int = 500,
    ) -> List[Dict[str, Any]]:
        """Query indexed frames by object text, zone, category, source mode, or timestamp range."""
        query = """
            SELECT f.*, t.battery_pct, t.altitude, t.speed, t.flight_status, t.drone_id
            FROM frames f
            LEFT JOIN telemetry t ON f.telemetry_id = t.telemetry_id
            WHERE 1=1
        """
        params: List[Any] = []
        if object_query:
            like = f"%{object_query.strip()}%"
            query += " AND (LOWER(f.description) LIKE LOWER(?) OR LOWER(f.detected_objects_json) LIKE LOWER(?))"
            params.extend([like, like])
        if zone and zone != "All":
            query += " AND f.zone = ?"
            params.append(zone)
        if category and category != "All":
            query += " AND f.event_category = ?"
            params.append(category)
        if source_mode and source_mode != "All":
            query += " AND f.source_mode = ?"
            params.append(source_mode)
        if start_ts:
            query += " AND f.timestamp >= ?"
            params.append(start_ts)
        if end_ts:
            query += " AND f.timestamp <= ?"
            params.append(end_ts)
        query += " ORDER BY f.timestamp ASC LIMIT ?"
        params.append(limit)

        with self.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        results: List[Dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            try:
                item["detected_objects"] = json.loads(item.get("detected_objects_json") or "[]")
            except json.JSONDecodeError:
                item["detected_objects"] = []
            results.append(item)
        return results

    def search_events(
        self,
        object_query: Optional[str] = None,
        object_type: Optional[str] = None,
        location: Optional[str] = None,
        activity: Optional[str] = None,
        category: Optional[str] = None,
        track_id: Optional[str] = None,
        start_ts: Optional[str] = None,
        end_ts: Optional[str] = None,
        suspicious_only: bool = False,
        date_prefix: Optional[str] = None,
        limit: int = 500,
    ) -> List[Dict[str, Any]]:
        """Query structured events with rich filtering."""
        query = """
            SELECT e.*, f.image_path, f.source_mode, f.description AS frame_description
            FROM events e
            LEFT JOIN frames f ON e.frame_id = f.frame_id
            WHERE 1=1
        """
        params: List[Any] = []
        if object_query:
            like = f"%{object_query.strip()}%"
            query += " AND (LOWER(e.object_description) LIKE LOWER(?) OR LOWER(f.description) LIKE LOWER(?))"
            params.extend([like, like])
        if object_type and object_type != "All":
            query += " AND LOWER(e.object_type) = LOWER(?)"
            params.append(object_type)
        if location and location != "All":
            query += " AND LOWER(e.location) LIKE LOWER(?)"
            params.append(f"%{location.strip()}%")
        if activity and activity != "All":
            query += " AND LOWER(e.activity) LIKE LOWER(?)"
            params.append(f"%{activity.strip()}%")
        if category and category != "All":
            query += " AND e.event_category = ?"
            params.append(category)
        if track_id:
            query += " AND e.track_id = ?"
            params.append(track_id)
        if start_ts:
            query += " AND e.timestamp >= ?"
            params.append(start_ts)
        if end_ts:
            query += " AND e.timestamp <= ?"
            params.append(end_ts)
        if date_prefix:
            query += " AND e.timestamp LIKE ?"
            params.append(f"{date_prefix}%")
        if suspicious_only:
            query += " AND e.is_suspicious = 1"

        query += " ORDER BY e.timestamp ASC LIMIT ?"
        params.append(limit)
        with self.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]

    def get_object_tracks(
        self,
        object_type: Optional[str] = None,
        label_query: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        query = "SELECT * FROM object_tracks WHERE 1=1"
        params: List[Any] = []
        if object_type and object_type != "All":
            query += " AND LOWER(object_type) = LOWER(?)"
            params.append(object_type)
        if label_query:
            query += " AND LOWER(canonical_label) LIKE LOWER(?)"
            params.append(f"%{label_query.strip()}%")
        query += " ORDER BY last_seen DESC"
        with self.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]

    def get_track_by_id(self, track_id: str) -> Optional[Dict[str, Any]]:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM object_tracks WHERE track_id = ?", (track_id,)
            ).fetchone()
        return dict(row) if row else None

    def query_alerts(
        self,
        severity: Optional[str] = None,
        min_severity: Optional[str] = None,
        status: Optional[str] = None,
        location: Optional[str] = None,
        limit: int = 500,
    ) -> List[Dict[str, Any]]:
        query = "SELECT * FROM alerts WHERE 1=1"
        params: List[Any] = []
        if severity and severity != "All":
            query += " AND UPPER(severity) = UPPER(?)"
            params.append(severity)
        if min_severity == "HIGH":
            query += " AND UPPER(severity) IN ('HIGH', 'CRITICAL')"
        if status and status != "All":
            query += " AND UPPER(status) = UPPER(?)"
            params.append(status)
        if location and location != "All":
            query += " AND LOWER(location) LIKE LOWER(?)"
            params.append(f"%{location.strip()}%")
        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)
        with self.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]

    def get_summary_metrics(self) -> Dict[str, Any]:
        """Compute global KPI metrics directly from SQLite."""
        with self.connect() as conn:
            frames_cnt = conn.execute("SELECT COUNT(*) FROM frames").fetchone()[0]
            events_cnt = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
            tracks_cnt = conn.execute(
                "SELECT COUNT(*) FROM object_tracks WHERE track_id != 'TRK-SYSTEM'"
            ).fetchone()[0]
            alerts_cnt = conn.execute("SELECT COUNT(*) FROM alerts").fetchone()[0]
            open_alerts_cnt = conn.execute(
                "SELECT COUNT(*) FROM alerts WHERE status = 'OPEN'"
            ).fetchone()[0]
            high_alerts_cnt = conn.execute(
                "SELECT COUNT(*) FROM alerts WHERE severity IN ('HIGH', 'CRITICAL')"
            ).fetchone()[0]
            suspicious_cnt = conn.execute(
                "SELECT COUNT(*) FROM events WHERE is_suspicious = 1"
            ).fetchone()[0]
            telemetry_cnt = conn.execute("SELECT COUNT(*) FROM telemetry").fetchone()[0]
            latest_telemetry = conn.execute(
                "SELECT * FROM telemetry ORDER BY timestamp DESC LIMIT 1"
            ).fetchone()
            zone_counts = conn.execute(
                """
                SELECT location AS zone, COUNT(*) AS event_count
                FROM events
                GROUP BY location
                ORDER BY event_count DESC
                """
            ).fetchall()
            time_bounds = conn.execute(
                "SELECT MIN(timestamp) AS start_ts, MAX(timestamp) AS end_ts FROM frames"
            ).fetchone()

        return {
            "total_frames": frames_cnt,
            "total_events": events_cnt,
            "unique_tracks": tracks_cnt,
            "total_alerts": alerts_cnt,
            "open_alerts": open_alerts_cnt,
            "high_priority_alerts": high_alerts_cnt,
            "suspicious_events": suspicious_cnt,
            "total_telemetry": telemetry_cnt,
            "latest_telemetry": dict(latest_telemetry) if latest_telemetry else None,
            "zone_activity": [dict(r) for r in zone_counts],
            "monitoring_start": time_bounds["start_ts"] if time_bounds else None,
            "monitoring_end": time_bounds["end_ts"] if time_bounds else None,
        }
