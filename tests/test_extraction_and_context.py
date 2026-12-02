"""Tests for object/event extraction and cross-frame context management."""

from __future__ import annotations

from src.models.schemas import FrameRecord
from src.pipeline import DroneSecurityPipeline


def test_vehicle_correctly_identified_in_simulated_data(
    seeded_pipeline: DroneSecurityPipeline,
) -> None:
    tracks = seeded_pipeline.db.get_object_tracks(label_query="blue ford f150")
    assert len(tracks) == 1
    track = tracks[0]
    assert track["object_type"] == "vehicle"
    assert track["color"] == "blue"
    assert "f150" in (track["vehicle_type"] or "").lower()
    assert track["identifier"] is None  # No license plate fabricated


def test_multiple_observations_no_duplicate_entries(
    pipeline: DroneSecurityPipeline,
) -> None:
    frames = [
        FrameRecord("FRM-V1-1", None, "2026-12-03 08:15:00", "Main Gate", "simulated", "A blue Ford F150 enters through the main gate."),
        FrameRecord("FRM-V1-2", None, "2026-12-03 08:17:00", "Parking Area", "simulated", "The blue Ford F150 is seen moving near the parking area."),
        FrameRecord("FRM-V1-3", None, "2026-12-03 08:19:00", "Garage", "simulated", "The blue Ford F150 arrives near the garage."),
    ]
    for f in frames:
        pipeline.process_frame_with_telemetry(f)

    tracks = pipeline.db.get_object_tracks(label_query="blue ford f150")
    assert len(tracks) == 1
    assert tracks[0]["total_observations"] == 3
    assert tracks[0]["entry_count"] == 1
    events = pipeline.db.search_events(track_id=tracks[0]["track_id"])
    assert len({e["group_id"] for e in events}) == 1


def test_repeated_confirmed_entries_counted_correctly(
    seeded_pipeline: DroneSecurityPipeline,
) -> None:
    tracks = seeded_pipeline.db.get_object_tracks(label_query="blue ford f150")
    assert len(tracks) == 1
    t = tracks[0]
    assert t["match_type"] == "confirmed"
    assert t["entry_count"] == 2
    assert t["exit_count"] == 1
    assert t["total_observations"] == 6


def test_real_footage_distinguishes_possible_visual_match(
    pipeline: DroneSecurityPipeline,
) -> None:
    f1 = FrameRecord(
        frame_id="FRM-REAL-1",
        telemetry_id=None,
        timestamp="2026-12-03 10:00:00",
        zone="Main Gate",
        source_mode="vlm_transformers",
        description="A blue pickup truck entering the gate.",
        confidence=0.80,
    )
    f2 = FrameRecord(
        frame_id="FRM-REAL-2",
        telemetry_id=None,
        timestamp="2026-12-03 10:05:00",
        zone="Parking Area",
        source_mode="vlm_transformers",
        description="A blue truck moving near the parking area.",
        confidence=0.78,
    )
    pipeline.process_frame_with_telemetry(f1)
    pipeline.process_frame_with_telemetry(f2)

    tracks = pipeline.db.get_object_tracks(object_type="vehicle")
    assert len(tracks) == 1
    assert tracks[0]["match_type"] == "possible_match"
    assert tracks[0]["total_observations"] == 2
