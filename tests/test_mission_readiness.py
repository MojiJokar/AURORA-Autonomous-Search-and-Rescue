import pytest

from aurora.autonomy.mission_planning.geofence import MissionGeofence
from aurora.autonomy.mission_planning.readiness import (
    REQUIRED_OPERATOR_CONFIRMATIONS,
    assess_mission_readiness,
)
from aurora.autonomy.mission_planning.waypoints import MissionPlan, MissionWaypoint
from aurora.telemetry.models import TelemetrySnapshot


@pytest.fixture
def mission():
    waypoints = (
        MissionWaypoint(
            sequence=1, latitude=49.8722, longitude=8.6502,
            altitude_m=30, speed_m_s=3, lane=1,
        ),
        MissionWaypoint(
            sequence=2, latitude=49.8728, longitude=8.6518,
            altitude_m=30, speed_m_s=3, lane=1,
        ),
    )
    return MissionPlan(
        waypoints=waypoints,
        search_area={
            "southwest": {"latitude": 49.8720, "longitude": 8.6500},
            "northeast": {"latitude": 49.8730, "longitude": 8.6520},
        },
    )


@pytest.fixture
def geofence():
    return MissionGeofence(
        south_latitude=49.8720, west_longitude=8.6500,
        north_latitude=49.8730, east_longitude=8.6520,
        min_altitude_m=10, max_altitude_m=60,
    )


@pytest.fixture
def confirmations():
    return {name: True for name in REQUIRED_OPERATOR_CONFIRMATIONS}


@pytest.fixture
def live_telemetry():
    return TelemetrySnapshot(
        latitude=49.8725, longitude=8.6510, altitude_m=120,
        relative_altitude_m=30, ground_speed_m_s=0, heading_deg=90,
        armed=False, flight_mode="STABILIZE", gps_fix_type=3,
        satellites_visible=10, source="mavlink:udp",
    )


def assess_complete(mission, geofence, confirmations, live_telemetry, **kwargs):
    kwargs.setdefault("telemetry_age_seconds", 0.5)
    return assess_mission_readiness(
        mission,
        geofence=geofence,
        battery_capacity_mah=100000,
        average_current_a=1,
        operator_confirmations=confirmations,
        telemetry_snapshot=live_telemetry,
        **kwargs,
    )


def test_complete_checks_report_ready(mission, geofence, confirmations, live_telemetry):
    report = assess_complete(mission, geofence, confirmations, live_telemetry)
    assert report.status == "READY"
    assert report.to_dict()["ready"] is True
    assert report.to_dict()["execution_status"] == "PLANNED_NOT_EXECUTED"
    assert all(c.status == "PASS" for c in report.checks if c.required)


def test_missing_inputs_report_incomplete(mission):
    assert assess_mission_readiness(mission).status == "INCOMPLETE"


def test_failed_geofence_reports_not_ready(mission, confirmations, live_telemetry):
    outside = MissionGeofence(
        south_latitude=49.8726, west_longitude=8.6500,
        north_latitude=49.8730, east_longitude=8.6520,
        min_altitude_m=10, max_altitude_m=60,
    )
    report = assess_complete(mission, outside, confirmations, live_telemetry)
    assert report.status == "NOT_READY"


def test_insufficient_battery_reports_not_ready(mission, geofence, confirmations, live_telemetry):
    report = assess_mission_readiness(
        mission, geofence=geofence, battery_capacity_mah=1,
        average_current_a=100, operator_confirmations=confirmations,
        telemetry_snapshot=live_telemetry, telemetry_age_seconds=0.5,
    )
    assert report.status == "NOT_READY"


def test_missing_confirmations_report_incomplete(mission, geofence, live_telemetry):
    report = assess_mission_readiness(
        mission, geofence=geofence, battery_capacity_mah=100000,
        average_current_a=1, telemetry_snapshot=live_telemetry,
        telemetry_age_seconds=0.5,
    )
    assert report.status == "INCOMPLETE"


def test_rejected_confirmation_reports_not_ready(mission, geofence, confirmations, live_telemetry):
    confirmations["weather_reviewed"] = False
    report = assess_complete(mission, geofence, confirmations, live_telemetry)
    assert report.status == "NOT_READY"


def test_stale_telemetry_reports_not_ready(mission, geofence, confirmations, live_telemetry):
    report = assess_complete(
        mission, geofence, confirmations, live_telemetry,
        telemetry_age_seconds=4.0,
    )
    assert report.status == "NOT_READY"


def test_simulated_telemetry_is_not_live(mission, geofence, confirmations):
    simulated = TelemetrySnapshot(
        latitude=49.8725, longitude=8.6510,
        armed=False, gps_fix_type=3, source="simulated",
    )
    report = assess_mission_readiness(
        mission, geofence=geofence, battery_capacity_mah=100000,
        average_current_a=1, operator_confirmations=confirmations,
        telemetry_snapshot=simulated, telemetry_age_seconds=0.1,
    )
    assert report.status == "NOT_READY"


def test_telemetry_can_be_optional_when_explicitly_configured(mission, geofence, confirmations):
    report = assess_mission_readiness(
        mission, geofence=geofence, battery_capacity_mah=100000,
        average_current_a=1, operator_confirmations=confirmations,
        require_live_telemetry=False,
    )
    assert report.status == "READY"
    item = next(c for c in report.checks if c.name == "telemetry_freshness")
    assert item.status == "NOT_ASSESSED"
    assert item.required is False


def test_bad_gps_fix_reports_not_ready(mission, geofence, confirmations):
    bad_gps = TelemetrySnapshot(
        latitude=49.8725, longitude=8.6510,
        armed=False, gps_fix_type=2, source="mavlink:udp",
    )
    report = assess_mission_readiness(
        mission, geofence=geofence, battery_capacity_mah=100000,
        average_current_a=1, operator_confirmations=confirmations,
        telemetry_snapshot=bad_gps, telemetry_age_seconds=0.5,
    )
    assert report.status == "NOT_READY"


def test_armed_vehicle_reports_not_ready(mission, geofence, confirmations):
    armed = TelemetrySnapshot(
        latitude=49.8725, longitude=8.6510,
        armed=True, gps_fix_type=3, source="mavlink:udp",
    )
    report = assess_mission_readiness(
        mission, geofence=geofence, battery_capacity_mah=100000,
        average_current_a=1, operator_confirmations=confirmations,
        telemetry_snapshot=armed, telemetry_age_seconds=0.5,
    )
    assert report.status == "NOT_READY"


def test_rejects_non_mission():
    with pytest.raises(TypeError):
        assess_mission_readiness(None)


def test_rejects_unpaired_battery_inputs(mission):
    with pytest.raises(ValueError):
        assess_mission_readiness(mission, battery_capacity_mah=1000)


def test_rejects_invalid_telemetry_age(mission, geofence, confirmations, live_telemetry):
    with pytest.raises(ValueError):
        assess_mission_readiness(
            mission, geofence=geofence, battery_capacity_mah=100000,
            average_current_a=1, operator_confirmations=confirmations,
            telemetry_snapshot=live_telemetry, telemetry_age_seconds=-1,
        )


def test_report_includes_safety_limitations(mission):
    report = assess_mission_readiness(mission).to_dict()
    assert any("not flight authorization" in text for text in report["limitations"])
