"""Seed SQLite database with realistic simulated telemetry, frames, events, and alerts."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.agent.summarizer import VideoSummarizer
from src.pipeline import DroneSecurityPipeline


def main() -> None:
    pipeline = DroneSecurityPipeline()
    summary_stats = pipeline.run_simulated_demo(reset_existing=True, render_images=True)
    sample_video = pipeline.settings.sample_frames_dir / "sample_patrol_clip.mp4"
    pipeline.frame_processor.create_sample_patrol_video(sample_video)

    summarizer = VideoSummarizer(pipeline.db)
    summary = summarizer.generate_summary()

    print("=== Drone Security Analyst Seeding Complete ===")
    print(f"Database: {pipeline.settings.db_path}")
    print(f"Telemetry records : {summary_stats['telemetry_count']}")
    print(f"Indexed frames    : {summary_stats['frames_count']}")
    print(f"Structured events : {summary_stats['events_count']}")
    print(f"Generated alerts  : {summary_stats['alerts_count']}")
    print(f"Sample MP4 clip   : {sample_video}")
    print(f"One-sentence summary: {summary.one_sentence_summary}")


if __name__ == "__main__":
    main()
