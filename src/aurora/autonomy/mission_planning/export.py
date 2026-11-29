"""Export mission plans to QGC WPL 110 text files."""

from dataclasses import dataclass
import math
from pathlib import Path

from aurora.autonomy.mission_planning.waypoints import MissionPlan
from aurora.geospatial.coordinates import validate_coordinates


QGC_WPL_HEADER = "QGC WPL 110"

MAV_FRAME_GLOBAL = 0
MAV_FRAME_MISSION = 2
MAV_FRAME_GLOBAL_RELATIVE_ALT = 3

MAV_CMD_NAV_WAYPOINT = 16
MAV_CMD_DO_CHANGE_SPEED = 178

MAV_SPEED_TYPE_GROUNDSPEED = 1


@dataclass(frozen=True)
class MissionHome:
    """Explicit planned home position and AMSL altitude."""

    latitude: float
    longitude: float
    altitude_m: float

    def __post_init__(self):
        for field_name in ("latitude", "longitude", "altitude_m"):
            value = getattr(self, field_name)

            if isinstance(value, bool):
                raise ValueError(f"{field_name} must be numeric.")

            try:
                value = float(value)
            except (TypeError, ValueError):
                raise ValueError(f"{field_name} must be numeric.")

            if not math.isfinite(value):
                raise ValueError(f"{field_name} must be finite.")

            object.__setattr__(self, field_name, value)

        validate_coordinates(self.latitude, self.longitude)


def _format_row(values):
    """Format one QGC WPL row with twelve tab-separated columns."""
    if len(values) != 12:
        raise ValueError("A QGC WPL row must contain exactly 12 columns.")

    return "\t".join(str(value) for value in values)


def export_qgc_wpl(
    mission_plan,
    output_path,
    home,
    waypoint_frame,
):
    """Write a mission plan to a local QGC WPL 110 file.

    Speed is represented by MAV_CMD_DO_CHANGE_SPEED commands.
    A new speed command is emitted only when the requested speed changes.

    Navigation waypoint altitudes are metres above the planned home
    position and therefore use MAV_FRAME_GLOBAL_RELATIVE_ALT.
    The home row altitude is AMSL and uses MAV_FRAME_GLOBAL.

    The caller must ensure that `home` is the same home reference
    used when planning the waypoint altitudes.

    This function does not communicate with an autopilot or upload
    or execute a mission.
    """
    if not isinstance(mission_plan, MissionPlan):
        raise TypeError("mission_plan must be a MissionPlan.")

    if not isinstance(home, MissionHome):
        raise TypeError("home must be a MissionHome.")

    if (
        isinstance(waypoint_frame, bool)
        or not isinstance(waypoint_frame, int)
        or waypoint_frame != MAV_FRAME_GLOBAL_RELATIVE_ALT
    ):
        raise ValueError(
            "waypoint_frame must be MAV_FRAME_GLOBAL_RELATIVE_ALT (3); "
            "mission waypoint altitudes are HOME_RELATIVE."
        )

    rows = [QGC_WPL_HEADER]

    # Sequence zero is the planned home position.
    home_row = [
        0, 1, MAV_FRAME_GLOBAL, MAV_CMD_NAV_WAYPOINT,
        0, 0, 0, 0,
        f"{home.latitude:.8f}",
        f"{home.longitude:.8f}",
        f"{home.altitude_m:.3f}",
        1,
    ]
    rows.append(_format_row(home_row))

    mission_sequence = 1
    previous_speed = None

    for waypoint in mission_plan.waypoints:

        # Add a ground-speed command whenever the requested speed changes.
        if waypoint.speed_m_s != previous_speed:
            speed_row = [
                mission_sequence,
                0,
                MAV_FRAME_MISSION,
                MAV_CMD_DO_CHANGE_SPEED,
                MAV_SPEED_TYPE_GROUNDSPEED,
                f"{waypoint.speed_m_s:.3f}",
                -1,
                0,
                0,
                0,
                0,
                1,
            ]

            rows.append(_format_row(speed_row))
            mission_sequence += 1
            previous_speed = waypoint.speed_m_s

        waypoint_row = [
            mission_sequence,
            0,
            waypoint_frame,
            MAV_CMD_NAV_WAYPOINT,
            0,
            0,
            0,
            0,
            f"{waypoint.latitude:.8f}",
            f"{waypoint.longitude:.8f}",
            f"{waypoint.altitude_m:.3f}",
            1,
        ]

        rows.append(_format_row(waypoint_row))
        mission_sequence += 1

    destination = Path(output_path)
    destination.write_text(
        "\n".join(rows) + "\n",
        encoding="utf-8",
    )

    return destination