"""Object and security event extraction from frame descriptions and VLM outputs."""

from __future__ import annotations

import re
from typing import List, Optional

from config.settings import MONITORING_ZONES
from src.models.schemas import ExtractedEntity, FrameRecord


class ObjectEventExtractor:
    """Extracts structured entities, attributes, locations, and activities from frames."""

    COLORS = (
        "blue",
        "white",
        "black",
        "silver",
        "gray",
        "grey",
        "red",
        "green",
        "yellow",
        "orange",
        "brown",
        "dark",
    )

    VEHICLE_PATTERNS = [
        (r"\bford\s+f-?150\b", "Ford F150 pickup truck"),
        (r"\bpickup\s+truck\b", "pickup truck"),
        (r"\bdelivery\s+van\b", "delivery van"),
        (r"\bvan\b", "van"),
        (r"\bsuv\b", "SUV"),
        (r"\bsedan\b", "sedan"),
        (r"\bcar\b", "car"),
        (r"\bmotorcycle\b", "motorcycle"),
        (r"\btruck\b", "truck"),
        (r"\bvehicle\b", "vehicle"),
    ]

    PERSON_KEYWORDS = ("person", "individual", "pedestrian", "man", "woman", "intruder", "worker")

    PLATE_PATTERN = re.compile(
        r"\b(?:plate|license|id|tag)\s*[:#]?\s*([A-Z0-9]{2,4}-[A-Z0-9]{2,5})\b",
        re.IGNORECASE,
    )

    def extract_from_frame(self, frame: FrameRecord) -> List[ExtractedEntity]:
        """Extract structured object/activity entities from a FrameRecord."""
        text = frame.description or ""
        lower = text.lower()
        location = self._resolve_location(text, frame.zone)
        activity = self._resolve_activity(lower)
        identifier = self._extract_readable_identifier(text)

        entities: List[ExtractedEntity] = []
        color = self._extract_color(lower)
        vehicle_type = self._extract_vehicle_type(lower)
        has_person = any(re.search(rf"\b{kw}\b", lower) for kw in self.PERSON_KEYWORDS)

        if vehicle_type:
            desc_parts = [p for p in (color, vehicle_type) if p]
            obj_desc = " ".join(desc_parts) if desc_parts else vehicle_type
            category = self._categorize_vehicle_activity(activity, location)
            suspicious = location == "Restricted Zone" or "unauthorized" in lower
            entities.append(
                ExtractedEntity(
                    object_type="vehicle",
                    object_description=obj_desc,
                    color=color,
                    vehicle_type=vehicle_type,
                    identifier=identifier,
                    location=location,
                    activity=activity,
                    event_category=category,
                    confidence=frame.confidence,
                    uncertainty_note=frame.uncertainty_note,
                    is_suspicious=suspicious,
                )
            )

        if has_person:
            suspicious = (
                location == "Restricted Zone"
                or activity == "loitering"
                or "unauthorized" in lower
                or "after midnight" in lower
                or self._is_night_hour(frame.timestamp)
            )
            category = (
                "intrusion"
                if location == "Restricted Zone" or "unauthorized" in lower
                else ("loitering" if activity == "loitering" else "person_activity")
            )
            entities.append(
                ExtractedEntity(
                    object_type="person",
                    object_description="person",
                    color=None,
                    vehicle_type=None,
                    identifier=identifier if not vehicle_type else None,
                    location=location,
                    activity=activity,
                    event_category=category,
                    confidence=frame.confidence,
                    uncertainty_note=frame.uncertainty_note,
                    is_suspicious=suspicious,
                )
            )

        if not entities:
            # System/clear frame or heuristic frame without confirmed semantic object
            category = frame.event_category if frame.event_category != "observation" else "system"
            if frame.source_mode == "cv_heuristic":
                category = "observation"
            entities.append(
                ExtractedEntity(
                    object_type="system",
                    object_description="perimeter scene (no confirmed person/vehicle)",
                    location=location,
                    activity="clear" if "clear" in lower else "observed",
                    event_category=category,
                    confidence=frame.confidence,
                    uncertainty_note=frame.uncertainty_note,
                    is_suspicious=False,
                )
            )

        # Keep frame index fields synchronized with extracted detections
        frame.detected_objects = [
            e.object_description for e in entities if e.object_type != "system"
        ]
        if entities:
            frame.event_category = entities[0].event_category
        return entities

    def _extract_color(self, lower: str) -> Optional[str]:
        for color in self.COLORS:
            if re.search(rf"\b{color}\b", lower):
                return "gray" if color == "grey" else color
        return None

    def _extract_vehicle_type(self, lower: str) -> Optional[str]:
        for pattern, label in self.VEHICLE_PATTERNS:
            if re.search(pattern, lower):
                return label
        return None

    def _extract_readable_identifier(self, text: str) -> Optional[str]:
        """Extract an identifier ONLY if explicitly legible in the text."""
        match = self.PLATE_PATTERN.search(text)
        return match.group(1).upper() if match else None

    def _resolve_location(self, text: str, fallback_zone: str) -> str:
        lower = text.lower()
        for zone in MONITORING_ZONES:
            if zone.lower() in lower:
                return zone
        return fallback_zone or "Main Gate"

    def _resolve_activity(self, lower: str) -> str:
        if any(w in lower for w in ("loiter", "remains stationary", "standing near", "waiting")):
            return "loitering"
        if any(w in lower for w in ("exit", "exits", "exiting", "leaving", "leaves")):
            return "exiting"
        if any(w in lower for w in ("enter", "enters", "entering", "arrives through")):
            return "entering"
        if any(w in lower for w in ("intrusion", "unauthorized", "restricted")):
            return "intruding"
        if any(w in lower for w in ("walk", "walks", "walking")):
            return "walking"
        if any(w in lower for w in ("parked", "stops", "stopped", "arrives near")):
            return "parked"
        if any(w in lower for w in ("moving", "driving", "spotted")):
            return "moving"
        if "clear" in lower:
            return "clear"
        return "observed"

    def _categorize_vehicle_activity(self, activity: str, location: str) -> str:
        if location == "Restricted Zone":
            return "intrusion"
        if activity == "entering":
            return "vehicle_entry"
        if activity == "exiting":
            return "vehicle_exit"
        return "vehicle_movement"

    @staticmethod
    def _is_night_hour(timestamp: str) -> bool:
        try:
            hour = int(timestamp.split(" ")[1].split(":")[0])
            return 0 <= hour < 5
        except Exception:
            return False
