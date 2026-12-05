"""M22 tests for battery and sensor health telemetry."""

import sys
from types import ModuleType, SimpleNamespace

from aurora.telemetry.mavlink_source import MavlinkTelemetrySource


class FakeConnection:
    def __init__(self, messages):
        self.messages = iter(messages)
        self.flightmode = "STABILIZE"

    def wait_heartbeat(self, timeout=10):
        return SimpleNamespace(base_mode=0)

    def recv_match(self, blocking=True, timeout=1.0):
        return next(self.messages, None)

    def close(self):
        pass


def make_source(monkeypatch, messages):
    connection = FakeConnection(messages)
    fake_mavutil = SimpleNamespace(
        mavlink_connection=lambda endpoint, baud=57600: connection,
        mavlink=SimpleNamespace(MAV_MODE_FLAG_SAFETY_ARMED=128),
    )
    module = ModuleType("pymavlink")
    module.mavutil = fake_mavutil
    monkeypatch.setitem(sys.modules, "pymavlink", module)
    return MavlinkTelemetrySource(), connection


def test_sys_status_updates_battery_and_sensor_health(monkeypatch):
    gps = SimpleNamespace(
        get_type=lambda: "GLOBAL_POSITION_INT",
        lat=498720000, lon=86500000, alt=144000, relative_alt=0, hdg=9000,
    )
    status = SimpleNamespace(
        get_type=lambda: "SYS_STATUS",
        voltage_battery=16200,
        current_battery=350,
        battery_remaining=82,
        onboard_control_sensors_enabled=0b1111,
        onboard_control_sensors_health=0b1011,
    )
    source, _ = make_source(monkeypatch, [gps, status])

    source.poll()
    snapshot = source.poll()

    assert snapshot.battery_voltage_v == 16.2
    assert snapshot.battery_current_a == 3.5
    assert snapshot.battery_remaining_pct == 82
    assert snapshot.sensor_health_ok is False
    assert snapshot.sensor_health_flags == 0b0100


def test_missing_optional_status_stays_unavailable(monkeypatch):
    gps = SimpleNamespace(
        get_type=lambda: "GLOBAL_POSITION_INT",
        lat=498720000, lon=86500000, alt=144000, relative_alt=0, hdg=9000,
    )
    source, _ = make_source(monkeypatch, [gps])

    snapshot = source.poll()

    assert snapshot.battery_voltage_v is None
    assert snapshot.battery_current_a is None
    assert snapshot.battery_remaining_pct is None
    assert snapshot.sensor_health_ok is None
    assert snapshot.sensor_health_flags is None


def test_battery_status_message_updates_battery(monkeypatch):
    gps = SimpleNamespace(
        get_type=lambda: "GLOBAL_POSITION_INT",
        lat=498720000, lon=86500000, alt=144000, relative_alt=0, hdg=9000,
    )
    battery = SimpleNamespace(
        get_type=lambda: "BATTERY_STATUS",
        voltages=[4000, 4050, 4100, 65535],
        current_battery=225,
        battery_remaining=67,
    )
    source, _ = make_source(monkeypatch, [gps, battery])

    source.poll()
    snapshot = source.poll()

    assert snapshot.battery_voltage_v == 12.15
    assert snapshot.battery_current_a == 2.25
    assert snapshot.battery_remaining_pct == 67
