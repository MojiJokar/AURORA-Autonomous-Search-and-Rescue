"""Offline altitude and geofence validation for planned missions."""

from dataclasses import dataclass
import math

from aurora.autonomy.mission_planning.waypoints import MissionPlan


def _finite_number(value, name):
    """Return a finite float or raise ValueError."""
    if isinstance(value, bool):
        raise ValueError(f"{name} must be numeric.")

    try:
        result = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be numeric.")

    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite.")

    return result


@dataclass(frozen=True)
class MissionGeofence:
    """User-defined rectangular horizontal and relative-altitude limits."""

    south_latitude: float
    west_longitude: float
    north_latitude: float
    east_longitude: float
    min_altitude_m: float
    max_altitude_m: float

    def __post_init__(self):
        names = (
            "south_latitude",
            "west_longitude",
            "north_latitude",
            "east_longitude",
            "min_altitude_m",
            "max_altitude_m",
        )

        for name in names:
            value = _finite_number(getattr(self, name), name)
            object.__setattr__(self, name, value)

        if not -90 <= self.south_latitude <= 90:
            raise ValueError("south_latitude must be between -90 and 90.")

        if not -90 <= self.north_latitude <= 90:
            raise ValueError("north_latitude must be between -90 and 90.")

        if not -180 <= self.west_longitude <= 180:
            raise ValueError("west_longitude must be between -180 and 180.")

        if not -180 <= self.east_longitude <= 180:
            raise ValueError("east_longitude must be between -180 and 180.")

        if self.south_latitude >= self.north_latitude:
            raise ValueError("north_latitude must be greater than south_latitude.")

        if self.west_longitude >= self.east_longitude:
            raise ValueError("east_longitude must be greater than west_longitude.")

        if self.min_altitude_m < 0:
            raise ValueError("min_altitude_m cannot be negative.")

        if self.max_altitude_m <= self.min_altitude_m:
            raise ValueError("max_altitude_m must exceed min_altitude_m.")


@dataclass(frozen=True)
class GeofenceValidationReport:
    """Result of checking planned waypoints against a geofence."""

    passed: bool
    waypoint_count: int
    checked_waypoint_count: int
    horizontal_violation_sequences: tuple
    altitude_violation_sequences: tuple

    @property
    def status(self):
        return "PASS" if self.passed else "FAIL"

    def to_dict(self):
        return {
            "status": self.status,
            "passed": self.passed,
            "waypoint_count": self.waypoint_count,
            "checked_waypoint_count": self.checked_waypoint_count,
            "horizontal_violation_sequences": list(
                self.horizontal_violation_sequences
            ),
            "altitude_violation_sequences": list(
                self.altitude_violation_sequences
            ),
            "execution_status": "PLANNED_NOT_EXECUTED",
            "limitations": [
                "Geofence limits are supplied by the user",
                "Altitude is relative to planned mission home",
                "Terrain elevation is not modelled",
                "Airspace restrictions are not checked",
                "Obstacles and terrain clearance are not checked",
                "This validation does not establish flight safety",
                "No aircraft commands are sent",
            ],
        }


def validate_mission_geofence(mission, geofence):
    """Check all mission waypoints against horizontal and altitude limits."""

    if not isinstance(mission, MissionPlan):
        raise TypeError("mission must be a MissionPlan.")

    if not isinstance(geofence, MissionGeofence):
        raise TypeError("geofence must be a MissionGeofence.")

    horizontal_violations = []
    altitude_violations = []

    for waypoint in mission.waypoints:
        inside_horizontal = (
            geofence.south_latitude
            <= waypoint.latitude
            <= geofence.north_latitude
            and geofence.west_longitude
            <= waypoint.longitude
            <= geofence.east_longitude
        )

        inside_altitude = (
            geofence.min_altitude_m
            <= waypoint.altitude_m
            <= geofence.max_altitude_m
        )

        if not inside_horizontal:
            horizontal_violations.append(waypoint.sequence)

        if not inside_altitude:
            altitude_violations.append(waypoint.sequence)

    passed = not horizontal_violations and not altitude_violations

    return GeofenceValidationReport(
        passed=passed,
        waypoint_count=len(mission.waypoints),
        checked_waypoint_count=len(mission.waypoints),
        horizontal_violation_sequences=tuple(horizontal_violations),
        altitude_violation_sequences=tuple(altitude_violations),
    )