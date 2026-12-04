from types import SimpleNamespace

import json
import pytest

from aurora.operator.mission_report import MissionReportBuilder


def make_result(
    track_id=4,
    priority="MEDIUM",
    confidence=0.9,
    score=0.65,
    observed=True,
    status="PERSON_CANDIDATE",
):
    track = SimpleNamespace(
        track_id=track_id,
        class_name="person",
        confidence=confidence,
        observed=observed,
    )
    assessment = SimpleNamespace(
        track_id=track_id,
        status=status,
        priority=priority,
        score=score,
        reasons=("Test assessment reason.",),
    )
    return SimpleNamespace(
        detections=[object()],
        tracks=[track],
        assessments=[assessment],
    )


def test_empty_report_has_zero_counts():
    builder = MissionReportBuilder("input.mp4", "output.mp4")
    report = builder.to_dict()

    assert report["frames_processed"] == 0
    assert report["person_detections"] == 0
    assert report["unique_track_ids"] == 0


def test_add_frame_records_mission_counts():
    builder = MissionReportBuilder("input.mp4", "output.mp4")
    builder.add_frame(make_result(), 1)

    report = builder.to_dict()

    assert report["frames_processed"] == 1
    assert report["person_detections"] == 1
    assert report["unique_track_ids"] == 1
    assert report["observed_track_frame_assessments"] == 1
    assert report["priority_track_frames"]["MEDIUM"] == 1


def test_same_track_is_counted_once_as_unique_track():
    builder = MissionReportBuilder("input.mp4", "output.mp4")
    builder.add_frame(make_result(), 1)
    builder.add_frame(make_result(priority="HIGH", score=0.8), 2)

    report = builder.to_dict()
    track = report["tracks"][0]

    assert report["unique_track_ids"] == 1
    assert track["observed_frames"] == 2
    assert track["first_seen_frame"] == 1
    assert track["last_seen_frame"] == 2
    assert track["highest_priority"] == "HIGH"


def test_unobserved_track_is_not_added_to_candidate_summary():
    builder = MissionReportBuilder("input.mp4", "output.mp4")
    builder.add_frame(make_result(observed=False), 1)

    report = builder.to_dict()

    assert report["unique_track_ids"] == 0
    assert report["observed_track_frame_assessments"] == 0


def test_non_candidate_assessment_is_not_counted():
    builder = MissionReportBuilder("input.mp4", "output.mp4")
    builder.add_frame(make_result(status="NOT_VISIBLE"), 1)

    report = builder.to_dict()

    assert report["unique_track_ids"] == 0
    assert report["observed_track_frame_assessments"] == 0


def test_report_saves_valid_json(tmp_path):
    builder = MissionReportBuilder("input.mp4", "output.mp4")
    builder.add_frame(make_result(), 1)

    path = builder.save(tmp_path / "reports" / "mission.json")
    loaded = json.loads(path.read_text(encoding="utf-8"))

    assert loaded["frames_processed"] == 1
    assert loaded["tracks"][0]["track_id"] == 4


@pytest.mark.parametrize("frame_number", [0, -1, True, 1.5])
def test_invalid_frame_number_is_rejected(frame_number):
    builder = MissionReportBuilder("input.mp4", "output.mp4")

    with pytest.raises(ValueError):
        builder.add_frame(make_result(), frame_number)


def test_empty_video_paths_are_rejected():
    with pytest.raises(ValueError):
        MissionReportBuilder("", "output.mp4")


from aurora.autonomy.mission_planning.geofence import MissionGeofence
from aurora.autonomy.mission_planning.waypoints import MissionPlan
from aurora.geospatial.search_grid import SearchGridPlanner


def make_sample_mission():
    planner = SearchGridPlanner(
        southwest=(49.8720, 8.6500),
        northeast=(49.8730, 8.6520),
        lane_spacing_m=20,
        altitude_m=30,
        speed_m_s=3,
    )
    return MissionPlan.from_search_grid(planner)


def make_sample_geofence():
    return MissionGeofence(
        south_latitude=49.8710,
        west_longitude=8.6490,
        north_latitude=49.8740,
        east_longitude=8.6530,
        min_altitude_m=10,
        max_altitude_m=60,
    )


def test_planning_assessment_without_optional_inputs():
    builder = MissionReportBuilder("input.mp4", "output.mp4")
    builder.add_planning_assessment(make_sample_mission())
    assessment = builder.to_dict()["planning_assessment"]

    assert assessment["status"] == "NOT ASSESSED"
    assert assessment["boundary"]["status"] == "PASS"
    assert assessment["geofence"]["status"] == "NOT ASSESSED"
    assert assessment["battery"]["status"] == "NOT ASSESSED"
    assert assessment["execution_status"] == "PLANNED_NOT_EXECUTED"


def test_planning_assessment_with_all_inputs():
    builder = MissionReportBuilder("input.mp4", "output.mp4")
    builder.add_planning_assessment(
        make_sample_mission(),
        geofence=make_sample_geofence(),
        battery_capacity_mah=100000,
        average_current_a=1,
        reserve_percent=20,
    )
    assessment = builder.to_dict()["planning_assessment"]

    assert assessment["status"] == "PASS"
    assert assessment["boundary"]["status"] == "PASS"
    assert assessment["geofence"]["status"] == "PASS"
    assert assessment["battery"]["status"] == "WITHIN_ESTIMATED_ENDURANCE"
    assert assessment["route_distance"]["total_distance_m"] > 0
    assert assessment["duration"]["total_duration_s"] > 0


def test_planning_assessment_reports_geofence_failure():
    builder = MissionReportBuilder("input.mp4", "output.mp4")
    restrictive_geofence = MissionGeofence(
        south_latitude=49.8720,
        west_longitude=8.6500,
        north_latitude=49.8730,
        east_longitude=8.6520,
        min_altitude_m=40,
        max_altitude_m=60,
    )
    builder.add_planning_assessment(
        make_sample_mission(),
        geofence=restrictive_geofence,
    )
    assessment = builder.to_dict()["planning_assessment"]

    assert assessment["status"] == "FAIL"
    assert assessment["geofence"]["status"] == "FAIL"
    assert assessment["geofence"]["altitude_violation_sequences"]


def test_planning_assessment_rejects_non_mission():
    builder = MissionReportBuilder("input.mp4", "output.mp4")
    with pytest.raises(TypeError):
        builder.add_planning_assessment(None)


def test_planning_assessment_requires_battery_inputs_together():
    builder = MissionReportBuilder("input.mp4", "output.mp4")
    with pytest.raises(ValueError):
        builder.add_planning_assessment(
            make_sample_mission(),
            battery_capacity_mah=5000,
        )


def test_readiness_assessment_is_incomplete_when_inputs_are_missing():
    builder = MissionReportBuilder("input.mp4", "output.mp4")

    builder.add_readiness_assessment(make_sample_mission())

    report = builder.to_dict()
    assessment = report["readiness_assessment"]

    assert assessment["status"] == "INCOMPLETE"
    assert assessment["ready"] is False
    assert assessment["execution_status"] == "PLANNED_NOT_EXECUTED"
    assert report["planning_assessment"] is None


def test_readiness_assessment_can_pass_explicit_offline_checks():
    builder = MissionReportBuilder("input.mp4", "output.mp4")

    confirmations = {
        "airspace_reviewed": True,
        "weather_reviewed": True,
        "obstacles_reviewed": True,
        "aircraft_inspected": True,
        "emergency_plan_reviewed": True,
    }

    result = builder.add_readiness_assessment(
        make_sample_mission(),
        geofence=make_sample_geofence(),
        battery_capacity_mah=100000,
        average_current_a=1,
        reserve_percent=20,
        operator_confirmations=confirmations,
        require_live_telemetry=False,
    )

    report = builder.to_dict()

    assert result.status == "READY"
    assert report["readiness_assessment"]["status"] == "READY"
    assert report["readiness_assessment"]["ready"] is True
    assert report["readiness_assessment"]["execution_status"] == (
        "PLANNED_NOT_EXECUTED"
    )
    assert report["planning_assessment"] is None


def test_readiness_assessment_rejects_invalid_mission():
    builder = MissionReportBuilder("input.mp4", "output.mp4")

    with pytest.raises(TypeError):
        builder.add_readiness_assessment(None)
