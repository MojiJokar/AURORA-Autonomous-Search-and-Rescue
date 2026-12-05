"""Build AURORA's final simulation demonstration report."""

import json
import time
from datetime import datetime, timezone
from pathlib import Path

from aurora.telemetry.health import classify_telemetry_source
from aurora.telemetry.models import TelemetrySnapshot
from aurora.telemetry.safety import assess_telemetry_safety

ROOT = Path(".")
DATA = ROOT / "datasets"

def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))

perception = load("aurora_pipeline_output.json")
integrated = load("aurora_live_readiness_report.json")
telemetry_data = load("sitl_telemetry_latest.json")

snapshot = TelemetrySnapshot.from_dict(telemetry_data)
telemetry_path = DATA / "sitl_telemetry_latest.json"
age = max(0.0, time.time() - telemetry_path.stat().st_mtime)
link_status = classify_telemetry_source(snapshot.source, age)
safety = assess_telemetry_safety(
    snapshot, telemetry_status=link_status
).to_dict()

mission_lines = [
    line.split()
    for line in (DATA / "m17_sample_mission.waypoints")
    .read_text(encoding="utf-8").splitlines()
    if line.strip() and not line.startswith("QGC")
]
commands = [int(row[3]) for row in mission_lines if len(row) >= 4]
navigation_items = commands.count(16)

grid = load("search_grid.geojson")
targets = load("geolocated_targets.geojson")
grid_features = grid.get("features", [])
target_features = targets.get("features", [])

readiness = integrated.get("readiness_assessment") or {}
plan = integrated.get("mission_plan") or {}

artifacts = [
    "aurora_pipeline_output.json",
    "aurora_pipeline_output_h264.mp4",
    "aurora_live_readiness_report.json",
    "m17_sample_mission.waypoints",
    "search_grid.geojson",
    "geolocated_targets.geojson",
    "sitl_telemetry_latest.json",
]

report = {
    "project": "AURORA 2.0 — Autonomous UAV Search & Rescue",
    "report_type": "Final simulation software demonstration",
    "generated_at": datetime.now(timezone.utc).isoformat(),
    "demonstration_status": "SOFTWARE_DEMONSTRATION_ASSEMBLED",
    "mission": {
        "location": "Darmstadt, Germany",
        "waypoint_file": "datasets/m17_sample_mission.waypoints",
        "waypoint_file_rows": len(mission_lines),
        "navigation_command_rows_in_file": navigation_items,
        "uploaded_to_sitl": True,
        "upload_verification": (
            "Operator confirmed MAVProxy MISSION_ACK ACCEPTED and "
            "wp list showed 20 mission items."
        ),
        "executed": False,
        "vehicle_armed": snapshot.armed,
        "flight_mode": snapshot.flight_mode,
    },
    "perception": {
        "video": "datasets/aurora_pipeline_output_h264.mp4",
        "frames_processed": perception.get("frames_processed"),
        "person_detections": perception.get("person_detections"),
        "unique_track_ids": perception.get("unique_track_ids"),
        "observed_track_frame_assessments": perception.get(
            "observed_track_frame_assessments"
        ),
        "priority_track_frames": perception.get("priority_track_frames"),
        "video_source": "Previously recorded sample footage",
    },
    "mapping": {
        "search_grid_file": "datasets/search_grid.geojson",
        "search_grid_feature_count": len(grid_features),
        "geolocated_targets_file": "datasets/geolocated_targets.geojson",
        "geolocated_target_feature_count": len(target_features),
    },
    "telemetry": {
        "source": snapshot.source,
        "age_seconds": round(age, 2),
        "link_status": link_status,
        "latitude": snapshot.latitude,
        "longitude": snapshot.longitude,
        "altitude_m": snapshot.altitude_m,
        "ground_speed_m_s": snapshot.ground_speed_m_s,
        "gps_fix_type": snapshot.gps_fix_type,
        "armed": snapshot.armed,
        "flight_mode": snapshot.flight_mode,
        "battery_voltage_v": snapshot.battery_voltage_v,
        "battery_current_a": snapshot.battery_current_a,
        "battery_remaining_pct": snapshot.battery_remaining_pct,
        "sensor_health_ok": snapshot.sensor_health_ok,
    },
    "safety_assessment": safety,
    "mission_readiness": {
        "status": readiness.get("status", "NOT_AVAILABLE"),
        "execution_status": readiness.get(
            "execution_status", "PLANNED_NOT_EXECUTED"
        ),
        "checks": readiness.get("checks", []),
    },
    "planning_assessment": integrated.get("planning_assessment"),
    "physical_hardware_tested": False,
    "limitations": [
        "This is a software and SITL demonstration, not a physical UAV flight.",
        "The uploaded SITL mission was verified but not executed.",
        "Person detection and tracking use previously recorded sample footage.",
        "Target geolocation is an approximation, not survey-grade positioning.",
        "Safety assessment is not flight authorization or certification.",
        "Battery and sensor status reflect SITL-reported values.",
        "Mission readiness may remain INCOMPLETE when required inputs are absent.",
    ],
    "artifacts": [
        {
            "path": str(DATA / name),
            "exists": (DATA / name).is_file(),
            "size_bytes": (DATA / name).stat().st_size
            if (DATA / name).is_file() else None,
        }
        for name in artifacts
    ],
}

json_path = DATA / "aurora_final_demo_report.json"
md_path = DATA / "AURORA_FINAL_DEMONSTRATION.md"
json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

md = f"""# AURORA 2.0 — Final Demonstration Report

Generated: {report['generated_at']}

## Demonstration summary

**Status:** {report['demonstration_status']}

This package demonstrates AURORA's integrated search-and-rescue
software using recorded camera footage and ArduPilot SITL telemetry.

## Mission

- Location: Darmstadt, Germany
- Waypoint file: `datasets/m17_sample_mission.waypoints`
- Mission file rows: {len(mission_lines)}
- Uploaded to SITL: Yes — operator-confirmed acknowledgement and waypoint listing
- Mission executed: No
- Vehicle armed: {snapshot.armed}
- Flight mode: {snapshot.flight_mode}

## Perception

- Frames processed: {perception.get('frames_processed')}
- Person detections: {perception.get('person_detections')}
- Unique track IDs: {perception.get('unique_track_ids')}
- Track-frame assessments: {perception.get('observed_track_frame_assessments')}

Video: `datasets/aurora_pipeline_output_h264.mp4`

## Mapping

- Search-grid features: {len(grid_features)}
- Geolocated target features: {len(target_features)}
- Search grid: `datasets/search_grid.geojson`
- Target data: `datasets/geolocated_targets.geojson`

## Live SITL telemetry

- Link: {link_status}
- Telemetry age: {age:.2f} seconds
- Position: {snapshot.latitude:.7f}, {snapshot.longitude:.7f}
- GPS fix: {snapshot.gps_fix_type}
- Battery: {snapshot.battery_remaining_pct}%,
  {snapshot.battery_voltage_v} V
- Sensor health: {snapshot.sensor_health_ok}
- Armed: {snapshot.armed}

## Safety assessment

**Overall: {safety['status']}**

""" + "\n".join(
    f"- {c['name']}: {c['status']} — {c['message']}"
    for c in safety["checks"]
) + """

## Mission readiness

**Status:** """ + str(readiness.get("status", "NOT_AVAILABLE")) + """

**Execution:** """ + str(readiness.get(
    "execution_status", "PLANNED_NOT_EXECUTED"
)) + """

A readiness status of INCOMPLETE means required inputs or confirmations
are missing. It must not be interpreted as authorization to fly.

## Limitations

""" + "\n".join(f"- {item}" for item in report["limitations"]) + """

## Main artifacts

""" + "\n".join(f"- `{name}`" for name in artifacts)

md_path.write_text(md, encoding="utf-8")

print("\nAURORA FINAL DEMONSTRATION REPORT CREATED")
print(f"JSON: {json_path}")
print(f"Markdown: {md_path}")
print(f"Perception: {report['perception']['person_detections']} detections, "
      f"{report['perception']['unique_track_ids']} tracks")
print(f"Telemetry: {link_status}; safety: {safety['status']}")
print(f"Mission uploaded: yes; executed: no")
print(f"Readiness: {readiness.get('status', 'NOT_AVAILABLE')}")
print(f"Artifacts present: {sum(a['exists'] for a in report['artifacts'])}"
      f"/{len(report['artifacts'])}")
