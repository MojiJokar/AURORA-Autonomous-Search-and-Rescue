import pytest

from aurora.autonomy.mission_planning.battery import (
    estimate_battery_endurance,
)
from aurora.autonomy.mission_planning.waypoints import MissionPlan, MissionWaypoint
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


def test_calculates_usable_capacity():
    report = estimate_battery_endurance(
        mission=single_waypoint_mission(),
        battery_capacity_mah=5000,
        average_current_a=10,
        reserve_percent=20,
    )

    assert report.usable_capacity_mah == pytest.approx(4000)


def test_calculates_endurance():
    report = estimate_battery_endurance(
        mission=single_waypoint_mission(),
        battery_capacity_mah=5000,
        average_current_a=10,
        reserve_percent=20,
    )

    assert report.estimated_endurance_s == pytest.approx(1440)
    assert report.estimated_endurance_min == pytest.approx(24)


def test_mission_within_estimated_endurance(mission):
    report = estimate_battery_endurance(
        mission,
        battery_capacity_mah=100000,
        average_current_a=1,
        reserve_percent=20,
    )

    assert report.within_estimated_endurance is True
    assert report.status == "WITHIN_ESTIMATED_ENDURANCE"


def test_mission_exceeds_estimated_endurance(mission):
    report = estimate_battery_endurance(
        mission,
        battery_capacity_mah=100,
        average_current_a=100,
        reserve_percent=20,
    )

    assert report.within_estimated_endurance is False
    assert report.status == "EXCEEDS_ESTIMATED_ENDURANCE"


def test_calculates_estimated_consumption(mission):
    report = estimate_battery_endurance(
        mission,
        battery_capacity_mah=100000,
        average_current_a=10,
        reserve_percent=20,
    )

    expected = (
        10000 * report.estimated_mission_duration_s / 3600
    )

    assert report.estimated_consumption_mah == pytest.approx(expected)


def test_remaining_capacity_is_reported(mission):
    report = estimate_battery_endurance(
        mission,
        battery_capacity_mah=100000,
        average_current_a=10,
        reserve_percent=20,
    )

    assert report.remaining_capacity_mah == pytest.approx(
        report.usable_capacity_mah
        - report.estimated_consumption_mah
    )


def test_zero_reserve_is_allowed(mission):
    report = estimate_battery_endurance(
        mission,
        battery_capacity_mah=5000,
        average_current_a=10,
        reserve_percent=0,
    )

    assert report.usable_capacity_mah == 5000


@pytest.mark.parametrize(
    "capacity,current",
    [
        (0, 10),
        (-100, 10),
        (5000, 0),
        (5000, -1),
        (float("inf"), 10),
        (5000, float("nan")),
    ],
)
def test_rejects_invalid_capacity_or_current(mission, capacity, current):
    with pytest.raises(ValueError):
        estimate_battery_endurance(
            mission,
            battery_capacity_mah=capacity,
            average_current_a=current,
        )


@pytest.mark.parametrize(
    "reserve",
    [-1, 100, 101, float("inf"), float("nan")],
)
def test_rejects_invalid_reserve(mission, reserve):
    with pytest.raises(ValueError):
        estimate_battery_endurance(
            mission,
            battery_capacity_mah=5000,
            average_current_a=10,
            reserve_percent=reserve,
        )


def test_rejects_non_mission_input():
    with pytest.raises(TypeError):
        estimate_battery_endurance(
            None,
            battery_capacity_mah=5000,
            average_current_a=10,
        )


def single_waypoint_mission():
    waypoint = MissionWaypoint(
        sequence=1,
        latitude=49.8720,
        longitude=8.6500,
        altitude_m=30,
        speed_m_s=3,
        lane=1,
    )

    return MissionPlan(waypoints=(waypoint,))