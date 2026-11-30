"""Offline route-distance calculations for planned missions."""

from dataclasses import dataclass
import math

from aurora.autonomy.mission_planning.waypoints import MissionPlan
from aurora.geospatial.coordinates import distance_m


@dataclass(frozen=True)
class RouteSegmentDistance:
    """Distance between two consecutive mission waypoints."""

    start_sequence: int
    end_sequence: int
    distance_m: float

    def to_dict(self):
        return {
            "start_sequence": self.start_sequence,
            "end_sequence": self.end_sequence,
            "distance_m": self.distance_m,
        }


@dataclass(frozen=True)
class RouteDistanceReport:
    """Calculated surface distances for a planned mission route."""

    waypoint_count: int
    segments: tuple
    total_distance_m: float

    @property
    def segment_count(self):
        return len(self.segments)

    @property
    def total_distance_km(self):
        return self.total_distance_m / 1000.0

    def to_dict(self):
        return {
            "status": "CALCULATED",
            "waypoint_count": self.waypoint_count,
            "segment_count": self.segment_count,
            "total_distance_m": self.total_distance_m,
            "total_distance_km": self.total_distance_km,
            "segments": [
                segment.to_dict() for segment in self.segments
            ],
            "execution_status": "PLANNED_NOT_EXECUTED",
            "limitations": [
                "Distances are approximate geographic surface distances",
                "Turns and actual aircraft flight paths are not modelled",
                "Climb and descent distances are not included",
                "Wind and other flight conditions are not included",
                "No aircraft commands are sent",
            ],
        }


def calculate_route_distance(mission):
    """Calculate distances between consecutive mission waypoints.

    This function performs offline calculations only. It does not
    connect to or send commands to an aircraft.
    """
    if not isinstance(mission, MissionPlan):
        raise TypeError("mission must be a MissionPlan.")

    segments = []

    for first, second in zip(
        mission.waypoints,
        mission.waypoints[1:],
    ):
        segment_distance = distance_m(
            first.latitude,
            first.longitude,
            second.latitude,
            second.longitude,
        )

        if not math.isfinite(segment_distance):
            raise ValueError("Calculated segment distance is not finite.")

        segments.append(
            RouteSegmentDistance(
                start_sequence=first.sequence,
                end_sequence=second.sequence,
                distance_m=segment_distance,
            )
        )

    total_distance = sum(
        segment.distance_m for segment in segments
    )

    return RouteDistanceReport(
        waypoint_count=len(mission.waypoints),
        segments=tuple(segments),
        total_distance_m=total_distance,
    )