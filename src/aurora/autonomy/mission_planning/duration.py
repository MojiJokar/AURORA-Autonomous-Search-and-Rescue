"""Offline duration estimates for planned mission routes."""

from dataclasses import dataclass
import math

from aurora.autonomy.mission_planning.route_metrics import (
    calculate_route_distance,
)
from aurora.autonomy.mission_planning.waypoints import MissionPlan


@dataclass(frozen=True)
class RouteSegmentDuration:
    """Estimated time for one route segment."""

    start_sequence: int
    end_sequence: int
    distance_m: float
    planned_speed_m_s: float
    duration_s: float

    def to_dict(self):
        return {
            "start_sequence": self.start_sequence,
            "end_sequence": self.end_sequence,
            "distance_m": self.distance_m,
            "planned_speed_m_s": self.planned_speed_m_s,
            "duration_s": self.duration_s,
        }


@dataclass(frozen=True)
class MissionDurationReport:
    """Estimated travel duration for a planned mission."""

    waypoint_count: int
    segments: tuple
    total_duration_s: float

    @property
    def total_duration_min(self):
        return self.total_duration_s / 60.0

    @property
    def total_duration_h(self):
        return self.total_duration_s / 3600.0

    def to_dict(self):
        return {
            "status": "ESTIMATED",
            "waypoint_count": self.waypoint_count,
            "segment_count": len(self.segments),
            "total_duration_s": self.total_duration_s,
            "total_duration_min": self.total_duration_min,
            "total_duration_h": self.total_duration_h,
            "segments": [
                segment.to_dict() for segment in self.segments
            ],
            "execution_status": "PLANNED_NOT_EXECUTED",
            "limitations": [
                "Duration is a theoretical route-travel estimate",
                "Each segment uses the speed at its starting waypoint",
                "Acceleration and deceleration are not modelled",
                "Turns and hovering time are not included",
                "Climb and descent time are not included",
                "Wind and environmental effects are not included",
                "No aircraft commands are sent",
            ],
        }


def estimate_mission_duration(mission):
    """Estimate travel time using distance divided by planned speed.

    The speed assigned to the starting waypoint is used for the
    segment leading to the next waypoint.

    This is an offline estimate, not a prediction or guarantee of
    actual aircraft flight duration.
    """
    if not isinstance(mission, MissionPlan):
        raise TypeError("mission must be a MissionPlan.")

    distance_report = calculate_route_distance(mission)

    segments = []

    for distance_segment in distance_report.segments:
        start_waypoint = mission.waypoints[
            distance_segment.start_sequence - 1
        ]

        speed = start_waypoint.speed_m_s

        if not math.isfinite(speed) or speed <= 0:
            raise ValueError(
                "Waypoint speed must be positive and finite."
            )

        duration = distance_segment.distance_m / speed

        if not math.isfinite(duration):
            raise ValueError(
                "Calculated segment duration is not finite."
            )

        segments.append(
            RouteSegmentDuration(
                start_sequence=distance_segment.start_sequence,
                end_sequence=distance_segment.end_sequence,
                distance_m=distance_segment.distance_m,
                planned_speed_m_s=speed,
                duration_s=duration,
            )
        )

    total_duration = sum(
        segment.duration_s for segment in segments
    )

    return MissionDurationReport(
        waypoint_count=len(mission.waypoints),
        segments=tuple(segments),
        total_duration_s=total_duration,
    )