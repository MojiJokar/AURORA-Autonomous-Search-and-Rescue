"""Simulation-oriented telemetry safety assessment for AURORA."""

from dataclasses import asdict, dataclass

from aurora.telemetry.models import TelemetrySnapshot


@dataclass(frozen=True)
class SafetyCheck:
    name: str
    status: str
    message: str


@dataclass(frozen=True)
class TelemetrySafetyAssessment:
    status: str
    checks: tuple[SafetyCheck, ...]

    def to_dict(self):
        return {
            "status": self.status,
            "checks": [asdict(check) for check in self.checks],
            "scope": "software telemetry assessment only; not flight authorization",
        }


def assess_telemetry_safety(
    snapshot: TelemetrySnapshot,
    *,
    telemetry_status: str,
    low_battery_pct: int = 20,
    critical_battery_pct: int = 10,
    minimum_gps_fix: int = 3,
) -> TelemetrySafetyAssessment:
    """Assess received telemetry; never sends vehicle commands."""
    if not isinstance(snapshot, TelemetrySnapshot):
        raise TypeError("snapshot must be a TelemetrySnapshot")

    if telemetry_status not in {
        "LIVE", "STALE", "DISCONNECTED", "SIMULATED", "RECORDED"
    }:
        raise ValueError("unsupported telemetry_status")

    if (
        isinstance(low_battery_pct, bool)
        or not isinstance(low_battery_pct, int)
        or isinstance(critical_battery_pct, bool)
        or not isinstance(critical_battery_pct, int)
        or not 0 <= critical_battery_pct < low_battery_pct <= 100
    ):
        raise ValueError("battery thresholds must satisfy 0 <= critical < low <= 100")

    if (
        isinstance(minimum_gps_fix, bool)
        or not isinstance(minimum_gps_fix, int)
        or minimum_gps_fix < 1
    ):
        raise ValueError("minimum_gps_fix must be a positive integer")

    checks = []

    if telemetry_status == "LIVE":
        checks.append(SafetyCheck("telemetry_link", "PASS", "Telemetry is live."))
    elif telemetry_status == "STALE":
        checks.append(SafetyCheck("telemetry_link", "WARNING", "Telemetry is stale."))
    elif telemetry_status == "DISCONNECTED":
        checks.append(SafetyCheck("telemetry_link", "FAIL", "Telemetry link is disconnected."))
    else:
        checks.append(SafetyCheck(
            "telemetry_link", "WARNING",
            f"Telemetry source is {telemetry_status.lower()}, not live."
        ))

    if snapshot.gps_fix_type is None:
        checks.append(SafetyCheck("gps_fix", "NOT_ASSESSED", "GPS fix information is unavailable."))
    elif snapshot.gps_fix_type < minimum_gps_fix:
        checks.append(SafetyCheck("gps_fix", "FAIL", "GPS fix is below the configured minimum."))
    else:
        checks.append(SafetyCheck("gps_fix", "PASS", "GPS fix meets the configured minimum."))

    battery = snapshot.battery_remaining_pct
    if battery is None:
        checks.append(SafetyCheck("battery", "NOT_ASSESSED", "Battery percentage is unavailable."))
    elif battery <= critical_battery_pct:
        checks.append(SafetyCheck("battery", "FAIL", f"Critical battery level: {battery}%."))
    elif battery <= low_battery_pct:
        checks.append(SafetyCheck("battery", "WARNING", f"Low battery level: {battery}%."))
    else:
        checks.append(SafetyCheck("battery", "PASS", f"Battery level: {battery}%."))

    if snapshot.sensor_health_ok is None:
        checks.append(SafetyCheck("sensor_health", "NOT_ASSESSED", "Sensor health information is unavailable."))
    elif snapshot.sensor_health_ok is False:
        checks.append(SafetyCheck("sensor_health", "FAIL", "Flight-controller reports unhealthy sensors."))
    else:
        checks.append(SafetyCheck("sensor_health", "PASS", "Reported sensor health is OK."))

    states = {check.status for check in checks}
    if "FAIL" in states:
        overall = "ALERT"
    elif "WARNING" in states:
        overall = "WARNING"
    elif "NOT_ASSESSED" in states:
        overall = "INCOMPLETE"
    else:
        overall = "OK"

    return TelemetrySafetyAssessment(overall, tuple(checks))
