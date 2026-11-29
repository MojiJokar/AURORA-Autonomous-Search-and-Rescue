"""Tests for the read-only MAVLink telemetry adapter."""

import sys
from types import ModuleType, SimpleNamespace

import pytest

from aurora.telemetry.mavlink_source import MavlinkTelemetrySource


class FakeConnection:
    def __init__(self, heartbeat=None, flightmode="STABILIZE"):
        self.heartbeat = heartbeat
        self.flightmode = flightmode
        self.closed = False

    def wait_heartbeat(self, timeout=10):
        return self.heartbeat

    def close(self):
        self.closed = True


def install_fake_pymavlink(monkeypatch, connection):
    fake_mavutil = SimpleNamespace(
        mavlink_connection=lambda endpoint, baud=57600: connection,
        mavlink=SimpleNamespace(
            MAV_MODE_FLAG_SAFETY_ARMED=128
        ),
    )

    fake_module = ModuleType("pymavlink")
    fake_module.mavutil = fake_mavutil

    monkeypatch.setitem(sys.modules, "pymavlink", fake_module)


def test_initializes_armed_and_flight_mode_from_heartbeat(monkeypatch):
    heartbeat = SimpleNamespace(base_mode=128)
    connection = FakeConnection(
        heartbeat=heartbeat,
        flightmode="STABILIZE",
    )

    install_fake_pymavlink(monkeypatch, connection)

    source = MavlinkTelemetrySource()

    assert source.state["armed"] is True
    assert source.state["flight_mode"] == "STABILIZE"
    assert source.endpoint == "udp:127.0.0.1:14550"

    source.close()
    assert connection.closed is True


def test_initializes_disarmed_state_from_heartbeat(monkeypatch):
    heartbeat = SimpleNamespace(base_mode=0)
    connection = FakeConnection(
        heartbeat=heartbeat,
        flightmode="STABILIZE",
    )

    install_fake_pymavlink(monkeypatch, connection)

    source = MavlinkTelemetrySource()

    assert source.state["armed"] is False
    assert source.state["flight_mode"] == "STABILIZE"


def test_raises_timeout_when_no_heartbeat(monkeypatch):
    connection = FakeConnection(heartbeat=None)
    install_fake_pymavlink(monkeypatch, connection)

    with pytest.raises(TimeoutError):
        MavlinkTelemetrySource(heartbeat_timeout=2)

    assert connection.closed is True
