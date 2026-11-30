import pytest

from aurora.autonomy.mission_planning.duration import (
    estimate_mission_duration,
)
from aurora.autonomy.mission_planning.waypoints import (
    MissionPlan,
    MissionWaypoint,
)
from aurora.autonomy.mission_planning.route_metrics import (
    calculate_route_distance,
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


def test_duration_report_contains_all_route_segments(mission):
    report = estimate_mission_duration(mission)

    assert report.waypoint_count == len(mission.waypoints)
    assert len(report.segments) == len(mission.waypoints) - 1


def test_segment_duration_uses_distance_divided_by_speed(mission):
    report = estimate_mission_duration(mission)

    for segment in report.segments:
        expected = (
            segment.distance_m / segment.planned_speed_m_s
        )
        assert segment.duration_s == pytest.approx(expected)


def test_segment_uses_starting_waypoint_speed(mission):
    report = estimate_mission_duration(mission)

    for segment in report.segments:
        waypoint = mission.waypoints[
            segment.start_sequence - 1
        ]

        assert segment.planned_speed_m_s == waypoint.speed_m_s


def test_total_duration_is_sum_of_segments(mission):
    report = estimate_mission_duration(mission)

    expected = sum(
        segment.duration_s for segment in report.segments
    )

    assert report.total_duration_s == pytest.approx(expected)


def test_duration_unit_conversions(mission):
    report = estimate_mission_duration(mission)

    assert report.total_duration_min == pytest.approx(
        report.total_duration_s / 60
    )

    assert report.total_duration_h == pytest.approx(
        report.total_duration_s / 3600
    )


def test_duration_uses_route_distance_calculation(mission):
    duration_report = estimate_mission_duration(mission)
    distance_report = calculate_route_distance(mission)

    assert len(duration_report.segments) == distance_report.segment_count

    assert sum(
        segment.distance_m for segment in duration_report.segments
    ) == pytest.approx(distance_report.total_distance_m)


def test_single_waypoint_has_zero_duration():
    waypoint = MissionWaypoint(
        sequence=1,
        latitude=49.8720,
        longitude=8.6500,
        altitude_m=30,
        speed_m_s=3,
        lane=1,
    )

    mission = MissionPlan(waypoints=(waypoint,))
    report = estimate_mission_duration(mission)

    assert report.total_duration_s == 0
    assert report.total_duration_min == 0
    assert report.segments == ()


def test_report_serialization(mission):
    report = estimate_mission_duration(mission)
    data = report.to_dict()

    assert data["status"] == "ESTIMATED"
    assert data["execution_status"] == "PLANNED_NOT_EXECUTED"
    assert data["total_duration_s"] > 0
    assert data["limitations"]


def test_rejects_non_mission_input():
    with pytest.raises(TypeError):
        estimate_mission_duration(None)