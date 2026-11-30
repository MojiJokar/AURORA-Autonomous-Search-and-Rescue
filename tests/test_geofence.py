import pytest

from aurora.autonomy.mission_planning.geofence import (
    MissionGeofence,
    validate_mission_geofence,
)
from aurora.autonomy.mission_planning.waypoints import (
    MissionPlan,
    MissionWaypoint,
)


@pytest.fixture
def geofence():
    return MissionGeofence(
        south_latitude=49.8700,
        west_longitude=8.6400,
        north_latitude=49.8800,
        east_longitude=8.6600,
        min_altitude_m=10,
        max_altitude_m=50,
    )


def make_mission(latitude=49.8750, longitude=8.6500, altitude=30):
    waypoint = MissionWaypoint(
        sequence=1,
        latitude=latitude,
        longitude=longitude,
        altitude_m=altitude,
        speed_m_s=3,
        lane=1,
    )

    return MissionPlan(waypoints=(waypoint,))


def test_waypoint_inside_geofence_passes(geofence):
    report = validate_mission_geofence(
        make_mission(),
        geofence,
    )

    assert report.passed is True
    assert report.status == "PASS"
    assert report.checked_waypoint_count == 1


def test_boundary_edges_are_inclusive(geofence):
    mission = make_mission(
        latitude=49.8700,
        longitude=8.6400,
        altitude=10,
    )

    report = validate_mission_geofence(mission, geofence)

    assert report.passed is True


def test_north_east_boundary_edges_are_inclusive(geofence):
    mission = make_mission(
        latitude=49.8800,
        longitude=8.6600,
        altitude=50,
    )

    report = validate_mission_geofence(mission, geofence)

    assert report.passed is True


def test_detects_latitude_violation(geofence):
    mission = make_mission(latitude=49.8900)

    report = validate_mission_geofence(mission, geofence)

    assert report.passed is False
    assert report.horizontal_violation_sequences == (1,)


def test_detects_longitude_violation(geofence):
    mission = make_mission(longitude=8.6700)

    report = validate_mission_geofence(mission, geofence)

    assert report.passed is False
    assert report.horizontal_violation_sequences == (1,)


def test_detects_altitude_below_minimum(geofence):
    mission = make_mission(altitude=5)

    report = validate_mission_geofence(mission, geofence)

    assert report.passed is False
    assert report.altitude_violation_sequences == (1,)


def test_detects_altitude_above_maximum(geofence):
    mission = make_mission(altitude=60)

    report = validate_mission_geofence(mission, geofence)

    assert report.passed is False
    assert report.altitude_violation_sequences == (1,)


def test_reports_horizontal_and_altitude_violations(geofence):
    mission = make_mission(
        latitude=49.8900,
        altitude=60,
    )

    report = validate_mission_geofence(mission, geofence)

    assert report.horizontal_violation_sequences == (1,)
    assert report.altitude_violation_sequences == (1,)


def test_report_serialization(geofence):
    report = validate_mission_geofence(make_mission(), geofence)
    data = report.to_dict()

    assert data["status"] == "PASS"
    assert data["execution_status"] == "PLANNED_NOT_EXECUTED"
    assert "Airspace restrictions are not checked" in data["limitations"]


def test_rejects_invalid_mission(geofence):
    with pytest.raises(TypeError):
        validate_mission_geofence(None, geofence)


def test_rejects_invalid_geofence():
    with pytest.raises(TypeError):
        validate_mission_geofence(make_mission(), None)


@pytest.mark.parametrize(
    "values",
    [
        (49.88, 8.64, 49.87, 8.66, 10, 50),
        (49.87, 8.66, 49.88, 8.64, 10, 50),
        (49.87, 8.64, 49.88, 8.66, -1, 50),
        (49.87, 8.64, 49.88, 8.66, 10, 10),
        (float("nan"), 8.64, 49.88, 8.66, 10, 50),
    ],
)
def test_rejects_invalid_geofence_limits(values):
    with pytest.raises(ValueError):
        MissionGeofence(*values)