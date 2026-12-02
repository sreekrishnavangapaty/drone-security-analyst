"""Tests for Security Alert Engine rules, deduplication, and status workflow."""

from __future__ import annotations

from src.models.schemas import FrameRecord
from src.pipeline import DroneSecurityPipeline


def test_loitering_alert_generated(seeded_pipeline: DroneSecurityPipeline) -> None:
    alerts = seeded_pipeline.db.query_alerts()
    loitering = [a for a in alerts if a["triggering_rule"] == "PERSON_LOITERING"]
    assert len(loitering) == 1
    assert loitering[0]["location"] == "Main Gate"
    assert loitering[0]["severity"] == "HIGH"


def test_midnight_alert_generated(seeded_pipeline: DroneSecurityPipeline) -> None:
    alerts = seeded_pipeline.db.query_alerts()
    midnight = [a for a in alerts if a["triggering_rule"] == "MIDNIGHT_ACTIVITY"]
    assert len(midnight) == 1
    assert midnight[0]["location"] == "Main Gate"


def test_restricted_zone_alert_generated(seeded_pipeline: DroneSecurityPipeline) -> None:
    alerts = seeded_pipeline.db.query_alerts()
    restricted = [a for a in alerts if a["triggering_rule"] == "RESTRICTED_ZONE_INTRUSION"]
    assert len(restricted) == 1
    assert restricted[0]["severity"] == "CRITICAL"
    assert restricted[0]["location"] == "Restricted Zone"


def test_low_battery_alert_generated(seeded_pipeline: DroneSecurityPipeline) -> None:
    alerts = seeded_pipeline.db.query_alerts()
    battery = [a for a in alerts if a["triggering_rule"] == "LOW_DRONE_BATTERY"]
    assert len(battery) == 1
    assert battery[0]["triggering_rule"] == "LOW_DRONE_BATTERY"


def test_repeated_vehicle_entry_alert_and_deduplication(
    pipeline: DroneSecurityPipeline,
) -> None:
    frames = [
        FrameRecord("FRM-R1", None, "2026-12-03 08:00:00", "Main Gate", "simulated", "A blue Ford F150 enters through the main gate."),
        FrameRecord("FRM-R2", None, "2026-12-03 08:10:00", "Main Gate", "simulated", "The blue Ford F150 exits through the main gate."),
        FrameRecord("FRM-R3", None, "2026-12-03 11:00:00", "Main Gate", "simulated", "The blue Ford F150 enters through the main gate again."),
        # Subsequent frame during same 2nd visit must NOT trigger duplicate repeated-entry alert
        FrameRecord("FRM-R4", None, "2026-12-03 11:02:00", "Garage", "simulated", "The blue Ford F150 spotted at garage."),
    ]
    for f in frames:
        pipeline.process_frame_with_telemetry(f)

    rep_alerts = [
        a for a in pipeline.db.query_alerts()
        if a["triggering_rule"] == "REPEATED_VEHICLE_ENTRY"
    ]
    assert len(rep_alerts) == 1

    # Verify alert status lifecycle
    pipeline.db.update_alert_status(rep_alerts[0]["alert_id"], "RESOLVED")
    updated = pipeline.db.query_alerts(status="RESOLVED")
    assert len(updated) == 1
