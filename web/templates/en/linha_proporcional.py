"""Activity: line follower with proportional control.

Proportional control uses the continuous error: the larger the deviation, the
larger the correction. Complete omega = KP * erro and compare it with bang-bang.

The normalized error ranges from -1 (line to the right) to +1 (line to the left).
"""

from pathlib import Path

from hivebr.engine import Simulator, load_config
from hivebr.engine.robots import LineFollowerRobot

TRACK_PATH = Path("config") / "line_track.png"
KP = 3.0
BASE = 0.28


def controlador_proporcional(robot, world, goal, cfg, dt, lidar_readings=None):
    line_map = getattr(world, "line_map", None)
    if line_map is None or not hasattr(robot, "read_line_sensors"):
        return {"v": 0.0, "omega": 0.0}

    robot.read_line_sensors(line_map)
    erro = robot.line_error

    # TODO: omega = KP * erro. Reduce v when the error is large.
    # When the line is lost, line_error keeps the last sign: use it to recover.
    omega = 0.0
    v = BASE

    omega = max(-robot.max_omega, min(robot.max_omega, omega))
    return {"v": v, "omega": omega}


def rodar(sim, voltas=1, limite=90.0):
    while sim.running:
        sim.step()
        if len(sim.robot.lap_times) >= voltas or sim.sim_time > limite:
            sim.running = False


if __name__ == "__main__":
    config = load_config("config/line_follower.yaml")
    pontos = LineFollowerRobot.generate_track(TRACK_PATH)
    config["world"]["line_map_image"] = str(TRACK_PATH)

    sim = Simulator(config=config, controller=controlador_proporcional)
    x0, y0, theta0 = sim.robot.set_pose_on_track(pontos)

    print(f"Track: {len(pontos)} points")
    print(f"Gain KP: {KP}")
    rodar(sim)

    print(f"Laps: {len(sim.robot.lap_times)}")
    if sim.robot.lap_times:
        print(f"Best lap: {min(sim.robot.lap_times):.2f} s")
    print("Simulation finished.")
