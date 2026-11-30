from pathlib import Path

from aurora.geospatial.search_grid import SearchGridPlanner
from aurora.autonomy.mission_planning.waypoints import MissionPlan
from aurora.autonomy.mission_planning.export import (
    MissionHome,
    MAV_FRAME_GLOBAL_RELATIVE_ALT,
    export_qgc_wpl,
)

# Create a small sample search area.
grid = SearchGridPlanner(
    southwest=(49.8720, 8.6500),
    northeast=(49.8730, 8.6520),
    lane_spacing_m=20,
    altitude_m=30,
    speed_m_s=3,
)

# Convert the search grid into a validated mission plan.
mission = MissionPlan.from_search_grid(grid)

# Define a planned home position.
home = MissionHome(
    latitude=49.8710,
    longitude=8.6490,
    altitude_m=120.0,
)

# Export a local QGroundControl WPL 110 file.
output = Path("datasets/m17_sample_mission.waypoints")

export_qgc_wpl(
    mission_plan=mission,
    output_path=output,
    home=home,
    waypoint_frame=MAV_FRAME_GLOBAL_RELATIVE_ALT,
)

print("Sample mission exported successfully.")
print(f"File: {output.resolve()}")
print(f"Navigation waypoints: {len(mission.waypoints)}")
print(f"Execution status: {mission.execution_status}")
print("No UAV connection or mission upload was performed.")