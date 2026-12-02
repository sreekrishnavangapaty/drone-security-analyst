"""End-to-end Drone Security Analyst processing pipeline."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import time
from typing import Any, Dict, List, Optional

from config.settings import AlertConfig, AppSettings, get_settings
from src.alerts.alert_engine import SecurityAlertEngine
from src.context.context_manager import ContextManager
from src.database.db_manager import DatabaseManager
from src.extraction.extractor import ObjectEventExtractor
from src.models.schemas import FrameRecord, SecurityAlert, StructuredEvent, TelemetryRecord
from src.telemetry.simulator import DroneTelemetrySimulator
from src.vision.frame_processor import VideoFrameProcessor
from src.vision.vlm_analyzer import VLMAnalyzer


class DroneSecurityPipeline:
    """Coordinates Telemetry -> Video Frame -> VLM -> Extraction -> Context -> DB -> Alerts."""

    def __init__(self, settings: Optional[AppSettings] = None) -> None:
        self.settings = settings or get_settings()
        self.db = DatabaseManager(self.settings.db_path)
        self.alert_config = self.db.load_alert_config(self.settings.alert_config)
        self.telemetry_sim = DroneTelemetrySimulator()
        self.vlm = VLMAnalyzer(
            model_name=self.settings.vlm_model_name,
            mode=self.settings.vlm_mode,
            allow_download=self.settings.allow_hf_download,
        )
        self.frame_processor = VideoFrameProcessor(
            sample_frames_dir=self.settings.sample_frames_dir,
            uploads_dir=self.settings.uploads_dir,
            vlm_analyzer=self.vlm,
        )
        self.extractor = ObjectEventExtractor()
        self.context_manager = ContextManager(self.db)
        self.alert_engine = SecurityAlertEngine(
            db=self.db,
            context_manager=self.context_manager,
            config=self.alert_config,
        )

    def update_alert_config(self, config: AlertConfig) -> None:
        """Persist and apply updated alert thresholds."""
        self.alert_config = config
        self.db.save_alert_config(config)
        self.alert_engine.reload_config(config)

    def process_frame_with_telemetry(
        self,
        frame: FrameRecord,
        telemetry: Optional[TelemetryRecord] = None,
    ) -> Dict[str, Any]:
        """Run a single FrameRecord + optional TelemetryRecord through the full pipeline."""
        if telemetry is not None:
            self.db.insert_telemetry(telemetry)
            frame.telemetry_id = telemetry.telemetry_id

        entities = self.extractor.extract_from_frame(frame)
        self.db.insert_frame(frame)
        events = self.context_manager.process_frame_entities(frame, entities)
        alerts = self.alert_engine.evaluate_events(events, telemetry=telemetry)
        return {
            "frame": frame,
            "telemetry": telemetry,
            "entities": entities,
            "events": events,
            "alerts": alerts,
        }

    def run_simulated_demo(
        self,
        base_date: Optional[str] = None,
        reset_existing: bool = True,
        render_images: bool = True,
    ) -> Dict[str, Any]:
        """Seed and execute the complete 24-hour simulated fixed-property patrol dataset."""
        if reset_existing:
            self.db.reset_all_data()
            self.context_manager = ContextManager(self.db)
            self.alert_engine = SecurityAlertEngine(
                db=self.db,
                context_manager=self.context_manager,
                config=self.alert_config,
            )

        telemetry_list = self.telemetry_sim.generate_demo_telemetry(base_date=base_date)
        tel_map = {t.telemetry_id: t for t in telemetry_list}
        frames = self.frame_processor.generate_simulated_frames(
            telemetry_records=telemetry_list,
            base_date=base_date,
            render_images=render_images,
        )

        all_events: List[StructuredEvent] = []
        all_alerts: List[SecurityAlert] = []
        for frame in frames:
            tel = tel_map.get(frame.telemetry_id or "")
            res = self.process_frame_with_telemetry(frame, tel)
            all_events.extend(res["events"])
            all_alerts.extend(res["alerts"])

        return {
            "telemetry_count": len(telemetry_list),
            "frames_count": len(frames),
            "events_count": len(all_events),
            "alerts_count": len(all_alerts),
            "alerts": all_alerts,
        }

    def ingest_uploaded_image(
        self,
        image_bytes: bytes,
        filename: str,
        zone: str,
        timestamp: Optional[str] = None,
        battery_pct: float = 85.0,
    ) -> Dict[str, Any]:
        """Process a user-uploaded image through VLM/CV, indexing, context, and alerts."""
        ts = timestamp or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        tel = self.telemetry_sim.create_telemetry_point(
            timestamp=ts,
            zone=zone,
            battery_pct=battery_pct,
            altitude=23.0,
            speed=2.1,
            flight_status="HOVER",
        )
        frame = self.frame_processor.process_uploaded_image(
            image_bytes=image_bytes,
            filename=filename,
            zone=zone,
            timestamp=ts,
            telemetry_id=tel.telemetry_id,
        )
        return self.process_frame_with_telemetry(frame, tel)

    def ingest_uploaded_video(
        self,
        video_path: str | Path,
        zone: str,
        start_timestamp: Optional[datetime] = None,
        sample_interval_seconds: float = 2.0,
        max_frames: int = 8,
        battery_pct: float = 82.0,
    ) -> Dict[str, Any]:
        """Extract video frames with OpenCV and ingest each frame into the pipeline."""
        frames = self.frame_processor.process_uploaded_video(
            video_path=video_path,
            zone=zone,
            start_timestamp=start_timestamp,
            sample_interval_seconds=sample_interval_seconds,
            max_frames=max_frames,
        )
        all_events: List[StructuredEvent] = []
        all_alerts: List[SecurityAlert] = []
        for idx, frame in enumerate(frames):
            tel = self.telemetry_sim.create_telemetry_point(
                timestamp=frame.timestamp,
                zone=zone,
                battery_pct=max(10.0, battery_pct - idx * 0.8),
                altitude=24.0,
                speed=3.5,
                flight_status="PATROL",
            )
            res = self.process_frame_with_telemetry(frame, tel)
            all_events.extend(res["events"])
            all_alerts.extend(res["alerts"])

        return {
            "frames": frames,
            "frames_count": len(frames),
            "events_count": len(all_events),
            "alerts_count": len(all_alerts),
            "alerts": all_alerts,
        }

    def run_indexing_benchmark(self, num_frames: int = 1000) -> Dict[str, Any]:
        """
        Benchmark ingestion, extraction, context tracking, and indexed SQLite queries
        across `num_frames` frames in an isolated temporary database.
        """
        if num_frames < 10 or num_frames > 10000:
            raise ValueError("num_frames must be between 10 and 10000.")

        zones = ("Main Gate", "Parking Area", "Garage", "Warehouse", "Restricted Zone")
        descriptions = (
            "A blue Ford F150 pickup truck enters through the main gate.",
            "The blue Ford F150 is seen moving near the parking area.",
            "A white delivery van arrives near the garage.",
            "A person walks near the warehouse loading bay.",
            "Warehouse perimeter clear during routine patrol.",
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            bench_db = DatabaseManager(Path(tmpdir) / "benchmark.db")
            ctx = ContextManager(bench_db)
            t0 = datetime(2026, 12, 3, 0, 0, 0)

            start_ingest = time.perf_counter()
            with bench_db.batch_session():
                for i in range(num_frames):
                    ts = (t0 + timedelta(seconds=i * 15)).strftime("%Y-%m-%d %H:%M:%S")
                    zone = zones[i % len(zones)]
                    tel = self.telemetry_sim.create_telemetry_point(
                        timestamp=ts,
                        zone=zone,
                        battery_pct=max(25.0, 98.0 - (i % 60)),
                        telemetry_id=f"BTEL-{i:05d}",
                        jitter_idx=i,
                    )
                    bench_db.insert_telemetry(tel)
                    frame = FrameRecord(
                        frame_id=f"BFRM-{i:05d}",
                        telemetry_id=tel.telemetry_id,
                        timestamp=ts,
                        zone=zone,
                        source_mode="simulated",
                        description=descriptions[i % len(descriptions)],
                        confidence=0.92,
                    )
                    entities = self.extractor.extract_from_frame(frame)
                    bench_db.insert_frame(frame)
                    ctx.process_frame_entities(frame, entities)
            ingest_ms = (time.perf_counter() - start_ingest) * 1000.0

            q1_start = time.perf_counter()
            truck_hits = bench_db.query_frames(object_query="Ford F150", limit=num_frames)
            object_query_ms = (time.perf_counter() - q1_start) * 1000.0

            q2_start = time.perf_counter()
            win_start = (t0 + timedelta(seconds=int(num_frames * 0.25) * 15)).strftime("%Y-%m-%d %H:%M:%S")
            win_end = (t0 + timedelta(seconds=int(num_frames * 0.75) * 15)).strftime("%Y-%m-%d %H:%M:%S")
            window_hits = bench_db.query_frames(
                start_ts=win_start,
                end_ts=win_end,
                limit=num_frames,
            )
            time_query_ms = (time.perf_counter() - q2_start) * 1000.0

        return {
            "num_frames": num_frames,
            "ingest_total_ms": round(ingest_ms, 2),
            "frames_per_second": round(num_frames / max(ingest_ms / 1000.0, 0.001), 1),
            "object_query_ms": round(object_query_ms, 2),
            "object_hits": len(truck_hits),
            "time_query_ms": round(time_query_ms, 2),
            "time_hits": len(window_hits),
        }
