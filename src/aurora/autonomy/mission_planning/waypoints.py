"""Validated mission waypoint models for simulation-first planning."""

from copy import deepcopy
from dataclasses import dataclass
import math

from aurora.geospatial.coordinates import validate_coordinates


@dataclass(frozen=True)
class MissionWaypoint:
    """One validated waypoint in an ordered mission plan.

    altitude_m is measured in metres above the planned mission home
    position. It is not height above ground level (AGL).
    """

    sequence: int
    latitude: float
    longitude: float
    altitude_m: float
    speed_m_s: float
    lane: int
    turnaround: bool = False

    def __post_init__(self):
        if isinstance(self.sequence, bool) or not isinstance(self.sequence, int):
            raise ValueError("Waypoint sequence must be an integer.")
        if self.sequence < 1:
            raise ValueError("Waypoint sequence must be at least 1.")

        if isinstance(self.lane, bool) or not isinstance(self.lane, int):
            raise ValueError("Waypoint lane must be an integer.")
        if self.lane < 1:
            raise ValueError("Waypoint lane must be at least 1.")

        if not isinstance(self.turnaround, bool):
            raise ValueError("turnaround must be a boolean.")

        numeric_fields = (
            "latitude",
            "longitude",
            "altitude_m",
            "speed_m_s",
        )

        for field_name in numeric_fields:
            value = getattr(self, field_name)

            if isinstance(value, bool):
                raise ValueError(f"{field_name} must be numeric.")

            try:
                value = float(value)
            except (TypeError, ValueError):
                raise ValueError(f"{field_name} must be numeric.")

            if not math.isfinite(value):
                raise ValueError(f"{field_name} must be finite.")

            object.__setattr__(self, field_name, value)

        validate_coordinates(self.latitude, self.longitude)

        if self.altitude_m <= 0:
            raise ValueError("Waypoint altitude must be positive.")
        if self.speed_m_s <= 0:
            raise ValueError("Waypoint speed must be positive.")

    @classmethod
    def from_dict(cls, data):
        """Create a waypoint from a search-grid waypoint dictionary."""
        return cls(
            sequence=data["sequence"],
            latitude=data["latitude"],
            longitude=data["longitude"],
            altitude_m=data["altitude_m"],
            speed_m_s=data["speed_m_s"],
            lane=data["lane"],
            turnaround=data["turnaround"],
        )

    def to_dict(self):
        """Return a JSON-compatible waypoint dictionary."""
        return {
            "sequence": self.sequence,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "altitude_m": self.altitude_m,
            "speed_m_s": self.speed_m_s,
            "lane": self.lane,
            "turnaround": self.turnaround,
        }


@dataclass(frozen=True)
class MissionPlan:
    """An ordered, validated mission plan that has not been executed.

    Waypoint altitudes use the HOME_RELATIVE reference: metres above
    the explicitly defined mission home position, not AGL.
    """

    waypoints: tuple
    planner: str = "rectangular_lawnmower"
    execution_status: str = "PLANNED_NOT_EXECUTED"
    search_area: dict = None
    settings: dict = None

    def __post_init__(self):
        waypoints = tuple(self.waypoints)

        if not waypoints:
            raise ValueError("A mission plan must contain at least one waypoint.")

        if not all(isinstance(item, MissionWaypoint) for item in waypoints):
            raise ValueError(
                "All mission plan entries must be MissionWaypoint objects."
            )

        expected_sequences = list(range(1, len(waypoints) + 1))
        actual_sequences = [item.sequence for item in waypoints]

        if actual_sequences != expected_sequences:
            raise ValueError(
                "Waypoint sequences must start at 1 and be contiguous."
            )

        if self.execution_status != "PLANNED_NOT_EXECUTED":
            raise ValueError("Mission plans must remain PLANNED_NOT_EXECUTED.")

        if not isinstance(self.planner, str) or not self.planner:
            raise ValueError("Planner name must be a non-empty string.")

        object.__setattr__(self, "waypoints", waypoints)
        object.__setattr__(self, "search_area", deepcopy(self.search_area))
        object.__setattr__(self, "settings", deepcopy(self.settings))

    @classmethod
    def from_search_grid(cls, search_grid):
        """Convert an existing SearchGridPlanner into a MissionPlan."""
        grid_data = search_grid.to_dict()

        mission_waypoints = tuple(
            MissionWaypoint.from_dict(item)
            for item in grid_data["waypoints"]
        )

        return cls(
            waypoints=mission_waypoints,
            planner=grid_data["planner"],
            execution_status="PLANNED_NOT_EXECUTED",
            search_area=grid_data["search_area"],
            settings=grid_data["settings"],
        )

    def to_dict(self):
        """Return the complete mission plan as a JSON-compatible dictionary."""
        return {
            "schema_version": 1,
            "planner": self.planner,
            "execution_status": self.execution_status,
            "altitude_reference": "HOME_RELATIVE",
            "search_area": deepcopy(self.search_area),
            "settings": deepcopy(self.settings),
            "waypoint_count": len(self.waypoints),
            "waypoints": [
                waypoint.to_dict()
                for waypoint in self.waypoints
            ],
            "limitations": [
                "Mission plan is for inspection and validation only",
                "No mission is uploaded to an aircraft",
                "No aircraft commands are sent",
                "No airspace, obstacle, terrain, or geofence validation",
                "No battery or endurance validation",
                "Waypoints are planning estimates, not flight authorization",
            ],
        }