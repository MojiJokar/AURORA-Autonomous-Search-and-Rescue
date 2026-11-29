import pytest

from aurora.autonomy.mission_planning.waypoints import (
    MissionPlan,
    MissionWaypoint,
)
from aurora.autonomy.mission_planning.export import (
    MAV_FRAME_GLOBAL,
    MAV_FRAME_GLOBAL_RELATIVE_ALT,
    MAV_FRAME_MISSION,
    MAV_CMD_NAV_WAYPOINT,
    MAV_CMD_DO_CHANGE_SPEED,
    MissionHome,
    export_qgc_wpl,
)
from aurora.geospatial.search_grid import SearchGridPlanner


@pytest.fixture
def mission_plan():
    grid = SearchGridPlanner(
        southwest=(49.8720, 8.6500),
        northeast=(49.8730, 8.6520),
        lane_spacing_m=20,
        altitude_m=30,
        speed_m_s=3,
    )
    return MissionPlan.from_search_grid(grid)


@pytest.fixture
def home():
    return MissionHome(49.8710, 8.6490, 120.0)


def export_file(tmp_path, mission_plan, home, frame=3):
    output = tmp_path / "mission.waypoints"
    export_qgc_wpl(mission_plan, output, home, frame)
    return output


def read_rows(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "QGC WPL 110"
    return [line.split("\t") for line in lines[1:]]


def make_mission_with_speeds(speeds):
    waypoints = tuple(
        MissionWaypoint(
            sequence=index,
            latitude=49.8720 + index * 0.0001,
            longitude=8.6500 + index * 0.0001,
            altitude_m=30.0 + index,
            speed_m_s=speed,
            lane=1,
        )
        for index, speed in enumerate(speeds, start=1)
    )

    return MissionPlan(waypoints=waypoints)


def test_export_creates_qgc_wpl_file(tmp_path, mission_plan, home):
    output = export_file(tmp_path, mission_plan, home)

    assert output.exists()
    assert output.read_text(encoding="utf-8").startswith(
        "QGC WPL 110\n"
    )


def test_every_row_has_twelve_columns(tmp_path, mission_plan, home):
    rows = read_rows(export_file(tmp_path, mission_plan, home))

    assert all(len(row) == 12 for row in rows)


def test_export_contains_home_row(tmp_path, mission_plan, home):
    rows = read_rows(export_file(tmp_path, mission_plan, home))
    home_row = rows[0]

    assert home_row[0] == "0"
    assert home_row[1] == "1"
    assert home_row[2] == "0"
    assert home_row[3] == "16"
    assert float(home_row[8]) == pytest.approx(home.latitude)
    assert float(home_row[9]) == pytest.approx(home.longitude)
    assert float(home_row[10]) == pytest.approx(home.altitude_m)


def test_export_contains_all_navigation_waypoints(
    tmp_path, mission_plan, home
):
    rows = read_rows(export_file(tmp_path, mission_plan, home))

    navigation_rows = [
        row for row in rows if int(row[3]) == MAV_CMD_NAV_WAYPOINT
    ]

    # Includes the home row plus all planned waypoints.
    assert len(navigation_rows) == len(mission_plan.waypoints) + 1


def test_export_mission_item_sequences_are_contiguous(
    tmp_path, mission_plan, home
):
    rows = read_rows(export_file(tmp_path, mission_plan, home))

    sequences = [int(row[0]) for row in rows]

    assert sequences == list(range(len(rows)))


def test_export_contains_ground_speed_command(
    tmp_path, mission_plan, home
):
    rows = read_rows(export_file(tmp_path, mission_plan, home))

    speed_rows = [
        row for row in rows if int(row[3]) == MAV_CMD_DO_CHANGE_SPEED
    ]

    assert len(speed_rows) == 1
    assert speed_rows[0][2] == str(MAV_FRAME_MISSION)
    assert float(speed_rows[0][4]) == 1
    assert float(speed_rows[0][5]) == pytest.approx(3.0)


def test_speed_command_precedes_first_navigation_waypoint(
    tmp_path, mission_plan, home
):
    rows = read_rows(export_file(tmp_path, mission_plan, home))

    assert int(rows[1][3]) == MAV_CMD_DO_CHANGE_SPEED
    assert int(rows[2][3]) == MAV_CMD_NAV_WAYPOINT


def test_export_uses_relative_altitude_frame(
    tmp_path, mission_plan, home
):
    rows = read_rows(
        export_file(
            tmp_path,
            mission_plan,
            home,
            MAV_FRAME_GLOBAL_RELATIVE_ALT,
        )
    )

    navigation_rows = [
        row for row in rows[1:]
        if int(row[3]) == MAV_CMD_NAV_WAYPOINT
    ]

    assert all(int(row[2]) == 3 for row in navigation_rows)


def test_export_rejects_absolute_altitude_frame(
    tmp_path, mission_plan, home
):
    with pytest.raises(ValueError, match="HOME_RELATIVE"):
        export_qgc_wpl(
            mission_plan,
            tmp_path / "absolute.waypoints",
            home,
            MAV_FRAME_GLOBAL,
        )


def test_export_rejects_invalid_altitude_frame(
    tmp_path, mission_plan, home
):
    with pytest.raises(ValueError):
        export_qgc_wpl(
            mission_plan,
            tmp_path / "invalid.waypoints",
            home,
            10,
        )


def test_export_rejects_invalid_home_coordinates():
    with pytest.raises(ValueError):
        MissionHome(91, 8.65, 120)


def test_export_rejects_non_finite_home_altitude():
    with pytest.raises(ValueError):
        MissionHome(49.87, 8.65, float("nan"))


def test_export_rejects_wrong_mission_type(tmp_path, home):
    with pytest.raises(TypeError):
        export_qgc_wpl(
            {},
            tmp_path / "invalid.waypoints",
            home,
            3,
        )


def test_export_rejects_wrong_home_type(tmp_path, mission_plan):
    with pytest.raises(TypeError):
        export_qgc_wpl(
            mission_plan,
            tmp_path / "invalid.waypoints",
            {},
            3,
        )


def test_export_does_not_change_mission_status(
    tmp_path, mission_plan, home
):
    export_file(tmp_path, mission_plan, home)

    assert mission_plan.execution_status == "PLANNED_NOT_EXECUTED"


def test_export_emits_commands_when_speed_changes(tmp_path, home):
    plan = make_mission_with_speeds([3.0, 5.0, 3.0])

    rows = read_rows(export_file(tmp_path, plan, home))

    speed_rows = [
        row for row in rows
        if int(row[3]) == MAV_CMD_DO_CHANGE_SPEED
    ]

    assert [float(row[5]) for row in speed_rows] == [
        3.0,
        5.0,
        3.0,
    ]
@pytest.mark.parametrize("frame", [3.0, True])
def test_export_rejects_non_integer_altitude_frame(
    tmp_path, mission_plan, home, frame
):
    with pytest.raises(ValueError):
        export_qgc_wpl(
            mission_plan,
            tmp_path / "invalid_frame.waypoints",
            home,
            frame,
        )

def test_export_does_not_repeat_unchanged_speed(tmp_path, home):
    plan = make_mission_with_speeds([3.0, 3.0, 3.0])

    rows = read_rows(export_file(tmp_path, plan, home))

    speed_rows = [
        row for row in rows
        if int(row[3]) == MAV_CMD_DO_CHANGE_SPEED
    ]

    assert len(speed_rows) == 1
    assert float(speed_rows[0][5]) == pytest.approx(3.0)


def test_export_preserves_waypoint_data_and_sequence_numbers(
    tmp_path, home
):
    plan = make_mission_with_speeds([3.0, 5.0, 3.0])

    rows = read_rows(export_file(tmp_path, plan, home))

    assert [int(row[0]) for row in rows] == list(range(len(rows)))

    navigation_rows = [
        row for row in rows[1:]
        if int(row[3]) == MAV_CMD_NAV_WAYPOINT
    ]

    assert len(navigation_rows) == 3

    for row, waypoint in zip(navigation_rows, plan.waypoints):
        assert float(row[8]) == pytest.approx(waypoint.latitude)
        assert float(row[9]) == pytest.approx(waypoint.longitude)
        assert float(row[10]) == pytest.approx(waypoint.altitude_m)
