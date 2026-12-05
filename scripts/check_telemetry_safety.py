"""Assess the latest recorded telemetry against AURORA safety checks."""

import argparse
import json
import time
from pathlib import Path

from aurora.telemetry.health import classify_telemetry_source
from aurora.telemetry.models import TelemetrySnapshot
from aurora.telemetry.safety import assess_telemetry_safety


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--telemetry",
        default="datasets/sitl_telemetry_latest.json",
    )
    args = parser.parse_args()

    path = Path(args.telemetry)
    data = json.loads(path.read_text(encoding="utf-8"))
    snapshot = TelemetrySnapshot.from_dict(data)

    age = max(0.0, time.time() - path.stat().st_mtime)
    link_status = classify_telemetry_source(
        snapshot.source,
        age,
    )
    report = assess_telemetry_safety(
        snapshot,
        telemetry_status=link_status,
    ).to_dict()

    result = {
        "telemetry_age_seconds": round(age, 2),
        "telemetry_source": snapshot.source,
        "telemetry_status": link_status,
        "safety_assessment": report,
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
