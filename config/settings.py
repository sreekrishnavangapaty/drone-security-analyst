"""Configuration settings for the Drone Security Analyst Agent."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Tuple

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

MONITORING_ZONES: Tuple[str, ...] = (
    "Main Gate",
    "Parking Area",
    "Garage",
    "Warehouse",
    "Restricted Zone",
)

# Realistic fixed-property GPS coordinates (example estate perimeter)
ZONE_COORDINATES: Dict[str, Tuple[float, float]] = {
    "Docking Station": (18.520400, 73.856700),
    "Main Gate": (18.520950, 73.856200),
    "Parking Area": (18.520720, 73.856950),
    "Garage": (18.520520, 73.857180),
    "Warehouse": (18.520210, 73.857350),
    "Restricted Zone": (18.520100, 73.856320),
}


@dataclass
class AlertConfig:
    """Configurable thresholds for the deterministic Security Alert Engine."""

    loitering_threshold_seconds: int = int(
        os.getenv("LOITERING_THRESHOLD_SECONDS", "300")
    )
    night_start_hour: int = int(os.getenv("NIGHT_START_HOUR", "0"))
    night_end_hour: int = int(os.getenv("NIGHT_END_HOUR", "5"))
    repeated_entry_threshold: int = int(
        os.getenv("REPEATED_ENTRY_THRESHOLD", "2")
    )
    low_battery_threshold: float = float(
        os.getenv("LOW_BATTERY_THRESHOLD", "20.0")
    )


@dataclass
class AppSettings:
    """Top-level application configuration."""

    base_dir: Path = BASE_DIR
    db_path: Path = field(
        default_factory=lambda: Path(
            os.getenv("DRONE_DB_PATH", str(BASE_DIR / "data" / "drone_security.db"))
        )
    )
    sample_frames_dir: Path = BASE_DIR / "data" / "sample_frames"
    uploads_dir: Path = BASE_DIR / "data" / "uploads"
    vlm_mode: str = os.getenv("VLM_MODE", "auto")
    vlm_model_name: str = os.getenv(
        "VLM_MODEL_NAME", "Salesforce/blip-image-captioning-base"
    )
    allow_hf_download: bool = (
        os.getenv("ALLOW_HF_DOWNLOAD", "false").strip().lower() == "true"
    )
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    google_api_key: str = os.getenv("GOOGLE_API_KEY", "")
    alert_config: AlertConfig = field(default_factory=AlertConfig)

    def ensure_directories(self) -> None:
        """Create required local storage directories if absent."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.sample_frames_dir.mkdir(parents=True, exist_ok=True)
        self.uploads_dir.mkdir(parents=True, exist_ok=True)


def get_settings() -> AppSettings:
    """Return initialized application settings."""
    settings = AppSettings()
    settings.ensure_directories()
    return settings
