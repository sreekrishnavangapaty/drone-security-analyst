"""Domain data schemas for telemetry, frames, extractions, tracking, events, and alerts."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class TelemetryRecord:
    """Single drone telemetry reading linked to a monitoring zone."""

    telemetry_id: str
    drone_id: str
    timestamp: str
    latitude: float
    longitude: float
    altitude: float
    speed: float
    battery_pct: float
    zone: str
    flight_status: str


@dataclass
class FrameRecord:
    """Indexed video frame or image observation."""

    frame_id: str
    telemetry_id: Optional[str]
    timestamp: str
    zone: str
    source_mode: str  # 'simulated' | 'vlm_transformers' | 'cv_heuristic'
    description: str
    raw_vlm_caption: Optional[str] = None
    detected_objects: List[str] = field(default_factory=list)
    event_category: str = "observation"
    image_path: Optional[str] = None
    confidence: float = 0.90
    uncertainty_note: Optional[str] = None


@dataclass
class ExtractedEntity:
    """Structured object and activity extraction from a single frame."""

    object_type: str  # 'vehicle' | 'person' | 'animal' | 'unknown'
    object_description: str
    color: Optional[str] = None
    vehicle_type: Optional[str] = None
    identifier: Optional[str] = None  # Only populated when genuinely readable
    location: str = "Unknown"
    activity: str = "observed"
    event_category: str = "observation"
    confidence: float = 0.85
    uncertainty_note: Optional[str] = None
    is_suspicious: bool = False


@dataclass
class StructuredEvent:
    """Structured security event record persisted in SQLite."""

    event_id: str
    frame_id: str
    telemetry_id: Optional[str]
    track_id: str
    group_id: str
    timestamp: str
    object_type: str
    object_description: str
    location: str
    activity: str
    event_category: str
    confidence: float
    uncertainty_note: Optional[str] = None
    is_suspicious: bool = False
    match_type: str = "confirmed"  # 'confirmed' | 'possible_match'


@dataclass
class ObjectTrack:
    """Cross-frame persistent entity track for context management."""

    track_id: str
    canonical_label: str
    object_type: str
    color: Optional[str]
    vehicle_type: Optional[str]
    identifier: Optional[str]
    first_seen: str
    last_seen: str
    total_observations: int
    entry_count: int
    exit_count: int
    current_state: str  # 'inside' | 'exited' | 'loitering' | 'observed'
    last_zone: str
    match_type: str = "confirmed"


@dataclass
class SecurityAlert:
    """Rule-based security or operational alert."""

    alert_id: str
    event_id: Optional[str]
    frame_id: Optional[str]
    telemetry_id: Optional[str]
    timestamp: str
    severity: str  # 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL'
    location: str
    description: str
    triggering_rule: str
    recommended_action: str
    status: str = "OPEN"  # 'OPEN' | 'ACKNOWLEDGED' | 'RESOLVED'
    dedup_key: str = ""


@dataclass
class AgentResponse:
    """Grounded response from the AI Security Analyst Agent."""

    answer: str
    intent: str
    evidence_count: int
    evidence_records: List[Dict[str, Any]] = field(default_factory=list)
    follow_up_context: Dict[str, Any] = field(default_factory=dict)
    grounded: bool = True
