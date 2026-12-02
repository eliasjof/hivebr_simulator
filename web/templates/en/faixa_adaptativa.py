"""Activity: line follower with adaptive speed.

The larger the line error, the slower the robot must drive so it does not lose
the track. Complete velocidade_adaptativa() and correcao(): the first reduces
the speed with |error| and the second returns omega = KP * error.

The normalized error ranges from -1 (line to the right) to +1 (line to the left).
"""

from pathlib import Path

from hivebr.engine import Simulator, load_config
from hivebr.engine.robots import LineFollowerRobot

TRACK_PATH = Path("config") / "line_track.png"
KP = 3.0
BASE = 0.28
VELOCIDADE_MINIMA = 0.10


def velocidade_adaptativa(erro):
    """Linear speed for the current error (never below VELOCIDADE_MINIMA)."""
    # TODO: BASE * (1 - 0.35 * abs(erro)), clamped by VELOCIDADE_MINIMA.
    raise NotImplementedError


def correcao(erro):
    """Angular speed of the proportional controller."""
    # TODO: return KP * erro.
    raise NotImplementedError


def controlador_adaptativo(robot, world, goal, cfg, dt, lidar_readings=None):
    line_map = getattr(world, "line_map", None)
    if line_map is None or not hasattr(robot, "read_line_sensors"):
        return {"v": 0.0, "omega": 0.0}

    robot.read_line_sensors(line_map)
    erro = robot.line_error

    v = velocidade_adaptativa(erro)
    omega = correcao(erro)
    omega = max(-robot.max_omega, min(robot.max_omega, omega))
    v = max(0.0, min(robot.max_speed, v))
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

    sim = Simulator(config=config, controller=controlador_adaptativo)
    x0, y0, theta0 = sim.robot.set_pose_on_track(pontos)

    print(f"Track: {len(pontos)} points")
    rodar(sim)

    print(f"Laps: {len(sim.robot.lap_times)}")
    if sim.robot.lap_times:
        print(f"Best lap: {min(sim.robot.lap_times):.2f} s")
    print("Simulation finished.")
