"""Teacher demo: 6 robots on the SAME track, each with a classic PID configuration
(P, I, D, PI, PD, PID).

Based on the teacher's solution in `professor/linha/linha_pid_resolvido.py`,
uses the `ControladorPID` class with integral saturation (anti-windup).

Educational goal:
    Visualize the effect of each PID term in isolation and combined.

How it works:
    - 6 LineFollower robots start from the SAME point on the SAME track.
    - Robot-robot collision is DISABLED (they start overlapped).
    - Each robot has its own `ControladorPID` instance with specific gains.
    - Linear velocity: `v = BASE * (1 - |error|)` (reduces in curves).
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

import numpy as np

from hivebr.engine import Simulator, load_config
from hivebr.engine.robots import LineFollowerRobot

TRACK_PATH = Path("config") / "line_track.png"
BASE = 0.30
MAX_OMEGA = 8.0  # maximum angular velocity (rad/s) for every robot

# Teacher option: generate the comparison charts at the end of the run.
# Set it to False to run the demo in the simulator only.
SHOW_CHARTS = True

# |error| below this value counts as "on the line" in the report.
ON_LINE_THRESHOLD = 0.05

# ---------------------------------------------------------------------------
# TEACHER'S PID CLASS (with anti-windup via integral saturation)
# ---------------------------------------------------------------------------
class ControladorPID:
    """Discrete PID with integral limit (anti-windup)."""

    def __init__(self, kp, ki, kd, integral_limit):
        self.kp = float(kp)
        self.ki = float(ki)
        self.kd = float(kd)
        self.integral_limit = float(integral_limit)
        self.integral = 0.0
        self.previous = 0.0

    def update(self, error, dt):
        """Returns omega for the current error."""
        # Integrate error and saturate accumulator to avoid windup.
        self.integral += error * dt
        self.integral = max(-self.integral_limit, min(self.integral_limit, self.integral))

        derivative = (error - self.previous) / dt if dt > 0.0 else 0.0
        self.previous = error

        return self.kp * error + self.ki * self.integral + self.kd * derivative


# ---------------------------------------------------------------------------
# 6 PID GAIN SETS - CLASSIC DIDACTIC CONFIGURATIONS
# Each dict creates an independent ControladorPID instance.
# ---------------------------------------------------------------------------
GAIN_SETS = [
    {"label": "P",       "kp": 8.0,  "ki": 0.0,  "kd": 0.0,  "integral_limit": 8.0},
    {"label": "I",       "kp": 0.0,  "ki": 0.1,  "kd": 0.0,  "integral_limit": 8.0},
    {"label": "D",       "kp": 0.0,  "ki": 0.0,  "kd": 0.3,  "integral_limit": 8.0},
    {"label": "PI",      "kp": 8.0,  "ki": 0.1,  "kd": 0.0,  "integral_limit": 8.0},
    {"label": "PD",      "kp": 8.0,  "ki": 0.0,  "kd": 0.3,  "integral_limit": 8.0},
    {"label": "PID",     "kp": 8.0,  "ki": 0.1,  "kd": 0.3,  "integral_limit": 8.0},
]

# PID instances per robot (key = id(robot)).
_PID_INSTANCES: dict[int, ControladorPID] = {}

# |error| samples per robot (key = id(robot)) for the report and charts.
_RUN_STATS: dict[int, dict] = {}


def line_pid_controller_teacher(robot, world, goal, cfg, dt, lidar_readings=None):
    """Line-following controller using per-robot ControladorPID (robot.pid_params)."""
    line_map = getattr(world, "line_map", None)
    if line_map is None or not hasattr(robot, "read_line_sensors"):
        return {"v": 0.0, "omega": 0.0}

    robot.read_line_sensors(line_map)
    error = robot.line_error

    # Record |error| samples for the teacher report/charts.
    stats = _RUN_STATS.setdefault(id(robot), {"times": [], "errors": []})
    stats["times"].append(float(robot.time))
    stats["errors"].append(abs(float(error)))

    # Retrieve or create PID instance for this robot
    pid = _PID_INSTANCES.get(id(robot))
    if pid is None:
        params = getattr(robot, "pid_params", None)
        if params is None:
            return {"v": 0.0, "omega": 0.0}
        pid = ControladorPID(
            params["kp"], params["ki"], params["kd"], params["integral_limit"]
        )
        _PID_INSTANCES[id(robot)] = pid

    # Compute omega via PID
    omega = pid.update(error, dt)
    omega = max(-robot.max_omega, min(robot.max_omega, omega))

    # Linear velocity: reduce proportional to absolute error
    # Teacher's formula: v = BASE * (1 - |error|)
    velocity = BASE * (1.0 - abs(error))
    velocity = max(0.10, min(velocity, robot.max_speed))

    return {"v": velocity, "omega": omega}


def _pid_summary(sim):
    """Summarize the recorded samples: mean error, max error and % on line."""
    rows = []
    for i, robot in enumerate(sim.robots):
        stats = _RUN_STATS.get(id(robot)) or {}
        errors = stats.get("errors") or []
        if not errors:
            continue
        rows.append(
            {
                "index": i,
                "label": GAIN_SETS[i]["label"],
                "times": stats["times"],
                "errors": errors,
                "mean": sum(errors) / len(errors),
                "max": max(errors),
                "on_line": 100.0
                * sum(1 for e in errors if e <= ON_LINE_THRESHOLD)
                / len(errors),
            }
        )
    return rows


def print_pid_metrics(sim):
    """Print the mean/max error table per configuration."""
    rows = _pid_summary(sim)
    if not rows:
        return
    print("\n===== Tracking metrics (normalized |error|) =====")
    for row in rows:
        print(
            f"  B-Bot{row['index']} [{row['label']:3s}]: "
            f"mean={row['mean']:.3f} | max={row['max']:.3f} | "
            f"on line={row['on_line']:.0f}%"
        )


def plot_pid_stats(sim):
    """Build the comparison charts for the 6 controllers (teacher option)."""
    rows = _pid_summary(sim)
    if not rows:
        return

    import matplotlib.pyplot as plt

    labels = [row["label"] for row in rows]
    positions = list(range(len(rows)))
    width = 0.38

    # Figure 1: mean and maximum error per configuration.
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(
        [p - width / 2 for p in positions],
        [row["mean"] for row in rows],
        width,
        label="Mean |e|",
    )
    ax.bar(
        [p + width / 2 for p in positions],
        [row["max"] for row in rows],
        width,
        label="Max |e|",
    )
    ax.set_xticks(positions)
    ax.set_xticklabels(labels)
    ax.set_xlabel("Configuration")
    ax.set_ylabel("Normalized error (0 = line center)")
    ax.set_title("Line-following error per PID configuration")
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend()
    plt.show()

    # Figure 2: absolute error over time.
    fig, ax = plt.subplots(figsize=(7, 4))
    for row in rows:
        # Cap at ~1500 points per robot to keep the browser figure light.
        stride = max(1, len(row["times"]) // 1500)
        ax.plot(
            row["times"][::stride],
            row["errors"][::stride],
            label=f"{row['label']} ({row['on_line']:.0f}% on line)",
        )
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Normalized |error|")
    ax.set_title("Absolute error over time")
    ax.grid(True, alpha=0.3)
    ax.legend(ncol=2, fontsize=8)
    plt.show()


def main():
    # Clear samples from the previous run (reopening/repeating does not stack).
    _RUN_STATS.clear()

    # Load base line follower config
    config = load_config("config/line_follower.yaml")

    # Generate random track (fixed seed for reproducibility)
    pontos = LineFollowerRobot.generate_track(TRACK_PATH)
    config["world"]["line_map_image"] = str(TRACK_PATH)

    # Same turning limit for every robot (rad/s)
    config["robot"]["max_omega"] = MAX_OMEGA

    num_robots = len(GAIN_SETS)

    # Create the fleet of 6 line_follower robots. The final pose is applied
    # right below with `robot.set_pose_on_track`, as in the other activities.
    start_pose = list(config["robot"].get("initial_pose", [0.0, 0.0, 0.0]))
    config["robots"] = [
        {
            "id": i,
            "type": "line_follower",
            "initial_pose": start_pose,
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

    # Put every robot on the SAME start point/tangent and assign its PID gains
    x0, y0, theta0 = 0.0, 0.0, 0.0
    for i, robot in enumerate(sim.robots):
        x0, y0, theta0 = robot.set_pose_on_track(pontos)
        robot.pid_params = dict(GAIN_SETS[i])

    # Print configuration to console
    print(f"=== PID Didactic: {num_robots} robots on same track ===")
    print(f"Start point: ({x0:.2f}, {y0:.2f}, {math.degrees(theta0):.1f}°)")
    print("Robot-robot collision: DISABLED")
    print(f"Maximum angular velocity: {MAX_OMEGA:.1f} rad/s")
    print("Velocity: v = BASE * (1 - |error|)")
    print()
    for i, g in enumerate(GAIN_SETS):
        print(f"  B-Bot{i} [{g['label']:3s}]: kp={g['kp']:.2f}, ki={g['ki']:.2f}, kd={g['kd']:.2f}, int_lim={g['integral_limit']:.1f}")
    print()
    print("Press Space or click Start to begin.")
    print("'Toggle Times' button shows/hides per-robot lap times.")
    print(f"Charts at the end: {'ENABLED' if SHOW_CHARTS else 'disabled'}")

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

    # Tracking metrics (always in the console) and charts (teacher option)
    print_pid_metrics(sim)
    if SHOW_CHARTS:
        plot_pid_stats(sim)
        print("Charts generated in the Figures tab.")


if __name__ == "__main__":
    main()