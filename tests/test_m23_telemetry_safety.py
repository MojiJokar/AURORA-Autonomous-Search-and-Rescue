"""M23 simulated telemetry fault and recovery tests."""

from dataclasses import replace

import pytest

from aurora.telemetry.models import TelemetrySnapshot
from aurora.telemetry.safety import assess_telemetry_safety


@pytest.fixture
def healthy_snapshot():
    return TelemetrySnapshot(
        latitude=49.872,
        longitude=8.650,
        armed=False,
        flight_mode="STABILIZE",
        gps_fix_type=6,
        satellites_visible=10,
        battery_remaining_pct=85,
        battery_voltage_v=12.6,
        battery_current_a=0.0,
        sensor_health_ok=True,
        sensor_health_flags=0,
        source="mavlink:sitl",
    )


def check_status(report, name):
    return next(check.status for check in report.checks if check.name == name)


def test_healthy_live_telemetry_passes(healthy_snapshot):
    report = assess_telemetry_safety(healthy_snapshot, telemetry_status="LIVE")
    assert report.status == "OK"
    assert all(check.status == "PASS" for check in report.checks)


def test_stale_link_is_warning(healthy_snapshot):
    report = assess_telemetry_safety(healthy_snapshot, telemetry_status="STALE")
    assert report.status == "WARNING"
    assert check_status(report, "telemetry_link") == "WARNING"


def test_disconnected_link_is_alert(healthy_snapshot):
    report = assess_telemetry_safety(healthy_snapshot, telemetry_status="DISCONNECTED")
    assert report.status == "ALERT"
    assert check_status(report, "telemetry_link") == "FAIL"


def test_weak_gps_fix_is_alert(healthy_snapshot):
    report = assess_telemetry_safety(
        replace(healthy_snapshot, gps_fix_type=1), telemetry_status="LIVE"
    )
    assert report.status == "ALERT"
    assert check_status(report, "gps_fix") == "FAIL"


def test_low_battery_is_warning(healthy_snapshot):
    report = assess_telemetry_safety(
        replace(healthy_snapshot, battery_remaining_pct=15), telemetry_status="LIVE"
    )
    assert report.status == "WARNING"
    assert check_status(report, "battery") == "WARNING"


def test_critical_battery_is_alert(healthy_snapshot):
    report = assess_telemetry_safety(
        replace(healthy_snapshot, battery_remaining_pct=5), telemetry_status="LIVE"
    )
    assert report.status == "ALERT"
    assert check_status(report, "battery") == "FAIL"


def test_unhealthy_sensor_is_alert(healthy_snapshot):
    report = assess_telemetry_safety(
        replace(healthy_snapshot, sensor_health_ok=False, sensor_health_flags=4),
        telemetry_status="LIVE",
    )
    assert report.status == "ALERT"
    assert check_status(report, "sensor_health") == "FAIL"


def test_missing_data_is_incomplete_not_safe(healthy_snapshot):
    snapshot = replace(
        healthy_snapshot,
        gps_fix_type=None,
        battery_remaining_pct=None,
        sensor_health_ok=None,
    )
    report = assess_telemetry_safety(snapshot, telemetry_status="LIVE")
    assert report.status == "INCOMPLETE"
    assert check_status(report, "gps_fix") == "NOT_ASSESSED"
    assert check_status(report, "battery") == "NOT_ASSESSED"
    assert check_status(report, "sensor_health") == "NOT_ASSESSED"


def test_simulated_source_is_not_mislabeled_live(healthy_snapshot):
    report = assess_telemetry_safety(healthy_snapshot, telemetry_status="SIMULATED")
    assert report.status == "WARNING"
    assert check_status(report, "telemetry_link") == "WARNING"


def test_recovery_after_fault_returns_to_ok(healthy_snapshot):
    failed = assess_telemetry_safety(
        replace(healthy_snapshot, battery_remaining_pct=5),
        telemetry_status="DISCONNECTED",
    )
    recovered = assess_telemetry_safety(
        healthy_snapshot, telemetry_status="LIVE"
    )
    assert failed.status == "ALERT"
    assert recovered.status == "OK"


def test_report_discloses_software_only_scope(healthy_snapshot):
    report = assess_telemetry_safety(healthy_snapshot, telemetry_status="LIVE")
    assert "not flight authorization" in report.to_dict()["scope"]


def test_rejects_invalid_status_and_thresholds(healthy_snapshot):
    with pytest.raises(ValueError):
        assess_telemetry_safety(healthy_snapshot, telemetry_status="UNKNOWN")
    with pytest.raises(ValueError):
        assess_telemetry_safety(
            healthy_snapshot, telemetry_status="LIVE",
            low_battery_pct=5, critical_battery_pct=10,
        )
