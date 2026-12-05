# M25 — SITL Mission Execution

## Environment
- ArduPilot ArduCopter SITL
- Mission Planner connected through MAVLink UDP port 14551
- AURORA telemetry received through UDP port 14550
- Simulated home: 49.8720, 8.6500, 144 m
- No physical UAV or flight controller used

## Mission
- 22 uploaded mission entries
- Home position
- Change speed command: 3 m/s
- Takeoff command: 30 m
- 18 search waypoints
- Return-to-launch command

## Successful mission-start procedure
1. Confirm SITL is running at the intended Darmstadt coordinates.
2. Connect Mission Planner to SITL.
3. Upload the corrected 22-entry mission.
4. Select GUIDED mode.
5. Arm normally using Mission Planner.
6. Switch to AUTO mode.
7. Select Mission Start from the MAVLink action menu.
8. Confirm the simulated aircraft begins the mission.

## Verification status
- Mission upload: confirmed
- Mission start: confirmed by operator
- Simulated flight initiation: reported by operator
- Full waypoint completion: not yet verified
- Return-to-launch completion: not yet verified
- Physical flight testing: not performed

## Safety and limitations
This milestone documents simulation-only testing.
It does not establish real-world flight readiness.
The AURORA telemetry integration remains read-only.
