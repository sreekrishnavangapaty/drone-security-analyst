"""Video frame ingestion, OpenCV extraction, and simulated dataset generator."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional, Tuple

import cv2
import numpy as np

from src.models.schemas import FrameRecord, TelemetryRecord
from src.vision.vlm_analyzer import VLMAnalyzer


@dataclass
class SimulatedScenarioItem:
    """Single item in the simulated drone monitoring dataset."""

    frame_id: str
    telemetry_id: str
    time_hhmmss: str
    zone: str
    description: str
    event_category: str
    scene_type: str  # 'person_night' | 'person_restricted' | 'blue_truck' | 'person_day' | 'white_van' | 'empty'
    confidence: float


class VideoFrameProcessor:
    """Processes simulated feeds, uploaded images, and OpenCV-extracted video frames."""

    def __init__(
        self,
        sample_frames_dir: Path,
        uploads_dir: Path,
        vlm_analyzer: Optional[VLMAnalyzer] = None,
    ) -> None:
        self.sample_frames_dir = Path(sample_frames_dir)
        self.uploads_dir = Path(uploads_dir)
        self.sample_frames_dir.mkdir(parents=True, exist_ok=True)
        self.uploads_dir.mkdir(parents=True, exist_ok=True)
        self.vlm_analyzer = vlm_analyzer or VLMAnalyzer(mode="auto", allow_download=False)

    def get_simulated_scenario(self) -> List[SimulatedScenarioItem]:
        """Return the canonical 12-frame 24-hour fixed-property monitoring scenario."""
        return [
            SimulatedScenarioItem(
                frame_id="FRM-0001",
                telemetry_id="TEL-0001",
                time_hhmmss="00:01:00",
                zone="Main Gate",
                description="A person loitering near the main gate after midnight.",
                event_category="loitering",
                scene_type="person_night",
                confidence=0.94,
            ),
            SimulatedScenarioItem(
                frame_id="FRM-0002",
                telemetry_id="TEL-0002",
                time_hhmmss="00:07:30",
                zone="Main Gate",
                description="The same person remains stationary near the main gate after midnight.",
                event_category="loitering",
                scene_type="person_night",
                confidence=0.93,
            ),
            SimulatedScenarioItem(
                frame_id="FRM-0003",
                telemetry_id="TEL-0003",
                time_hhmmss="02:15:00",
                zone="Restricted Zone",
                description="An unauthorized person detected walking inside the restricted zone.",
                event_category="intrusion",
                scene_type="person_restricted",
                confidence=0.96,
            ),
            SimulatedScenarioItem(
                frame_id="FRM-0004",
                telemetry_id="TEL-0004",
                time_hhmmss="08:15:00",
                zone="Main Gate",
                description="A blue Ford F150 pickup truck enters through the main gate.",
                event_category="vehicle_entry",
                scene_type="blue_truck",
                confidence=0.95,
            ),
            SimulatedScenarioItem(
                frame_id="FRM-0005",
                telemetry_id="TEL-0005",
                time_hhmmss="08:17:00",
                zone="Parking Area",
                description="The blue Ford F150 is seen moving near the parking area.",
                event_category="vehicle_movement",
                scene_type="blue_truck",
                confidence=0.94,
            ),
            SimulatedScenarioItem(
                frame_id="FRM-0006",
                telemetry_id="TEL-0006",
                time_hhmmss="08:19:00",
                zone="Garage",
                description="The blue Ford F150 arrives near the garage.",
                event_category="vehicle_movement",
                scene_type="blue_truck",
                confidence=0.94,
            ),
            SimulatedScenarioItem(
                frame_id="FRM-0007",
                telemetry_id="TEL-0007",
                time_hhmmss="08:25:00",
                zone="Main Gate",
                description="The blue Ford F150 exits through the main gate.",
                event_category="vehicle_exit",
                scene_type="blue_truck",
                confidence=0.95,
            ),
            SimulatedScenarioItem(
                frame_id="FRM-0008",
                telemetry_id="TEL-0008",
                time_hhmmss="11:40:00",
                zone="Warehouse",
                description="A person walks near the warehouse loading bay.",
                event_category="person_activity",
                scene_type="person_day",
                confidence=0.91,
            ),
            SimulatedScenarioItem(
                frame_id="FRM-0009",
                telemetry_id="TEL-0009",
                time_hhmmss="12:00:00",
                zone="Main Gate",
                description="The same blue Ford F150 enters through the main gate again.",
                event_category="vehicle_entry",
                scene_type="blue_truck",
                confidence=0.95,
            ),
            SimulatedScenarioItem(
                frame_id="FRM-0010",
                telemetry_id="TEL-0010",
                time_hhmmss="12:02:00",
                zone="Garage",
                description="Blue Ford F150 spotted at garage.",
                event_category="vehicle_movement",
                scene_type="blue_truck",
                confidence=0.93,
            ),
            SimulatedScenarioItem(
                frame_id="FRM-0011",
                telemetry_id="TEL-0011",
                time_hhmmss="16:45:00",
                zone="Parking Area",
                description="A white delivery van enters the parking area.",
                event_category="vehicle_entry",
                scene_type="white_van",
                confidence=0.90,
            ),
            SimulatedScenarioItem(
                frame_id="FRM-0012",
                telemetry_id="TEL-0012",
                time_hhmmss="17:10:00",
                zone="Warehouse",
                description="Warehouse perimeter clear during low-battery return-to-launch.",
                event_category="system",
                scene_type="empty",
                confidence=0.97,
            ),
        ]

    def generate_simulated_frames(
        self,
        telemetry_records: List[TelemetryRecord],
        base_date: Optional[str] = None,
        render_images: bool = True,
    ) -> List[FrameRecord]:
        """Build simulated FrameRecord entries with optional synthetic drone-view PNGs."""
        day = base_date or datetime.now().strftime("%Y-%m-%d")
        tel_by_id = {t.telemetry_id: t for t in telemetry_records}
        frames: List[FrameRecord] = []

        for item in self.get_simulated_scenario():
            ts = f"{day} {item.time_hhmmss}"
            tel = tel_by_id.get(item.telemetry_id)
            img_path: Optional[str] = None
            if render_images:
                out_file = self.sample_frames_dir / f"{item.frame_id}.png"
                self._render_synthetic_drone_frame(
                    output_path=out_file,
                    frame_id=item.frame_id,
                    timestamp=ts,
                    zone=item.zone,
                    scene_type=item.scene_type,
                    telemetry=tel,
                )
                img_path = str(out_file)

            frames.append(
                FrameRecord(
                    frame_id=item.frame_id,
                    telemetry_id=item.telemetry_id if tel else None,
                    timestamp=ts,
                    zone=item.zone,
                    source_mode="simulated",
                    description=item.description,
                    raw_vlm_caption=None,
                    detected_objects=[],
                    event_category=item.event_category,
                    image_path=img_path,
                    confidence=item.confidence,
                    uncertainty_note="Simulated scenario description paired with synthetic aerial preview.",
                )
            )
        return frames

    def process_uploaded_image(
        self,
        image_bytes: bytes,
        filename: str,
        zone: str,
        timestamp: Optional[str] = None,
        telemetry_id: Optional[str] = None,
    ) -> FrameRecord:
        """Save an uploaded image and analyze it with VLMAnalyzer."""
        safe_name = Path(filename).name.replace(" ", "_")
        frame_id = f"FRM-{uuid.uuid4().hex[:8].upper()}"
        out_path = self.uploads_dir / f"{frame_id}_{safe_name}"
        out_path.write_bytes(image_bytes)

        ts = timestamp or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        vlm_res = self.vlm_analyzer.analyze_image(out_path, zone_hint=zone)

        return FrameRecord(
            frame_id=frame_id,
            telemetry_id=telemetry_id,
            timestamp=ts,
            zone=zone,
            source_mode=vlm_res.source_mode,
            description=vlm_res.description,
            raw_vlm_caption=vlm_res.raw_vlm_caption,
            detected_objects=[],
            event_category="observation",
            image_path=str(out_path),
            confidence=vlm_res.confidence,
            uncertainty_note=vlm_res.uncertainty_note,
        )

    def process_uploaded_video(
        self,
        video_path: str | Path,
        zone: str,
        start_timestamp: Optional[datetime] = None,
        sample_interval_seconds: float = 2.0,
        max_frames: int = 12,
        telemetry_id: Optional[str] = None,
    ) -> List[FrameRecord]:
        """Extract frames from a video using OpenCV and analyze each frame."""
        src = Path(video_path)
        if not src.exists():
            raise FileNotFoundError(f"Video file not found: {src}")

        cap = cv2.VideoCapture(str(src))
        if not cap.isOpened():
            raise ValueError(f"OpenCV could not open video file: {src.name}")

        fps = cap.get(cv2.CAP_PROP_FPS)
        if not fps or fps <= 0:
            fps = 24.0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        step = max(1, int(round(fps * max(0.5, sample_interval_seconds))))

        t0 = start_timestamp or datetime.now().replace(microsecond=0)
        extracted: List[FrameRecord] = []
        frame_idx = 0

        try:
            while len(extracted) < max_frames:
                ret, bgr_frame = cap.read()
                if not ret:
                    break

                if frame_idx % step == 0:
                    offset_sec = frame_idx / fps
                    frame_ts = (t0 + timedelta(seconds=offset_sec)).strftime(
                        "%Y-%m-%d %H:%M:%S"
                    )
                    frame_id = f"FRM-{uuid.uuid4().hex[:8].upper()}"
                    out_img = self.uploads_dir / f"{frame_id}.jpg"
                    cv2.imwrite(str(out_img), bgr_frame)

                    vlm_res = self.vlm_analyzer.analyze_image(out_img, zone_hint=zone)
                    extracted.append(
                        FrameRecord(
                            frame_id=frame_id,
                            telemetry_id=telemetry_id,
                            timestamp=frame_ts,
                            zone=zone,
                            source_mode=vlm_res.source_mode,
                            description=vlm_res.description,
                            raw_vlm_caption=vlm_res.raw_vlm_caption,
                            detected_objects=[],
                            event_category="observation",
                            image_path=str(out_img),
                            confidence=vlm_res.confidence,
                            uncertainty_note=(
                                f"{vlm_res.uncertainty_note} "
                                f"(Video frame {frame_idx}/{max(total_frames, frame_idx + 1)} at +{offset_sec:.1f}s)"
                            ),
                        )
                    )
                frame_idx += 1
        finally:
            cap.release()

        if not extracted:
            raise ValueError(f"No readable video frames found in {src.name}")
        return extracted

    def create_sample_patrol_video(self, output_path: str | Path) -> Path:
        """Generate a short synthetic MP4 patrol clip for OpenCV video-pipeline demos/tests."""
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        width, height = 640, 360
        fps = 10.0
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(str(out), fourcc, fps, (width, height))
        if not writer.isOpened():
            raise RuntimeError("Could not initialize OpenCV VideoWriter for mp4v")

        try:
            for i in range(40):  # 4 seconds at 10 FPS
                canvas = np.full((height, width, 3), (38, 44, 52), dtype=np.uint8)
                # Road lane
                cv2.rectangle(canvas, (0, 140), (width, 250), (58, 63, 72), -1)
                cv2.line(canvas, (0, 195), (width, 195), (180, 180, 120), 2)
                # Moving blue pickup silhouette across frames
                x = 40 + i * 12
                cv2.rectangle(canvas, (x, 160), (x + 88, 210), (190, 95, 30), -1)
                cv2.rectangle(canvas, (x + 52, 166), (x + 80, 204), (210, 225, 240), -1)
                cv2.putText(
                    canvas,
                    f"FLYT-DOCK-01 | SAMPLE CLIP t={i/fps:.1f}s",
                    (16, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.55,
                    (220, 240, 255),
                    1,
                    cv2.LINE_AA,
                )
                writer.write(canvas)
        finally:
            writer.release()
        return out

    def _render_synthetic_drone_frame(
        self,
        output_path: Path,
        frame_id: str,
        timestamp: str,
        zone: str,
        scene_type: str,
        telemetry: Optional[TelemetryRecord] = None,
    ) -> None:
        """Render a crisp 640x360 synthetic aerial security frame with telemetry HUD."""
        w, h = 640, 360
        is_night = scene_type in ("person_night", "person_restricted")
        bg_color: Tuple[int, int, int] = (20, 26, 34) if is_night else (42, 56, 48)
        canvas = np.full((h, w, 3), bg_color, dtype=np.uint8)

        # Ground markings: road / pad / perimeter boundary
        road_color = (42, 46, 54) if is_night else (78, 82, 88)
        cv2.rectangle(canvas, (0, 130), (w, 250), road_color, -1)
        cv2.rectangle(canvas, (30, 55), (w - 30, h - 35), (85, 110, 130), 1)

        if zone == "Main Gate":
            cv2.rectangle(canvas, (285, 110), (355, 130), (180, 180, 60), -1)
            cv2.line(canvas, (320, 130), (320, 250), (200, 180, 70), 2)
        elif zone == "Restricted Zone":
            cv2.rectangle(canvas, (70, 75), (570, 285), (40, 40, 200), 2)
            cv2.putText(
                canvas,
                "RESTRICTED PERIMETER",
                (215, 98),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (70, 80, 245),
                1,
                cv2.LINE_AA,
            )
        elif zone == "Garage":
            cv2.rectangle(canvas, (430, 70), (600, 145), (90, 95, 110), -1)
            cv2.putText(
                canvas,
                "GARAGE BAY",
                (460, 112),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (230, 230, 235),
                1,
            )
        elif zone == "Warehouse":
            cv2.rectangle(canvas, (420, 65), (605, 150), (105, 95, 85), -1)
            cv2.putText(
                canvas,
                "WAREHOUSE",
                (458, 112),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (235, 235, 235),
                1,
            )

        # Draw scene subject
        if scene_type == "blue_truck":
            # Aerial blue Ford F150 pickup truck (BGR: 195, 95, 30)
            cv2.rectangle(canvas, (235, 162), (380, 218), (195, 95, 30), -1)
            cv2.rectangle(canvas, (243, 170), (298, 210), (140, 70, 22), -1)  # truck bed
            cv2.rectangle(canvas, (322, 168), (355, 212), (210, 230, 245), -1)  # windshield
            cv2.putText(
                canvas,
                "TRACK: BLUE PICKUP (F150)",
                (225, 244),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.45,
                (255, 210, 120),
                1,
                cv2.LINE_AA,
            )
        elif scene_type == "white_van":
            cv2.rectangle(canvas, (240, 165), (370, 215), (235, 235, 240), -1)
            cv2.rectangle(canvas, (338, 170), (362, 210), (150, 180, 200), -1)
            cv2.putText(
                canvas,
                "VEHICLE: WHITE VAN",
                (245, 242),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.45,
                (220, 245, 255),
                1,
            )
        elif scene_type in ("person_night", "person_restricted", "person_day"):
            px, py = (320, 188) if scene_type != "person_restricted" else (290, 185)
            box_col = (0, 80, 255) if scene_type == "person_restricted" else (0, 210, 255)
            cv2.circle(canvas, (px, py), 10, (215, 195, 175), -1)
            cv2.rectangle(canvas, (px - 22, py - 22), (px + 22, py + 22), box_col, 2)
            label = "INTRUSION: PERSON" if scene_type == "person_restricted" else "SUBJECT: PERSON"
            cv2.putText(
                canvas,
                label,
                (px - 60, py + 42),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.45,
                box_col,
                1,
                cv2.LINE_AA,
            )

        # HUD top bar
        cv2.rectangle(canvas, (0, 0), (w, 42), (12, 16, 22), -1)
        bat_str = f"{telemetry.battery_pct:.1f}%" if telemetry else "N/A"
        alt_str = f"{telemetry.altitude:.1f}m" if telemetry else "N/A"
        cv2.putText(
            canvas,
            f"SIMULATED DRONE CAM | {frame_id} | ZONE: {zone.upper()}",
            (12, 17),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.46,
            (110, 230, 190),
            1,
            cv2.LINE_AA,
        )
        cv2.putText(
            canvas,
            f"{timestamp} | ALT {alt_str} | BAT {bat_str}",
            (12, 34),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            (185, 200, 215),
            1,
            cv2.LINE_AA,
        )
        cv2.imwrite(str(output_path), canvas)
