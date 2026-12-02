"""Docked drone telemetry simulator for fixed-property perimeter surveillance."""

from __future__ import annotations

import math
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

from config.settings import MONITORING_ZONES, ZONE_COORDINATES
from src.models.schemas import TelemetryRecord


class DroneTelemetrySimulator:
    """Simulates realistic telemetry for a docked security patrol drone."""

    def __init__(self, drone_id: str = "FLYT-DOCK-01") -> None:
        self.drone_id = drone_id
        self.zone_coords: Dict[str, Tuple[float, float]] = ZONE_COORDINATES

    def create_telemetry_point(
        self,
        timestamp: str,
        zone: str,
        battery_pct: float = 88.0,
        altitude: float = 22.0,
        speed: float = 4.5,
        flight_status: str = "PATROL",
        telemetry_id: Optional[str] = None,
        jitter_idx: int = 0,
    ) -> TelemetryRecord:
        """Create a single telemetry record positioned near the specified zone."""
        base_lat, base_lon = self.zone_coords.get(
            zone, self.zone_coords["Docking Station"]
        )
        # Subtle deterministic GPS micro-drift so repeated points look realistic
        lat_offset = math.sin(jitter_idx * 0.7) * 0.000025
        lon_offset = math.cos(jitter_idx * 0.7) * 0.000025
        clamped_battery = max(0.0, min(100.0, round(battery_pct, 1)))
        if clamped_battery < 20.0 and flight_status not in ("DOCKED", "LOW_BATTERY_RTL"):
            flight_status = "LOW_BATTERY_RTL"

        return TelemetryRecord(
            telemetry_id=telemetry_id or f"TEL-{uuid.uuid4().hex[:8].upper()}",
            drone_id=self.drone_id,
            timestamp=timestamp,
            latitude=round(base_lat + lat_offset, 6),
            longitude=round(base_lon + lon_offset, 6),
            altitude=round(altitude, 1),
            speed=round(speed, 1),
            battery_pct=clamped_battery,
            zone=zone,
            flight_status=flight_status,
        )

    def generate_patrol_cycle(
        self,
        start_time: Optional[datetime] = None,
        interval_seconds: int = 120,
        initial_battery: float = 96.0,
        battery_drain_per_step: float = 4.5,
        zones: Optional[List[str]] = None,
    ) -> List[TelemetryRecord]:
        """Generate a sequential multi-zone patrol cycle starting from the dock."""
        t0 = start_time or datetime.now().replace(microsecond=0)
        route = zones or ["Docking Station", *MONITORING_ZONES, "Docking Station"]
        records: List[TelemetryRecord] = []
        battery = initial_battery

        for idx, zone in enumerate(route):
            ts = (t0 + timedelta(seconds=idx * interval_seconds)).strftime(
                "%Y-%m-%d %H:%M:%S"
            )
            if zone == "Docking Station":
                altitude = 0.0
                speed = 0.0
                status = "DOCKED" if idx == 0 else "RETURNING"
            elif zone in ("Main Gate", "Restricted Zone"):
                altitude = 24.0
                speed = 1.8
                status = "HOVER"
            else:
                altitude = 26.5
                speed = 5.4
                status = "PATROL"

            records.append(
                self.create_telemetry_point(
                    timestamp=ts,
                    zone=zone,
                    battery_pct=battery,
                    altitude=altitude,
                    speed=speed,
                    flight_status=status,
                    jitter_idx=idx,
                )
            )
            if zone != "Docking Station":
                battery = max(5.0, battery - battery_drain_per_step)

        return records

    def generate_demo_telemetry(self, base_date: Optional[str] = None) -> List[TelemetryRecord]:
        """
        Generate a deterministic 24-hour demonstration telemetry timeline
        aligned with the reference security scenario frames.
        """
        day = base_date or datetime.now().strftime("%Y-%m-%d")
        schedule = [
            # (tel_id, time_str, zone, battery, alt, speed, status)
            ("TEL-0001", f"{day} 00:01:00", "Main Gate", 92.0, 22.0, 1.2, "HOVER"),
            ("TEL-0002", f"{day} 00:07:30", "Main Gate", 88.5, 22.5, 0.8, "HOVER"),
            ("TEL-0003", f"{day} 02:15:00", "Restricted Zone", 84.0, 25.0, 3.2, "PATROL"),
            ("TEL-0004", f"{day} 08:15:00", "Main Gate", 98.0, 24.0, 4.1, "PATROL"),
            ("TEL-0005", f"{day} 08:17:00", "Parking Area", 96.0, 24.5, 5.2, "PATROL"),
            ("TEL-0006", f"{day} 08:19:00", "Garage", 94.0, 23.0, 3.6, "PATROL"),
            ("TEL-0007", f"{day} 08:25:00", "Main Gate", 91.0, 24.0, 4.4, "PATROL"),
            ("TEL-0008", f"{day} 11:40:00", "Warehouse", 89.0, 26.0, 5.0, "PATROL"),
            ("TEL-0009", f"{day} 12:00:00", "Main Gate", 86.0, 23.5, 4.0, "PATROL"),
            ("TEL-0010", f"{day} 12:02:00", "Garage", 83.5, 22.0, 2.5, "HOVER"),
            ("TEL-0011", f"{day} 16:45:00", "Parking Area", 42.0, 25.0, 5.8, "PATROL"),
            ("TEL-0012", f"{day} 17:10:00", "Warehouse", 17.5, 21.0, 7.2, "LOW_BATTERY_RTL"),
        ]
        records: List[TelemetryRecord] = []
        for idx, (tid, ts, zone, bat, alt, spd, status) in enumerate(schedule):
            records.append(
                self.create_telemetry_point(
                    timestamp=ts,
                    zone=zone,
                    battery_pct=bat,
                    altitude=alt,
                    speed=spd,
                    flight_status=status,
                    telemetry_id=tid,
                    jitter_idx=idx,
                )
            )
        return records
