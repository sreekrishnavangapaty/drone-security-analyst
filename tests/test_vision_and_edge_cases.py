"""Tests for OpenCV video extraction, VLM honest fallback, and invalid input handling."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from src.agent.analyst_agent import SecurityAnalystAgent
from src.pipeline import DroneSecurityPipeline


def test_opencv_video_extraction_and_honest_vlm_fallback(
    pipeline: DroneSecurityPipeline, tmp_path: Path
) -> None:
    clip_path = tmp_path / "patrol.mp4"
    pipeline.frame_processor.create_sample_patrol_video(clip_path)

    res = pipeline.ingest_uploaded_video(
        video_path=clip_path,
        zone="Parking Area",
        sample_interval_seconds=1.0,
        max_frames=3,
    )
    assert res["frames_count"] == 3
    for frame in res["frames"]:
        # In heuristic mode, never fabricates a simulated tag or unverified license plate
        assert frame.source_mode == "cv_heuristic"
        assert Path(frame.image_path).exists()


def test_image_upload_cv_heuristic_analysis(
    pipeline: DroneSecurityPipeline, tmp_path: Path
) -> None:
    img_path = tmp_path / "night_test.png"
    Image.new("RGB", (320, 240), color=(15, 20, 30)).save(img_path)

    res = pipeline.ingest_uploaded_image(
        image_bytes=img_path.read_bytes(),
        filename="night_test.png",
        zone="Main Gate",
        timestamp="2026-12-03 14:00:00",
    )
    assert res["frame"].source_mode == "cv_heuristic"
    assert "night / low-light" in res["frame"].description


def test_invalid_inputs_handled(
    pipeline: DroneSecurityPipeline, tmp_path: Path
) -> None:
    agent = SecurityAnalystAgent(pipeline.db)
    empty_resp = agent.ask("   ")
    assert empty_resp.intent == "empty_input"

    with pytest.raises(FileNotFoundError):
        pipeline.frame_processor.process_uploaded_video(
            video_path=tmp_path / "does_not_exist.mp4",
            zone="Main Gate",
        )

    bad_video = tmp_path / "corrupt.mp4"
    bad_video.write_bytes(b"not a real video")
    with pytest.raises(ValueError):
        pipeline.frame_processor.process_uploaded_video(
            video_path=bad_video,
            zone="Main Gate",
        )

    with pytest.raises(ValueError):
        pipeline.db.update_alert_status("ALT-1", "INVALID_STATUS")
