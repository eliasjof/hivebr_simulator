"""Activity: line follower with bang-bang control.

The robot reads the line with TCRT5000 sensors. The normalized error is -1 when
the line is to the right, +1 when it is to the left and 0 when it is centered.

Complete the on-off control: if the error crosses LIMIAR, turn one way; if it
crosses -LIMIAR, turn the other way; otherwise go straight.
"""

from pathlib import Path

from hivebr.engine import Simulator, load_config
from hivebr.engine.robots import LineFollowerRobot

TRACK_PATH = Path("config") / "line_track.png"
LIMIAR = 0.15
OMEGA = 1.2
BASE = 0.25


def controlador_bangbang(robot, world, goal, cfg, dt, lidar_readings=None):
    line_map = getattr(world, "line_map", None)
    if line_map is None or not hasattr(robot, "read_line_sensors"):
        return {"v": 0.0, "omega": 0.0}

    robot.read_line_sensors(line_map)
    erro = robot.line_error

    # TODO: replace with if/elif/else using LIMIAR and OMEGA.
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

    sim = Simulator(config=config, controller=controlador_bangbang)
    x0, y0, theta0 = sim.robot.set_pose_on_track(pontos)

    print(f"Track: {len(pontos)} points")
    print(f"Initial pose: ({x0:.2f}, {y0:.2f})")
    rodar(sim)

    print(f"Laps: {len(sim.robot.lap_times)}")
    print(f"Total time: {sim.robot.time:.2f} s")
    print("Simulation finished.")
