import pytest

from aurora.autonomy.mission_planning.waypoints import (
    MissionPlan,
    MissionWaypoint,
)
from aurora.geospatial.search_grid import SearchGridPlanner


@pytest.fixture
def search_grid():
    return SearchGridPlanner(
        southwest=(49.8720, 8.6500),
        northeast=(49.8730, 8.6520),
        lane_spacing_m=20,
        altitude_m=30,
        speed_m_s=3,
    )


@pytest.fixture
def mission_plan(search_grid):
    return MissionPlan.from_search_grid(search_grid)


def test_waypoint_accepts_valid_values():
    waypoint = MissionWaypoint(
        sequence=1,
        latitude=49.8720,
        longitude=8.6500,
        altitude_m=30,
        speed_m_s=3,
        lane=1,
    )

    assert waypoint.sequence == 1
    assert waypoint.latitude == pytest.approx(49.8720)
    assert waypoint.altitude_m == 30
    assert waypoint.speed_m_s == 3


def test_waypoint_rejects_invalid_coordinates():
    with pytest.raises(ValueError):
        MissionWaypoint(1, 91, 8.65, 30, 3, 1)


def test_waypoint_rejects_non_positive_altitude():
    with pytest.raises(ValueError):
        MissionWaypoint(1, 49.87, 8.65, 0, 3, 1)


def test_waypoint_rejects_non_positive_speed():
    with pytest.raises(ValueError):
        MissionWaypoint(1, 49.87, 8.65, 30, -1, 1)


def test_waypoint_rejects_invalid_sequence():
    with pytest.raises(ValueError):
        MissionWaypoint(0, 49.87, 8.65, 30, 3, 1)


def test_mission_plan_converts_search_grid(search_grid, mission_plan):
    grid_data = search_grid.to_dict()

    assert len(mission_plan.waypoints) == grid_data["waypoint_count"]
    assert mission_plan.waypoints[0].latitude == pytest.approx(
        grid_data["waypoints"][0]["latitude"]
    )
    assert mission_plan.waypoints[0].longitude == pytest.approx(
        grid_data["waypoints"][0]["longitude"]
    )


def test_mission_plan_sequences_are_contiguous(mission_plan):
    sequences = [item.sequence for item in mission_plan.waypoints]

    assert sequences == list(range(1, len(sequences) + 1))


def test_mission_plan_preserves_lane_and_turnaround(mission_plan):
    assert mission_plan.waypoints[0].lane == 1
    assert mission_plan.waypoints[1].turnaround is True
    assert mission_plan.waypoints[-1].turnaround is False


def test_mission_plan_is_not_executed(mission_plan):
    assert mission_plan.execution_status == "PLANNED_NOT_EXECUTED"


def test_mission_plan_rejects_empty_waypoints():
    with pytest.raises(ValueError):
        MissionPlan(waypoints=())


def test_mission_plan_rejects_incorrect_sequence():
    first = MissionWaypoint(1, 49.87, 8.65, 30, 3, 1)
    third = MissionWaypoint(3, 49.88, 8.66, 30, 3, 2)

    with pytest.raises(ValueError):
        MissionPlan(waypoints=(first, third))


def test_mission_plan_serialization(mission_plan):
    data = mission_plan.to_dict()

    assert data["schema_version"] == 1
    assert data["execution_status"] == "PLANNED_NOT_EXECUTED"
    assert data["waypoint_count"] == len(mission_plan.waypoints)
    assert len(data["waypoints"]) == len(mission_plan.waypoints)
    assert "No aircraft commands are sent" in data["limitations"]