"""Build a lightweight JSON mission report from perception results."""

import json
from pathlib import Path

from aurora.telemetry.models import TelemetrySnapshot
from aurora.autonomy.mission_planning.safety import validate_mission_boundary
from aurora.autonomy.mission_planning.geofence import (
    MissionGeofence,
    validate_mission_geofence,
)
from aurora.autonomy.mission_planning.route_metrics import calculate_route_distance
from aurora.autonomy.mission_planning.duration import estimate_mission_duration
from aurora.autonomy.mission_planning.battery import estimate_battery_endurance
from aurora.autonomy.mission_planning.waypoints import MissionPlan
from aurora.autonomy.mission_planning.readiness import assess_mission_readiness


class MissionReportBuilder:
    """Collect mission statistics and per-track summaries."""

    PRIORITY_ORDER = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}

    def __init__(self, source_video: str, output_video: str):
        if not source_video or not output_video:
            raise ValueError("Video paths must not be empty")

        self.source_video = str(source_video)
        self.output_video = str(output_video)
        self.frames_processed = 0
        self.person_detections = 0
        self.observed_track_frame_assessments = 0
        self.priority_track_frames = {
            "HIGH": 0,
            "MEDIUM": 0,
            "LOW": 0,
        }
        self._tracks = {}
        self._telemetry_samples = []
        self._planning_assessment = None
        self._readiness_assessment = None

    def add_frame(self, result, frame_number: int):
        """Add one processed frame to the mission report."""
        if (
            isinstance(frame_number, bool)
            or not isinstance(frame_number, int)
            or frame_number < 1
        ):
            raise ValueError("frame_number must be a positive integer")

        self.frames_processed += 1
        self.person_detections += len(result.detections)

        observed_tracks = {
            track.track_id: track
            for track in result.tracks
            if track.observed and track.class_name.lower() == "person"
        }

        for assessment in result.assessments:
            if assessment.status != "PERSON_CANDIDATE":
                continue

            track = observed_tracks.get(assessment.track_id)
            if track is None:
                continue

            priority = assessment.priority
            if priority not in self.PRIORITY_ORDER:
                continue

            self.observed_track_frame_assessments += 1
            self.priority_track_frames[priority] += 1

            summary = self._tracks.get(assessment.track_id)

            if summary is None:
                summary = {
                    "track_id": assessment.track_id,
                    "first_seen_frame": frame_number,
                    "last_seen_frame": frame_number,
                    "observed_frames": 0,
                    "max_confidence": 0.0,
                    "max_score": 0.0,
                    "highest_priority": priority,
                    "latest_reasons": [],
                }
                self._tracks[assessment.track_id] = summary

            summary["last_seen_frame"] = frame_number
            summary["observed_frames"] += 1
            summary["max_confidence"] = max(
                summary["max_confidence"], float(track.confidence)
            )
            summary["max_score"] = max(
                summary["max_score"], float(assessment.score)
            )

            current = summary["highest_priority"]
            if self.PRIORITY_ORDER[priority] < self.PRIORITY_ORDER[current]:
                summary["highest_priority"] = priority

            summary["latest_reasons"] = list(assessment.reasons)

    def add_telemetry(self, snapshot):
        """Add one validated telemetry snapshot to the mission report."""
        if not isinstance(snapshot, TelemetrySnapshot):
            raise TypeError("snapshot must be a TelemetrySnapshot")
        self._telemetry_samples.append(snapshot.to_dict())

    def load_telemetry_log(self, path):
        """Load telemetry snapshots from a JSON Lines file."""
        log_path = Path(path)
        if not log_path.is_file():
            raise FileNotFoundError(f"Telemetry log not found: {log_path}")

        count = 0
        with log_path.open("r", encoding="utf-8") as log_file:
            for line_number, line in enumerate(log_file, start=1):
                if not line.strip():
                    continue
                try:
                    data = json.loads(line)
                    snapshot = TelemetrySnapshot.from_dict(data)
                except (json.JSONDecodeError, TypeError, ValueError) as exc:
                    raise ValueError(
                        f"Invalid telemetry record at line {line_number}: {exc}"
                    ) from exc
                self.add_telemetry(snapshot)
                count += 1

        return count

    def add_planning_assessment(
        self,
        mission,
        geofence=None,
        battery_capacity_mah=None,
        average_current_a=None,
        reserve_percent=20.0,
    ):
        """Attach offline mission-planning assessment results."""
        if not isinstance(mission, MissionPlan):
            raise TypeError("mission must be a MissionPlan.")

        if geofence is not None and not isinstance(geofence, MissionGeofence):
            raise TypeError("geofence must be a MissionGeofence.")

        if (battery_capacity_mah is None) != (average_current_a is None):
            raise ValueError(
                "Battery capacity and average current must be provided together."
            )

        boundary = validate_mission_boundary(mission)
        distance = calculate_route_distance(mission)
        duration = estimate_mission_duration(mission)

        geofence_report = None
        if geofence is not None:
            geofence_report = validate_mission_geofence(mission, geofence)

        battery_report = None
        if battery_capacity_mah is not None:
            battery_report = estimate_battery_endurance(
                mission,
                battery_capacity_mah=battery_capacity_mah,
                average_current_a=average_current_a,
                reserve_percent=reserve_percent,
            )

        checks = [boundary.passed]
        if geofence_report is not None:
            checks.append(geofence_report.passed)
        if battery_report is not None:
            checks.append(battery_report.within_estimated_endurance)

        if not all(checks):
            overall_status = "FAIL"
        elif geofence_report is None or battery_report is None:
            overall_status = "NOT ASSESSED"
        else:
            overall_status = "PASS"

        self._planning_assessment = {
            "status": overall_status,
            "execution_status": "PLANNED_NOT_EXECUTED",
            "altitude_reference": "HOME_RELATIVE",
            "boundary": boundary.to_dict(),
            "geofence": (
                geofence_report.to_dict()
                if geofence_report is not None
                else {"status": "NOT ASSESSED"}
            ),
            "route_distance": distance.to_dict(),
            "duration": duration.to_dict(),
            "battery": (
                battery_report.to_dict()
                if battery_report is not None
                else {"status": "NOT ASSESSED"}
            ),
            "limitations": [
                "This is an offline software planning assessment.",
                "A passing result is not flight authorization.",
                "Airspace permissions are not verified.",
                "Terrain, obstacles, and weather are not fully modelled.",
                "Altitude limits are relative to planned mission home.",
                "Battery estimates depend on user-supplied assumptions.",
                "No aircraft commands are sent.",
                "Mission execution status remains PLANNED_NOT_EXECUTED.",
            ],
        }


    def add_readiness_assessment(
        self,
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
        """Attach a separate M19 mission readiness assessment."""
        assessment = assess_mission_readiness(
            mission,
            geofence=geofence,
            battery_capacity_mah=battery_capacity_mah,
            average_current_a=average_current_a,
            reserve_percent=reserve_percent,
            operator_confirmations=operator_confirmations,
            telemetry_snapshot=telemetry_snapshot,
            telemetry_age_seconds=telemetry_age_seconds,
            require_live_telemetry=require_live_telemetry,
        )
        self._readiness_assessment = assessment.to_dict()
        return assessment

    def to_dict(self):
        """Return the report in JSON-compatible form."""
        return {
            "schema_version": 1,
            "source_video": self.source_video,
            "output_video": self.output_video,
            "frames_processed": self.frames_processed,
            "person_detections": self.person_detections,
            "unique_track_ids": len(self._tracks),
            "observed_track_frame_assessments": (
                self.observed_track_frame_assessments
            ),
            "priority_track_frames": dict(self.priority_track_frames),
            "tracks": sorted(
                self._tracks.values(),
                key=lambda item: item["track_id"],
            ),
            "planning_assessment": self._planning_assessment,
            "readiness_assessment": self._readiness_assessment,
            "telemetry": {
                "sample_count": len(self._telemetry_samples),
                "latest": (
                    self._telemetry_samples[-1]
                    if self._telemetry_samples else None
                ),
            },
        }

    def save(self, path):
        """Save the mission report as formatted JSON."""
        report_path = Path(path)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(
            json.dumps(self.to_dict(), indent=2),
            encoding="utf-8",
        )
        return report_path
