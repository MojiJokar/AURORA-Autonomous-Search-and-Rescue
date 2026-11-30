"""Offline mission boundary and waypoint safety validation."""

from dataclasses import dataclass
import math

from aurora.autonomy.mission_planning.waypoints import MissionPlan
from aurora.geospatial.coordinates import validate_coordinates


@dataclass(frozen=True)
class MissionSafetyReport:
    """Immutable result of mission boundary validation."""

    passed: bool
    waypoint_count: int
    checked_waypoint_count: int
    out_of_bounds_sequences: tuple = ()
    errors: tuple = ()

    @property
    def status(self):
        return "PASS" if self.passed else "FAIL"

    def to_dict(self):
        return {
            "status": self.status,
            "passed": self.passed,
            "waypoint_count": self.waypoint_count,
            "checked_waypoint_count": self.checked_waypoint_count,
            "out_of_bounds_sequences": list(
                self.out_of_bounds_sequences
            ),
            "errors": list(self.errors),
            "execution_status": "PLANNED_NOT_EXECUTED",
        }


def _read_boundary_point(area, name):
    """Read and validate one boundary corner."""
    point = area.get(name)

    if not isinstance(point, dict):
        raise ValueError(
            f"Search area must contain a valid '{name}' point."
        )

    values = []

    for field in ("latitude", "longitude"):
        value = point.get(field)

        if isinstance(value, bool):
            raise ValueError(
                f"{name}.{field} must be numeric."
            )

        try:
            value = float(value)
        except (TypeError, ValueError):
            raise ValueError(
                f"{name}.{field} must be numeric."
            )

        if not math.isfinite(value):
            raise ValueError(
                f"{name}.{field} must be finite."
            )

        values.append(value)

    latitude, longitude = values

    validate_coordinates(latitude, longitude)

    return latitude, longitude


def validate_mission_boundary(mission):
    """Validate the rectangular boundary and all mission waypoints.

    The search area is interpreted as a non-antimeridian-crossing,
    latitude/longitude-aligned rectangle.

    This is a geometric planning check only. It does not validate
    airspace, terrain, obstacles, altitude clearance, or flight safety.
    """
    if not isinstance(mission, MissionPlan):
        raise TypeError("mission must be a MissionPlan.")

    waypoint_count = len(mission.waypoints)

    try:
        area = mission.search_area

        if not isinstance(area, dict):
            raise ValueError(
                "Mission does not contain a valid search area."
            )

        southwest = _read_boundary_point(area, "southwest")
        northeast = _read_boundary_point(area, "northeast")

        south, west = southwest
        north, east = northeast

        if north <= south:
            raise ValueError(
                "Search boundary north latitude must exceed south latitude."
            )

        if east <= west:
            raise ValueError(
                "Search boundary east longitude must exceed west longitude. "
                "Antimeridian-crossing boundaries are not supported."
            )

    except ValueError as exc:
        return MissionSafetyReport(
            passed=False,
            waypoint_count=waypoint_count,
            checked_waypoint_count=0,
            errors=(str(exc),),
        )

    out_of_bounds = []

    for waypoint in mission.waypoints:
        inside = (
            south <= waypoint.latitude <= north
            and west <= waypoint.longitude <= east
        )

        if not inside:
            out_of_bounds.append(waypoint.sequence)

    errors = ()

    if out_of_bounds:
        errors = (
            "One or more waypoints are outside the search boundary.",
        )

    return MissionSafetyReport(
        passed=not out_of_bounds,
        waypoint_count=waypoint_count,
        checked_waypoint_count=waypoint_count,
        out_of_bounds_sequences=tuple(out_of_bounds),
        errors=errors,
    )