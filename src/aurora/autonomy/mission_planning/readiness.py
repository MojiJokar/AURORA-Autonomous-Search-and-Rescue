"""Offline mission readiness assessment. This does not authorize or execute flight."""

from dataclasses import dataclass
import math

from aurora.autonomy.mission_planning.battery import estimate_battery_endurance
from aurora.autonomy.mission_planning.duration import estimate_mission_duration
from aurora.autonomy.mission_planning.geofence import (
    MissionGeofence,
    validate_mission_geofence,
)
from aurora.autonomy.mission_planning.route_metrics import calculate_route_distance
from aurora.autonomy.mission_planning.safety import validate_mission_boundary
from aurora.autonomy.mission_planning.waypoints import MissionPlan
from aurora.telemetry.health import classify_telemetry_source
from aurora.telemetry.models import TelemetrySnapshot


REQUIRED_OPERATOR_CONFIRMATIONS = (
    "airspace_reviewed",
    "weather_reviewed",
    "obstacles_reviewed",
    "aircraft_inspected",
    "emergency_plan_reviewed",
)


@dataclass(frozen=True)
class ReadinessCheck:
    name: str
    status: str
    required: bool
    details: dict

    def to_dict(self):
        return {
            "name": self.name,
            "status": self.status,
            "required": self.required,
            "details": dict(self.details),
        }


@dataclass(frozen=True)
class MissionReadinessReport:
    status: str
    checks: tuple
    execution_status: str = "PLANNED_NOT_EXECUTED"

    def to_dict(self):
        return {
            "status": self.status,
            "ready": self.status == "READY",
            "execution_status": self.execution_status,
            "checks": [check.to_dict() for check in self.checks],
            "limitations": [
                "This is a software readiness assessment, not flight authorization.",
                "Operator confirmations are user-supplied and independently unverified.",
                "Airspace, terrain, obstacles, weather, and aircraft condition are not independently verified.",
                "Battery estimates depend on user-supplied assumptions.",
                "Telemetry checks do not prove vehicle safety.",
                "Altitude values are relative to planned mission home, not AGL.",
                "No aircraft commands are sent and no mission is executed.",
            ],
        }


def _check(name, status, required, **details):
    return ReadinessCheck(name, status, required, details)


def assess_mission_readiness(
    mission,
    *,
    geofence=None,
    battery_capacity_mah=None,
    average_current_a=None,
    reserve_percent=20.0,
    operator_confirmations=None,
    telemetry_snapshot=None,
    telemetry_age_seconds=None,
    require_live_telemetry=True,
):
    """Assess planning inputs, operator confirmations, and optional live telemetry."""
    if not isinstance(mission, MissionPlan):
        raise TypeError("mission must be a MissionPlan.")
    if geofence is not None and not isinstance(geofence, MissionGeofence):
        raise TypeError("geofence must be a MissionGeofence.")
    if (battery_capacity_mah is None) != (average_current_a is None):
        raise ValueError("Battery capacity and average current must be provided together.")
    if not isinstance(require_live_telemetry, bool):
        raise ValueError("require_live_telemetry must be a bool.")

    checks = []

    boundary = validate_mission_boundary(mission)
    checks.append(_check(
        "mission_boundary", "PASS" if boundary.passed else "FAIL", True,
        result=boundary.to_dict(),
    ))

    if geofence is None:
        checks.append(_check(
            "geofence", "NOT_ASSESSED", True,
            reason="Geofence not supplied.",
        ))
    else:
        result = validate_mission_geofence(mission, geofence)
        checks.append(_check(
            "geofence", "PASS" if result.passed else "FAIL", True,
            result=result.to_dict(),
        ))

    distance = calculate_route_distance(mission)
    checks.append(_check(
        "route_distance", "PASS", True,
        total_distance_m=distance.total_distance_m,
        total_distance_km=distance.total_distance_km,
    ))

    duration = estimate_mission_duration(mission)
    checks.append(_check(
        "mission_duration", "PASS", True,
        total_duration_s=duration.total_duration_s,
        total_duration_min=duration.total_duration_min,
    ))

    if battery_capacity_mah is None:
        checks.append(_check(
            "battery_endurance", "NOT_ASSESSED", True,
            reason="Battery inputs not supplied.",
        ))
    else:
        battery = estimate_battery_endurance(
            mission,
            battery_capacity_mah=battery_capacity_mah,
            average_current_a=average_current_a,
            reserve_percent=reserve_percent,
        )
        checks.append(_check(
            "battery_endurance",
            "PASS" if battery.within_estimated_endurance else "FAIL",
            True,
            result=battery.to_dict(),
        ))

    confirmations = {} if operator_confirmations is None else operator_confirmations
    if not isinstance(confirmations, dict):
        raise TypeError("operator_confirmations must be a dictionary.")

    missing = [
        name for name in REQUIRED_OPERATOR_CONFIRMATIONS
        if name not in confirmations or confirmations[name] is None
    ]
    rejected = [
        name for name in REQUIRED_OPERATOR_CONFIRMATIONS
        if name in confirmations and confirmations[name] is False
    ]
    invalid = [
        name for name in REQUIRED_OPERATOR_CONFIRMATIONS
        if name in confirmations
        and confirmations[name] is not None
        and not isinstance(confirmations[name], bool)
    ]

    if rejected or invalid:
        confirmation_status = "FAIL"
    elif missing:
        confirmation_status = "NOT_ASSESSED"
    else:
        confirmation_status = "PASS"

    checks.append(_check(
        "operator_confirmations", confirmation_status, True,
        required_confirmations=list(REQUIRED_OPERATOR_CONFIRMATIONS),
        missing=missing,
        rejected=rejected,
        invalid=invalid,
        note="These are operator assertions; AURORA does not independently verify them.",
    ))

    telemetry_required = require_live_telemetry

    if telemetry_snapshot is None:
        checks.append(_check(
            "telemetry_freshness", "NOT_ASSESSED", telemetry_required,
            reason="No telemetry snapshot supplied.",
        ))
        checks.append(_check(
            "gps_fix", "NOT_ASSESSED", telemetry_required,
            reason="No telemetry snapshot supplied.",
        ))
        checks.append(_check(
            "vehicle_disarmed", "NOT_ASSESSED", telemetry_required,
            reason="No telemetry snapshot supplied.",
        ))
    else:
        if not isinstance(telemetry_snapshot, TelemetrySnapshot):
            raise TypeError("telemetry_snapshot must be a TelemetrySnapshot.")

        if telemetry_age_seconds is None:
            age = None
        else:
            if isinstance(telemetry_age_seconds, bool):
                raise ValueError("telemetry_age_seconds must be finite and non-negative.")
            try:
                age = float(telemetry_age_seconds)
            except (TypeError, ValueError):
                raise ValueError("telemetry_age_seconds must be finite and non-negative.")
            if not math.isfinite(age) or age < 0:
                raise ValueError("telemetry_age_seconds must be finite and non-negative.")

        if age is None:
            classification = "UNKNOWN"
            freshness_status = "NOT_ASSESSED"
        else:
            classification = classify_telemetry_source(
                telemetry_snapshot.source, age
            )
            freshness_status = (
                "PASS" if classification == "LIVE" else "FAIL"
            )

        checks.append(_check(
            "telemetry_freshness", freshness_status, telemetry_required,
            source=telemetry_snapshot.source,
            age_seconds=age,
            classification=classification,
        ))

        gps = telemetry_snapshot.gps_fix_type
        gps_status = (
            "NOT_ASSESSED" if gps is None
            else ("PASS" if gps >= 3 else "FAIL")
        )
        checks.append(_check(
            "gps_fix", gps_status, telemetry_required,
            gps_fix_type=gps,
            minimum_fix_type=3,
        ))

        armed = telemetry_snapshot.armed
        armed_status = (
            "NOT_ASSESSED" if armed is None
            else ("FAIL" if armed else "PASS")
        )
        checks.append(_check(
            "vehicle_disarmed", armed_status, telemetry_required,
            armed=armed,
            expected_armed=False,
        ))

    required_checks = [item for item in checks if item.required]

    if any(item.status == "FAIL" for item in required_checks):
        overall_status = "NOT_READY"
    elif any(item.status != "PASS" for item in required_checks):
        overall_status = "INCOMPLETE"
    else:
        overall_status = "READY"

    return MissionReadinessReport(
        status=overall_status,
        checks=tuple(checks),
    )
