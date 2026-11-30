import pytest

from aurora.autonomy.mission_planning.safety import (
    validate_mission_boundary,
)
from aurora.autonomy.mission_planning.waypoints import (
    MissionPlan,
    MissionWaypoint,
)
from aurora.geospatial.search_grid import SearchGridPlanner


@pytest.fixture
def mission():
    planner = SearchGridPlanner(
        southwest=(49.8720, 8.6500),
        northeast=(49.8730, 8.6520),
        lane_spacing_m=20,
        altitude_m=30,
        speed_m_s=3,
    )

    return MissionPlan.from_search_grid(planner)


def test_valid_search_grid_passes_boundary_validation(mission):
    report = validate_mission_boundary(mission)

    assert report.passed is True
    assert report.status == "PASS"
    assert report.waypoint_count == len(mission.waypoints)
    assert report.checked_waypoint_count == len(mission.waypoints)
    assert report.out_of_bounds_sequences == ()
    assert report.errors == ()


def test_waypoint_outside_boundary_fails():
    waypoint = MissionWaypoint(
        sequence=1,
        latitude=49.8740,
        longitude=8.6510,
        altitude_m=30,
        speed_m_s=3,
        lane=1,
    )

    mission = MissionPlan(
        waypoints=(waypoint,),
        search_area={
            "southwest": {
                "latitude": 49.8720,
                "longitude": 8.6500,
            },
            "northeast": {
                "latitude": 49.8730,
                "longitude": 8.6520,
            },
        },
    )

    report = validate_mission_boundary(mission)

    assert report.passed is False
    assert report.status == "FAIL"
    assert report.out_of_bounds_sequences == (1,)


def test_boundary_edges_are_inside():
    waypoint = MissionWaypoint(
        sequence=1,
        latitude=49.8720,
        longitude=8.6500,
        altitude_m=30,
        speed_m_s=3,
        lane=1,
    )

    mission = MissionPlan(
        waypoints=(waypoint,),
        search_area={
            "southwest": {
                "latitude": 49.8720,
                "longitude": 8.6500,
            },
            "northeast": {
                "latitude": 49.8730,
                "longitude": 8.6520,
            },
        },
    )

    report = validate_mission_boundary(mission)

    assert report.passed is True


def test_missing_search_area_fails(mission):
    invalid_mission = MissionPlan(
        waypoints=mission.waypoints,
        search_area=None,
    )

    report = validate_mission_boundary(invalid_mission)

    assert report.passed is False
    assert report.checked_waypoint_count == 0
    assert report.errors


def test_reversed_boundary_fails(mission):
    invalid_mission = MissionPlan(
        waypoints=mission.waypoints,
        search_area={
            "southwest": {
                "latitude": 49.8730,
                "longitude": 8.6500,
            },
            "northeast": {
                "latitude": 49.8720,
                "longitude": 8.6520,
            },
        },
    )

    report = validate_mission_boundary(invalid_mission)

    assert report.passed is False
    assert "north latitude" in report.errors[0]


def test_invalid_boundary_coordinate_fails(mission):
    invalid_mission = MissionPlan(
        waypoints=mission.waypoints,
        search_area={
            "southwest": {
                "latitude": 95,
                "longitude": 8.6500,
            },
            "northeast": {
                "latitude": 49.8730,
                "longitude": 8.6520,
            },
        },
    )

    report = validate_mission_boundary(invalid_mission)

    assert report.passed is False
    assert report.errors


def test_report_serialization(mission):
    report = validate_mission_boundary(mission)
    data = report.to_dict()

    assert data["status"] == "PASS"
    assert data["passed"] is True
    assert data["execution_status"] == "PLANNED_NOT_EXECUTED"


def test_rejects_non_mission_input():
    with pytest.raises(TypeError):
        validate_mission_boundary(None)