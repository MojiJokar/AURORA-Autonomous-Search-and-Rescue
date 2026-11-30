"""Offline battery endurance estimates for planned missions."""

from dataclasses import dataclass
import math

from aurora.autonomy.mission_planning.duration import (
    estimate_mission_duration,
)
from aurora.autonomy.mission_planning.waypoints import MissionPlan


@dataclass(frozen=True)
class BatteryEnduranceReport:
    """Estimated battery endurance and mission energy assessment."""

    battery_capacity_mah: float
    average_current_a: float
    reserve_percent: float
    usable_capacity_mah: float
    estimated_endurance_s: float
    estimated_mission_duration_s: float
    estimated_consumption_mah: float
    remaining_capacity_mah: float
    within_estimated_endurance: bool

    @property
    def status(self):
        if self.within_estimated_endurance:
            return "WITHIN_ESTIMATED_ENDURANCE"
        return "EXCEEDS_ESTIMATED_ENDURANCE"

    @property
    def estimated_endurance_min(self):
        return self.estimated_endurance_s / 60.0

    @property
    def estimated_mission_duration_min(self):
        return self.estimated_mission_duration_s / 60.0

    def to_dict(self):
        return {
            "status": self.status,
            "battery_capacity_mah": self.battery_capacity_mah,
            "average_current_a": self.average_current_a,
            "reserve_percent": self.reserve_percent,
            "usable_capacity_mah": self.usable_capacity_mah,
            "estimated_endurance_s": self.estimated_endurance_s,
            "estimated_endurance_min": self.estimated_endurance_min,
            "estimated_mission_duration_s": (
                self.estimated_mission_duration_s
            ),
            "estimated_mission_duration_min": (
                self.estimated_mission_duration_min
            ),
            "estimated_consumption_mah": (
                self.estimated_consumption_mah
            ),
            "remaining_capacity_mah": self.remaining_capacity_mah,
            "within_estimated_endurance": (
                self.within_estimated_endurance
            ),
            "execution_status": "PLANNED_NOT_EXECUTED",
            "limitations": [
                "Battery capacity is supplied by the user",
                "Average current draw is an assumed input",
                "Actual battery health and state of charge are unknown",
                "Voltage sag and temperature effects are not modelled",
                "Wind, payload, and manoeuvre effects are not modelled",
                "This estimate does not establish flight safety",
                "No aircraft commands are sent",
            ],
        }


def _positive_number(value, name):
    """Validate a positive finite numeric input."""
    if isinstance(value, bool):
        raise ValueError(f"{name} must be numeric.")

    try:
        value = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be numeric.")

    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be positive and finite.")

    return value


def estimate_battery_endurance(
    mission,
    battery_capacity_mah,
    average_current_a,
    reserve_percent=20.0,
):
    """Compare estimated mission energy with usable battery capacity.

    The user supplies nominal battery capacity, average current draw,
    and the reserve percentage.

    This function is an offline planning estimate only.
    """
    if not isinstance(mission, MissionPlan):
        raise TypeError("mission must be a MissionPlan.")

    capacity = _positive_number(
        battery_capacity_mah,
        "battery_capacity_mah",
    )

    current = _positive_number(
        average_current_a,
        "average_current_a",
    )

    if isinstance(reserve_percent, bool):
        raise ValueError("reserve_percent must be numeric.")

    try:
        reserve = float(reserve_percent)
    except (TypeError, ValueError):
        raise ValueError("reserve_percent must be numeric.")

    if not math.isfinite(reserve) or not 0 <= reserve < 100:
        raise ValueError(
            "reserve_percent must be finite and between 0 and 100."
        )

    duration_report = estimate_mission_duration(mission)
    mission_duration_s = duration_report.total_duration_s

    usable_capacity = capacity * (1.0 - reserve / 100.0)

    current_ma = current * 1000.0

    endurance_s = (
        usable_capacity / current_ma
    ) * 3600.0

    consumption_mah = (
        current_ma * mission_duration_s / 3600.0
    )

    remaining_capacity = usable_capacity - consumption_mah

    # Small floating-point tolerance avoids false failures caused
    # by rounding at the exact endurance boundary.
    within_endurance = (
        mission_duration_s <= endurance_s + 1e-9
    )

    return BatteryEnduranceReport(
        battery_capacity_mah=capacity,
        average_current_a=current,
        reserve_percent=reserve,
        usable_capacity_mah=usable_capacity,
        estimated_endurance_s=endurance_s,
        estimated_mission_duration_s=mission_duration_s,
        estimated_consumption_mah=consumption_mah,
        remaining_capacity_mah=remaining_capacity,
        within_estimated_endurance=within_endurance,
    )