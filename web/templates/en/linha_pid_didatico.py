"""Teacher demo: 6 robots on the SAME track, each with a classic PID configuration
(P, I, D, PI, PD, PID).

Educational goal:
    Visualize the effect of each PID term in isolation and combined.

How it works:
    - 6 LineFollower robots start from the SAME point on the SAME track.
    - Robot-robot collision is DISABLED (they start overlapped).
    - Each robot has its own PID gains (robot.pid_params attribute).
    - The line_pid_controller_teacher reads robot.pid_params.
    - Lap times per robot appear in the info panel ("Toggle Times").

Configurations:
    B-Bot0: P  only  (kp=3.0,  ki=0.0,  kd=0.0)
    B-Bot1: I  only  (kp=0.0,  ki=0.05, kd=0.0)
    B-Bot2: D  only  (kp=0.0,  ki=0.0,  kd=0.6)
    B-Bot3: PI       (kp=3.0,  ki=0.05, kd=0.0)
    B-Bot4: PD       (kp=3.0,  ki=0.0,  kd=0.6)
    B-Bot5: PID      (kp=3.0,  ki=0.05, kd=0.6)

Default controls:
    Space / Start button  -> start/pause
    Middle mouse button   -> pan | wheel -> zoom
    Toggle Times          -> show/hide per-robot lap times

This template is auto-loaded when opening the "Learn" modal in teacher mode
(class contains "professor IFMG" + keyword).
"""

from pathlib import Path
import math
import sys

import numpy as np

from hivebr.engine import Simulator, load_config
from hivebr.engine.geometry import clamp

# Track path (auto-generated if missing)
TRACK_PATH = Path("config") / "line_track.png"

# ---------------------------------------------------------------------------
# 6 PID GAIN SETS - CLASSIC DIDACTIC CONFIGURATIONS
# ---------------------------------------------------------------------------
GAIN_SETS = [
    {"label": "P",       "kp": 3.0,  "ki": 0.0,  "kd": 0.0,  "base_speed": 0.30, "integral_limit": 1.0},
    {"label": "I",       "kp": 0.0,  "ki": 0.05, "kd": 0.0,  "base_speed": 0.25, "integral_limit": 1.0},
    {"label": "D",       "kp": 0.0,  "ki": 0.0,  "kd": 0.6,  "base_speed": 0.30, "integral_limit": 1.0},
    {"label": "PI",      "kp": 3.0,  "ki": 0.05, "kd": 0.0,  "base_speed": 0.30, "integral_limit": 1.0},
    {"label": "PD",      "kp": 3.0,  "ki": 0.0,  "kd": 0.6,  "base_speed": 0.30, "integral_limit": 1.0},
    {"label": "PID",     "kp": 3.0,  "ki": 0.05, "kd": 0.6,  "base_speed": 0.30, "integral_limit": 1.0},
]

# Integral state per robot (key = id(robot)).
_CTRL_STATE: dict[int, dict] = {}


def line_pid_controller_teacher(robot, world, goal, cfg, dt, lidar_readings=None):
    """Line-following PID with per-robot gains (read from robot.pid_params)."""
    line_map = getattr(world, "line_map", None)
    if line_map is None or not hasattr(robot, "read_line_sensors"):
        return {"v": 0.0, "omega": 0.0}

    robot.read_line_sensors(line_map)
    error = robot.line_error

    # Gains come from robot.pid_params attribute (set in main).
    pid = getattr(robot, "pid_params", None) or cfg.get("line_pid", {})
    base_speed = float(pid.get("base_speed", 0.35))
    kp = float(pid.get("kp", 3.0))
    ki = float(pid.get("ki", 0.0))
    kd = float(pid.get("kd", 0.8))
    integral_limit = float(pid.get("integral_limit", 1.0))

    state = _CTRL_STATE.setdefault(id(robot), {"integral": 0.0, "prev": 0.0})

    if robot.line_lost:
        # Recovery: spin in direction of last known error
        state["integral"] = 0.0
        omega = 1.5 * (1.0 if error >= 0.0 else -1.0)
        velocity = base_speed * 0.4
    else:
        # Standard PID
        state["integral"] = clamp(
            state["integral"] + error * dt, -integral_limit, integral_limit
        )
        derivative = (error - state["prev"]) / dt if dt > 0.0 else 0.0
        omega = kp * error + ki * state["integral"] + kd * derivative
        # Reduce speed proportional to error magnitude
        velocity = base_speed * max(0.15, 1.0 - 0.6 * abs(error))

    state["prev"] = error

    velocity = clamp(velocity, 0.0, robot.max_speed)
    omega = clamp(omega, -robot.max_omega, robot.max_omega)
    return {"v": velocity, "omega": omega}


def main():
    # Load base line follower config
    config = load_config("config/line_follower.yaml")

    # Generate random track (fixed seed for reproducibility)
    from hivebr.engine.robots import LineFollowerRobot
    pontos = LineFollowerRobot.generate_track(TRACK_PATH)
    config["world"]["line_map_image"] = str(TRACK_PATH)

    num_robots = len(GAIN_SETS)

    # Common starting point (same point, same tangent)
    x0, y0, theta0 = LineFollowerRobot.pose_on_track(pontos)

    # Create fleet of 6 line_follower robots at the same point
    config["robots"] = [
        {
            "id": i,
            "type": "line_follower",
            "initial_pose": [x0, y0, theta0],
            "radius": float(config["robot"].get("radius", 0.05)),
        }
        for i in range(num_robots)
    ]

    # Disable robot-robot collision (they start overlapped)
    config["interaction"] = {
        "collision_policy": "none",
        "robot_collision": False,
        "robot_safety_margin": 0.0,
        "resolve_push": 0.0,
        "comm_radius": None,
        "show_robot_links": False,
    }

    # Show per-robot lap times in panel
    config["show_times"] = True

    # Create simulator with teacher controller
    sim = Simulator(config=config, controller=line_pid_controller_teacher)

    # Assign gains to each robot
    for i, robot in enumerate(sim.robots):
        robot.pid_params = dict(GAIN_SETS[i])

    # Print configuration to console
    print(f"=== PID Didactic: {num_robots} robots on same track ===")
    print(f"Start point: ({x0:.2f}, {y0:.2f}, {math.degrees(theta0):.1f}°)")
    print("Robot-robot collision: DISABLED")
    print()
    for i, g in enumerate(GAIN_SETS):
        print(f"  B-Bot{i} [{g['label']:3s}]: kp={g['kp']:.2f}, ki={g['ki']:.2f}, kd={g['kd']:.2f}, v0={g['base_speed']:.2f}")
    print()
    print("Press Space or click Start to begin.")
    print("'Toggle Times' button shows/hides per-robot lap times.")

    sim.run()

    # Final report per robot
    print("\n===== Results by PID configuration =====")
    for i, robot in enumerate(sim.robots):
        g = GAIN_SETS[i]
        stats = robot.lap_statistics()
        tag = f"B-Bot{i} [{g['label']:3s}] (kp={g['kp']:.2f}, ki={g['ki']:.2f}, kd={g['kd']:.2f})"
        if stats["count"]:
            print(
                f"{tag}: {stats['count']} lap(s) | "
                f"avg={stats['mean']:.2f}s | best={stats['best']:.2f}s | worst={stats['worst']:.2f}s"
            )
        elif getattr(robot, "finished", False):
            print(f"{tag}: completed in {robot.finish_time:.2f}s.")
        else:
            print(f"{tag}: stopped at {robot.time:.2f}s without completing laps.")


if __name__ == "__main__":
    main()