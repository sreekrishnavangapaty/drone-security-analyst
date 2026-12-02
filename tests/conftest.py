"""Shared pytest fixtures using isolated temporary SQLite databases."""

from __future__ import annotations

from pathlib import Path

import pytest

from config.settings import AlertConfig, AppSettings
from src.pipeline import DroneSecurityPipeline


@pytest.fixture()
def temp_settings(tmp_path: Path) -> AppSettings:
    settings = AppSettings(
        db_path=tmp_path / "test_drone.db",
        sample_frames_dir=tmp_path / "sample_frames",
        uploads_dir=tmp_path / "uploads",
        vlm_mode="heuristic",
        allow_hf_download=False,
        alert_config=AlertConfig(
            loitering_threshold_seconds=300,
            night_start_hour=0,
            night_end_hour=5,
            repeated_entry_threshold=2,
            low_battery_threshold=20.0,
        ),
    )
    settings.ensure_directories()
    return settings


@pytest.fixture()
def pipeline(temp_settings: AppSettings) -> DroneSecurityPipeline:
    return DroneSecurityPipeline(temp_settings)


@pytest.fixture()
def seeded_pipeline(pipeline: DroneSecurityPipeline) -> DroneSecurityPipeline:
    pipeline.run_simulated_demo(base_date="2026-12-03", reset_existing=True, render_images=False)
    return pipeline
