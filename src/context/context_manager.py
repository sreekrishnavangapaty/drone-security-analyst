"""Cross-frame context management, object tracking, and visit grouping."""

from __future__ import annotations

import hashlib
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from src.database.db_manager import DatabaseManager
from src.models.schemas import (
    ExtractedEntity,
    FrameRecord,
    ObjectTrack,
    StructuredEvent,
)


class ContextManager:
    """
    Maintains object observation history across frames, groups related observations
    into visits, tracks confirmed entry/exit counts, and separates confirmed identities
    from possible visual matches in real footage.
    """

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db
        self._active_groups: Dict[str, str] = {}

    def process_frame_entities(
        self,
        frame: FrameRecord,
        entities: List[ExtractedEntity],
    ) -> List[StructuredEvent]:
        """Link extracted entities to persistent tracks, group visits, and save events."""
        created_events: List[StructuredEvent] = []

        for idx, entity in enumerate(entities):
            if entity.object_type == "system":
                # Record system/clear observation without inflating object tracks
                event = StructuredEvent(
                    event_id=f"EVT-{frame.frame_id}-{idx+1}",
                    frame_id=frame.frame_id,
                    telemetry_id=frame.telemetry_id,
                    track_id="TRK-SYSTEM",
                    group_id="GRP-SYSTEM",
                    timestamp=frame.timestamp,
                    object_type="system",
                    object_description=entity.object_description,
                    location=entity.location,
                    activity=entity.activity,
                    event_category=entity.event_category,
                    confidence=entity.confidence,
                    uncertainty_note=entity.uncertainty_note,
                    is_suspicious=False,
                    match_type="confirmed",
                )
                self._ensure_system_track(frame.timestamp, entity.location)
                self.db.insert_event(event)
                created_events.append(event)
                continue

            track, match_type = self._resolve_or_create_track(frame, entity)
            group_id = self._update_track_state_and_group(track, entity, frame.timestamp)
            self.db.upsert_object_track(track)

            det_id = f"DET-{frame.frame_id}-{idx+1}"
            self.db.insert_detected_object(
                detection_id=det_id,
                frame_id=frame.frame_id,
                track_id=track.track_id,
                object_type=entity.object_type,
                color=entity.color,
                vehicle_type=entity.vehicle_type,
                identifier=entity.identifier,
                description=entity.object_description,
                confidence=entity.confidence,
                match_type=match_type,
            )

            event = StructuredEvent(
                event_id=f"EVT-{frame.frame_id}-{idx+1}",
                frame_id=frame.frame_id,
                telemetry_id=frame.telemetry_id,
                track_id=track.track_id,
                group_id=group_id,
                timestamp=frame.timestamp,
                object_type=entity.object_type,
                object_description=entity.object_description,
                location=entity.location,
                activity=entity.activity,
                event_category=entity.event_category,
                confidence=entity.confidence,
                uncertainty_note=entity.uncertainty_note,
                is_suspicious=entity.is_suspicious,
                match_type=match_type,
            )
            self.db.insert_event(event)
            created_events.append(event)

        return created_events

    def _ensure_system_track(self, timestamp: str, zone: str) -> None:
        existing = self.db.get_track_by_id("TRK-SYSTEM")
        if existing:
            track = ObjectTrack(
                track_id="TRK-SYSTEM",
                canonical_label="system perimeter check",
                object_type="system",
                color=None,
                vehicle_type=None,
                identifier=None,
                first_seen=existing["first_seen"],
                last_seen=max(existing["last_seen"], timestamp),
                total_observations=existing["total_observations"] + 1,
                entry_count=0,
                exit_count=0,
                current_state="observed",
                last_zone=zone,
                match_type="confirmed",
            )
        else:
            track = ObjectTrack(
                track_id="TRK-SYSTEM",
                canonical_label="system perimeter check",
                object_type="system",
                color=None,
                vehicle_type=None,
                identifier=None,
                first_seen=timestamp,
                last_seen=timestamp,
                total_observations=1,
                entry_count=0,
                exit_count=0,
                current_state="observed",
                last_zone=zone,
                match_type="confirmed",
            )
        self.db.upsert_object_track(track)

    def _resolve_or_create_track(
        self, frame: FrameRecord, entity: ExtractedEntity
    ) -> Tuple[ObjectTrack, str]:
        """Find existing matching track or initialize a new one."""
        canonical = self._canonical_label(frame, entity)
        is_simulated = frame.source_mode == "simulated"

        # Determine match certainty
        if is_simulated or entity.identifier:
            match_type = "confirmed"
        else:
            match_type = "possible_match"

        existing_tracks = self.db.get_object_tracks(object_type=entity.object_type)
        matched_row = self._find_matching_track(
            existing_tracks=existing_tracks,
            canonical=canonical,
            entity=entity,
            timestamp=frame.timestamp,
            is_simulated=is_simulated,
        )

        if matched_row:
            track = ObjectTrack(
                track_id=matched_row["track_id"],
                canonical_label=matched_row["canonical_label"],
                object_type=matched_row["object_type"],
                color=matched_row["color"],
                vehicle_type=matched_row["vehicle_type"],
                identifier=matched_row["identifier"] or entity.identifier,
                first_seen=matched_row["first_seen"],
                last_seen=max(matched_row["last_seen"], frame.timestamp),
                total_observations=matched_row["total_observations"] + 1,
                entry_count=matched_row["entry_count"],
                exit_count=matched_row["exit_count"],
                current_state=matched_row["current_state"],
                last_zone=entity.location,
                match_type=match_type,
            )
            return track, match_type

        short_hash = hashlib.md5(canonical.encode("utf-8")).hexdigest()[:6].upper()
        prefix = "VEH" if entity.object_type == "vehicle" else "PER"
        track_id = f"TRK-{prefix}-{short_hash}"
        # Avoid hash collision if canonical differs
        if self.db.get_track_by_id(track_id):
            track_id = f"TRK-{prefix}-{uuid.uuid4().hex[:6].upper()}"

        track = ObjectTrack(
            track_id=track_id,
            canonical_label=canonical,
            object_type=entity.object_type,
            color=entity.color,
            vehicle_type=entity.vehicle_type,
            identifier=entity.identifier,
            first_seen=frame.timestamp,
            last_seen=frame.timestamp,
            total_observations=1,
            entry_count=0,
            exit_count=0,
            current_state="observed",
            last_zone=entity.location,
            match_type=match_type,
        )
        return track, match_type

    def _find_matching_track(
        self,
        existing_tracks: List[dict],
        canonical: str,
        entity: ExtractedEntity,
        timestamp: str,
        is_simulated: bool,
    ) -> Optional[dict]:
        for row in existing_tracks:
            if row["track_id"] == "TRK-SYSTEM":
                continue
            if entity.identifier and row["identifier"] == entity.identifier:
                return row
            if row["canonical_label"] == canonical:
                if entity.object_type == "person":
                    # Link same-zone person within 45 minutes
                    if self._minutes_apart(row["last_seen"], timestamp) <= 45.0:
                        return row
                else:
                    return row
            # Loose visual match for real VLM frames (e.g., "blue pickup truck" vs "blue truck")
            if (
                not is_simulated
                and entity.object_type == "vehicle"
                and entity.color
                and row["color"] == entity.color
                and self._compatible_vehicle_class(row["vehicle_type"], entity.vehicle_type)
                and self._minutes_apart(row["last_seen"], timestamp) <= 120.0
            ):
                return row
        return None

    def _update_track_state_and_group(
        self,
        track: ObjectTrack,
        entity: ExtractedEntity,
        timestamp: str,
    ) -> str:
        """
        Update entry/exit counters and visit grouping.
        Prevents counting consecutive sightings of the same visit as duplicate entries.
        """
        activity = entity.activity
        active_group = self._active_groups.get(track.track_id)

        if activity == "entering":
            if track.current_state != "inside":
                track.entry_count += 1
                track.current_state = "inside"
                visit_num = track.entry_count
                active_group = f"GRP-{track.track_id}-V{visit_num}"
                self._active_groups[track.track_id] = active_group
            elif not active_group:
                active_group = f"GRP-{track.track_id}-V{max(1, track.entry_count)}"
                self._active_groups[track.track_id] = active_group
        elif activity == "exiting":
            track.exit_count += 1
            track.current_state = "exited"
            if not active_group:
                active_group = f"GRP-{track.track_id}-V{max(1, track.entry_count)}"
            self._active_groups.pop(track.track_id, None)
        else:
            if activity == "loitering":
                track.current_state = "loitering"
            elif track.current_state not in ("inside", "loitering"):
                track.current_state = "inside" if entity.object_type == "vehicle" else "observed"
            if not active_group:
                visit_num = max(1, track.entry_count)
                active_group = f"GRP-{track.track_id}-V{visit_num}"
                self._active_groups[track.track_id] = active_group

        return active_group

    def get_track_dwell_seconds(self, track_id: str, zone: str) -> float:
        """Compute elapsed seconds between first and last event of a track in a zone."""
        events = self.db.search_events(track_id=track_id, location=zone, limit=500)
        if len(events) < 2:
            return 0.0
        return self._minutes_apart(events[0]["timestamp"], events[-1]["timestamp"]) * 60.0

    def _canonical_label(self, frame: FrameRecord, entity: ExtractedEntity) -> str:
        if entity.identifier:
            return f"{entity.object_type}:{entity.identifier.lower()}"
        if entity.object_type == "vehicle":
            vtype = (entity.vehicle_type or "vehicle").lower()
            # Normalize "ford f150 pickup truck" and "ford f150" -> "ford f150"
            if "ford f150" in vtype:
                vtype = "ford f150"
            color = (entity.color or "").lower()
            return " ".join(p for p in (color, vtype) if p)
        # Person canonical key scoped by zone & day bucket
        day = frame.timestamp.split(" ")[0]
        return f"person@{entity.location.lower()}@{day}"

    @staticmethod
    def _compatible_vehicle_class(a: Optional[str], b: Optional[str]) -> bool:
        if not a or not b:
            return False
        al, bl = a.lower(), b.lower()
        truck_words = ("truck", "pickup", "f150")
        if any(w in al for w in truck_words) and any(w in bl for w in truck_words):
            return True
        return al == bl or al in bl or bl in al

    @staticmethod
    def _minutes_apart(ts_a: str, ts_b: str) -> float:
        fmt = "%Y-%m-%d %H:%M:%S"
        try:
            dt_a = datetime.strptime(ts_a, fmt)
            dt_b = datetime.strptime(ts_b, fmt)
            return abs((dt_b - dt_a).total_seconds()) / 60.0
        except Exception:
            return 0.0
