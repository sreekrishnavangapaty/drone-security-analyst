"""Configurable rule-based Security Alert Engine with deduplication."""

from __future__ import annotations

import uuid
from typing import List, Optional

from config.settings import AlertConfig
from src.context.context_manager import ContextManager
from src.database.db_manager import DatabaseManager
from src.models.schemas import SecurityAlert, StructuredEvent, TelemetryRecord


class SecurityAlertEngine:
    """Evaluates telemetry and contextualized events against deterministic security rules."""

    def __init__(
        self,
        db: DatabaseManager,
        context_manager: ContextManager,
        config: Optional[AlertConfig] = None,
    ) -> None:
        self.db = db
        self.context_manager = context_manager
        self.config = config or db.load_alert_config()

    def reload_config(self, config: AlertConfig) -> None:
        """Update active rule thresholds."""
        self.config = config

    def evaluate_telemetry(self, telemetry: TelemetryRecord) -> List[SecurityAlert]:
        """Evaluate drone operational telemetry rules (Rule E: Low Battery)."""
        generated: List[SecurityAlert] = []
        if telemetry.battery_pct < self.config.low_battery_threshold:
            severity = "HIGH" if telemetry.battery_pct < 15.0 else "MEDIUM"
            day_bucket = telemetry.timestamp[:13]  # hourly dedup window
            dedup_key = f"LOW_BATTERY:{telemetry.drone_id}:{day_bucket}"
            alert = SecurityAlert(
                alert_id=f"ALT-{uuid.uuid4().hex[:8].upper()}",
                event_id=None,
                frame_id=None,
                telemetry_id=telemetry.telemetry_id,
                timestamp=telemetry.timestamp,
                severity=severity,
                location=telemetry.zone,
                description=(
                    f"Low drone battery warning on {telemetry.drone_id}: "
                    f"{telemetry.battery_pct:.1f}% remaining (threshold {self.config.low_battery_threshold:.0f}%)."
                ),
                triggering_rule="LOW_DRONE_BATTERY",
                recommended_action="Initiate Return-to-Dock (RTL) and schedule battery swap/charge.",
                status="OPEN",
                dedup_key=dedup_key,
            )
            if self.db.insert_alert(alert):
                generated.append(alert)
        return generated

    def evaluate_events(
        self,
        events: List[StructuredEvent],
        telemetry: Optional[TelemetryRecord] = None,
    ) -> List[SecurityAlert]:
        """Evaluate security rules A–D across newly extracted events."""
        generated: List[SecurityAlert] = []
        if telemetry is not None:
            generated.extend(self.evaluate_telemetry(telemetry))

        for event in events:
            if event.object_type == "system":
                continue

            # Rule D: Restricted-zone intrusion (highest priority)
            if event.location == "Restricted Zone":
                dedup_key = f"RESTRICTED_INTRUSION:{event.track_id}:{event.group_id}"
                alert = SecurityAlert(
                    alert_id=f"ALT-{uuid.uuid4().hex[:8].upper()}",
                    event_id=event.event_id,
                    frame_id=event.frame_id,
                    telemetry_id=event.telemetry_id,
                    timestamp=event.timestamp,
                    severity="CRITICAL",
                    location=event.location,
                    description=(
                        f"Restricted-zone intrusion: {event.object_description} "
                        f"({event.activity}) inside Restricted Zone."
                    ),
                    triggering_rule="RESTRICTED_ZONE_INTRUSION",
                    recommended_action=(
                        "Dispatch on-site security immediately, lock perimeter gates, "
                        "and maintain drone spotlight/optical tracking."
                    ),
                    status="OPEN",
                    dedup_key=dedup_key,
                )
                if self.db.insert_alert(alert):
                    generated.append(alert)

            # Rule B: Midnight activity near Main Gate
            if (
                event.object_type == "person"
                and event.location == "Main Gate"
                and self._is_within_night_hours(event.timestamp)
            ):
                day = event.timestamp.split(" ")[0]
                dedup_key = f"MIDNIGHT_GATE:{event.track_id}:{day}"
                alert = SecurityAlert(
                    alert_id=f"ALT-{uuid.uuid4().hex[:8].upper()}",
                    event_id=event.event_id,
                    frame_id=event.frame_id,
                    telemetry_id=event.telemetry_id,
                    timestamp=event.timestamp,
                    severity="HIGH",
                    location=event.location,
                    description=(
                        f"After-midnight person activity detected at Main Gate "
                        f"({event.timestamp[11:16]})."
                    ),
                    triggering_rule="MIDNIGHT_ACTIVITY",
                    recommended_action=(
                        "Verify visitor authorization via gate intercom/CCTV and "
                        "continue drone hover observation."
                    ),
                    status="OPEN",
                    dedup_key=dedup_key,
                )
                if self.db.insert_alert(alert):
                    generated.append(alert)

            # Rule A: Person loitering exceeding configurable dwell threshold
            if event.object_type == "person":
                dwell_sec = self.context_manager.get_track_dwell_seconds(
                    event.track_id, event.location
                )
                threshold = self.config.loitering_threshold_seconds
                is_dwell_loitering = dwell_sec >= threshold and threshold > 0
                is_zero_threshold_loitering = (
                    threshold == 0 and event.activity == "loitering"
                )
                if is_dwell_loitering or is_zero_threshold_loitering:
                    day = event.timestamp.split(" ")[0]
                    dedup_key = f"LOITERING:{event.track_id}:{event.location}:{day}"
                    dwell_min = dwell_sec / 60.0
                    alert = SecurityAlert(
                        alert_id=f"ALT-{uuid.uuid4().hex[:8].upper()}",
                        event_id=event.event_id,
                        frame_id=event.frame_id,
                        telemetry_id=event.telemetry_id,
                        timestamp=event.timestamp,
                        severity="HIGH",
                        location=event.location,
                        description=(
                            f"Person loitering at {event.location} for "
                            f"{dwell_min:.1f} min (threshold {threshold/60.0:.1f} min)."
                        ),
                        triggering_rule="PERSON_LOITERING",
                        recommended_action=(
                            "Alert guard desk to challenge individual and inspect "
                            "perimeter access logs."
                        ),
                        status="OPEN",
                        dedup_key=dedup_key,
                    )
                    if self.db.insert_alert(alert):
                        generated.append(alert)

            # Rule C: Repeated confirmed vehicle entry
            if event.object_type == "vehicle" and event.activity == "entering":
                track = self.db.get_track_by_id(event.track_id)
                if (
                    track
                    and track["match_type"] == "confirmed"
                    and track["entry_count"] >= self.config.repeated_entry_threshold
                ):
                    dedup_key = (
                        f"REPEATED_ENTRY:{event.track_id}:count_{track['entry_count']}"
                    )
                    alert = SecurityAlert(
                        alert_id=f"ALT-{uuid.uuid4().hex[:8].upper()}",
                        event_id=event.event_id,
                        frame_id=event.frame_id,
                        telemetry_id=event.telemetry_id,
                        timestamp=event.timestamp,
                        severity="MEDIUM",
                        location=event.location,
                        description=(
                            f"Repeated confirmed vehicle entry: {track['canonical_label']} "
                            f"entered {track['entry_count']} times (threshold "
                            f"{self.config.repeated_entry_threshold})."
                        ),
                        triggering_rule="REPEATED_VEHICLE_ENTRY",
                        recommended_action=(
                            "Cross-check vehicle credentials/delivery schedule and "
                            "review prior visit frames."
                        ),
                        status="OPEN",
                        dedup_key=dedup_key,
                    )
                    if self.db.insert_alert(alert):
                        generated.append(alert)

        return generated

    def _is_within_night_hours(self, timestamp: str) -> bool:
        try:
            hour = int(timestamp.split(" ")[1].split(":")[0])
        except Exception:
            return False
        start = self.config.night_start_hour
        end = self.config.night_end_hour
        if start <= end:
            return start <= hour < end
        return hour >= start or hour < end
