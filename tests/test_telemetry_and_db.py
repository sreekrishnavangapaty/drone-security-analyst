"""Tests for telemetry simulation, frame indexing, SQL queries, and DB persistence."""

from __future__ import annotations

from config.settings import MONITORING_ZONES, AppSettings
from src.models.schemas import FrameRecord
from src.pipeline import DroneSecurityPipeline


def test_telemetry_covers_all_monitoring_zones(pipeline: DroneSecurityPipeline) -> None:
    cycle = pipeline.telemetry_sim.generate_patrol_cycle()
    recorded_zones = {t.zone for t in cycle}
    for zone in MONITORING_ZONES:
        assert zone in recorded_zones


def test_frame_successfully_stored(pipeline: DroneSecurityPipeline) -> None:
    tel = pipeline.telemetry_sim.create_telemetry_point(
        timestamp="2026-12-03 09:00:00",
        zone="Main Gate",
        battery_pct=91.0,
    )
    frame = FrameRecord(
        frame_id="FRM-TEST-01",
        telemetry_id=tel.telemetry_id,
        timestamp="2026-12-03 09:00:00",
        zone="Main Gate",
        source_mode="simulated",
        description="A blue Ford F150 enters through the main gate.",
    )
    pipeline.process_frame_with_telemetry(frame, tel)

    stored = pipeline.db.query_frames(object_query="Ford F150")
    assert len(stored) == 1
    assert stored[0]["frame_id"] == "FRM-TEST-01"
    assert stored[0]["telemetry_id"] == tel.telemetry_id


def test_search_by_object(seeded_pipeline: DroneSecurityPipeline) -> None:
    truck_frames = seeded_pipeline.db.query_frames(object_query="Ford F150")
    assert len(truck_frames) == 6
    van_events = seeded_pipeline.db.search_events(object_query="van")
    assert len(van_events) == 1
    assert "white delivery van" in van_events[0]["object_description"].lower()


def test_search_by_timestamp(seeded_pipeline: DroneSecurityPipeline) -> None:
    morning_frames = seeded_pipeline.db.query_frames(
        start_ts="2026-12-03 08:00:00",
        end_ts="2026-12-03 09:00:00",
    )
    assert len(morning_frames) == 4
    assert all("08:" in f["timestamp"] for f in morning_frames)


def test_historical_event_retrieval(seeded_pipeline: DroneSecurityPipeline) -> None:
    gate_events = seeded_pipeline.db.search_events(location="Main Gate")
    assert len(gate_events) == 5
    suspicious_events = seeded_pipeline.db.search_events(suspicious_only=True)
    assert len(suspicious_events) >= 3


def test_database_persistence_across_restarts(temp_settings: AppSettings) -> None:
    first_instance = DroneSecurityPipeline(temp_settings)
    first_instance.run_simulated_demo(base_date="2026-12-03", reset_existing=True, render_images=False)
    first_metrics = first_instance.db.get_summary_metrics()

    # Re-instantiate pipeline pointing to the same SQLite file
    restarted_instance = DroneSecurityPipeline(temp_settings)
    restarted_metrics = restarted_instance.db.get_summary_metrics()

    assert restarted_metrics["total_frames"] == first_metrics["total_frames"] == 12
    assert restarted_metrics["total_events"] == first_metrics["total_events"] == 12
    assert restarted_metrics["total_alerts"] == first_metrics["total_alerts"] == 5


def test_indexing_scalability_benchmark(pipeline: DroneSecurityPipeline) -> None:
    bench = pipeline.run_indexing_benchmark(num_frames=200)
    assert bench["num_frames"] == 200
    assert bench["object_hits"] == 80
    assert bench["time_hits"] > 0
    assert bench["object_query_ms"] >= 0.0
