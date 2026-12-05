"""Integration tests for telemetry freshness and safety assessment."""

from aurora.telemetry.health import (
    TelemetryHealthMonitor,
    classify_telemetry_source,
)
from aurora.telemetry.models import TelemetrySnapshot
from aurora.telemetry.safety import assess_telemetry_safety


def make_snapshot():
    return TelemetrySnapshot(
        latitude=49.872,
        longitude=8.650,
        gps_fix_type=6,
        battery_remaining_pct=85,
        sensor_health_ok=True,
        source="mavlink:sitl",
    )


def test_health_monitor_detects_live_stale_and_disconnected():
    monitor = TelemetryHealthMonitor(stale_after=3, disconnect_after=10)
    snapshot = make_snapshot()

    assert monitor.update(snapshot, now=100).value == "LIVE"
    assert monitor.get_status(now=104).value == "STALE"
    assert monitor.get_status(now=111).value == "DISCONNECTED"


def test_reconnected_telemetry_returns_to_live():
    monitor = TelemetryHealthMonitor(stale_after=3, disconnect_after=10)
    snapshot = make_snapshot()

    monitor.update(snapshot, now=100)
    assert monitor.get_status(now=111).value == "DISCONNECTED"

    assert monitor.update(snapshot, now=112).value == "LIVE"


def test_source_classifier_and_safety_assessment_work_together():
    snapshot = make_snapshot()
    status = classify_telemetry_source(
        snapshot.source,
        age_seconds=1,
    )

    report = assess_telemetry_safety(
        snapshot,
        telemetry_status=status,
    )

    assert status == "LIVE"
    assert report.status == "OK"


def test_recorded_telemetry_is_not_live():
    snapshot = make_snapshot()
    status = classify_telemetry_source("recorded-file", age_seconds=1)

    report = assess_telemetry_safety(
        snapshot,
        telemetry_status=status,
    )

    assert status == "RECORDED"
    assert report.status == "WARNING"
