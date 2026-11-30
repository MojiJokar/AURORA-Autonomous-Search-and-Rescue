import pytest

from aurora.autonomy.mission_planning.route_metrics import (
    calculate_route_distance,
)
from aurora.autonomy.mission_planning.waypoints import (
    MissionPlan,
    MissionWaypoint,
)
from aurora.geospatial.coordinates import distance_m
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


def test_calculates_all_route_segments(mission):
    report = calculate_route_distance(mission)

    assert report.waypoint_count == len(mission.waypoints)
    assert report.segment_count == len(mission.waypoints) - 1


def test_segment_distances_are_positive(mission):
    report = calculate_route_distance(mission)

    assert all(
        segment.distance_m > 0
        for segment in report.segments
    )


def test_segment_sequences_are_contiguous(mission):
    report = calculate_route_distance(mission)

    for index, segment in enumerate(report.segments):
        assert segment.start_sequence == index + 1
        assert segment.end_sequence == index + 2


def test_total_distance_is_sum_of_segments(mission):
    report = calculate_route_distance(mission)

    expected = sum(
        segment.distance_m for segment in report.segments
    )

    assert report.total_distance_m == pytest.approx(expected)


def test_kilometre_conversion(mission):
    report = calculate_route_distance(mission)

    assert report.total_distance_km == pytest.approx(
        report.total_distance_m / 1000
    )


def test_segment_uses_existing_geographic_distance_helper(mission):
    report = calculate_route_distance(mission)

    first = mission.waypoints[0]
    second = mission.waypoints[1]

    expected = distance_m(
        first.latitude,
        first.longitude,
        second.latitude,
        second.longitude,
    )

    assert report.segments[0].distance_m == pytest.approx(expected)


def test_single_waypoint_has_zero_route_distance():
    waypoint = MissionWaypoint(
        sequence=1,
        latitude=49.8720,
        longitude=8.6500,
        altitude_m=30,
        speed_m_s=3,
        lane=1,
    )

    mission = MissionPlan(waypoints=(waypoint,))
    report = calculate_route_distance(mission)

    assert report.waypoint_count == 1
    assert report.segment_count == 0
    assert report.total_distance_m == 0


def test_report_serialization(mission):
    report = calculate_route_distance(mission)
    data = report.to_dict()

    assert data["status"] == "CALCULATED"
    assert data["execution_status"] == "PLANNED_NOT_EXECUTED"
    assert data["segment_count"] == len(data["segments"])
    assert data["total_distance_m"] > 0
    assert data["limitations"]


def test_rejects_non_mission_input():
    with pytest.raises(TypeError):
        calculate_route_distance(None)