import argparse
import json
import time
from pathlib import Path

from aurora.autonomy.mission_planning.geofence import MissionGeofence
from aurora.autonomy.mission_planning.readiness import assess_mission_readiness
from aurora.autonomy.mission_planning.waypoints import MissionPlan
from aurora.geospatial.search_grid import SearchGridPlanner
from aurora.telemetry.models import TelemetrySnapshot


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="datasets/aurora_pipeline_with_planning.json")
    parser.add_argument("--telemetry", default="datasets/sitl_telemetry_latest.json")
    parser.add_argument("--output", default="datasets/aurora_live_readiness_report.json")
    parser.add_argument("--max-telemetry-age", type=float, default=3.0)
    args = parser.parse_args()

    report = json.loads(Path(args.input).read_text(encoding="utf-8"))
    telemetry_path = Path(args.telemetry)
    telemetry_data = json.loads(telemetry_path.read_text(encoding="utf-8"))
    telemetry = TelemetrySnapshot.from_dict(telemetry_data)

    age = max(0.0, time.time() - telemetry_path.stat().st_mtime)
    if age > args.max_telemetry_age:
        raise SystemExit(
            f"Telemetry is too old: {age:.2f}s. "
            "Keep Terminal 4 recorder running and retry."
        )
    if not telemetry.source.startswith("mavlink:"):
        raise SystemExit(f"Expected MAVLink telemetry, got {telemetry.source!r}.")

    grid = SearchGridPlanner(
        southwest=(49.8720, 8.6500),
        northeast=(49.8730, 8.6520),
        lane_spacing_m=20,
        altitude_m=30,
        speed_m_s=3,
    )
    mission = MissionPlan.from_search_grid(grid)

    # Illustrative software-test boundary, not an approved flight geofence.
    geofence = MissionGeofence(
        south_latitude=49.8719,
        west_longitude=8.6499,
        north_latitude=49.8731,
        east_longitude=8.6521,
        min_altitude_m=1,
        max_altitude_m=50,
    )

    assessment = assess_mission_readiness(
        mission,
        geofence=geofence,
        battery_capacity_mah=None,
        average_current_a=None,
        operator_confirmations=None,
        telemetry_snapshot=telemetry,
        telemetry_age_seconds=age,
        require_live_telemetry=True,
    )

    report["mission_plan"] = mission.to_dict()
    report["readiness_assessment"] = assessment.to_dict()
    report["readiness_assessment"]["limitations"].extend([
        "The geofence is illustrative and applies only to this sample mission.",
        "Telemetry is from ArduPilot SITL simulation, not a physical UAV.",
    ])
    report["telemetry"] = {
        "sample_count": report.get("telemetry", {}).get("sample_count", 0),
        "latest": telemetry.to_dict(),
    }

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"\nReport: {output}")
    print(f"Waypoints: {len(mission.waypoints)}")
    print(f"Telemetry age: {age:.2f}s")
    print(f"Telemetry source: {telemetry.source}")
    print(f"Armed: {telemetry.armed}")
    print(f"Flight mode: {telemetry.flight_mode}")
    print(f"GPS fix: {telemetry.gps_fix_type}")
    print(f"\nREADINESS: {assessment.status}")
    for check in assessment.checks:
        print(f"  {check.status:13} {check.name}")
    print("\nExecution: PLANNED_NOT_EXECUTED")
    print("No aircraft commands were sent.")


if __name__ == "__main__":
    main()
