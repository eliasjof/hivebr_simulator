"""Activity: stop at the finish stripe.

The robot follows the track with a proportional controller. At the starting
point there is a black cross stripe: when the robot comes back to it, all
sensors see the line at the same time and the robot must stop.

Your task:
  1. complete chegou() to detect the finish stripe;
  2. run the simulation and check for the CHEGADA DETECTADA message.

The normalized error ranges from -1 (line to the right) to +1 (line to the left).
"""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from hivebr.engine import Simulator, load_config
from hivebr.engine.robots import LineFollowerRobot

TRACK_PATH = Path("config") / "line_chegada.png"
RESOLUCAO = 0.005          # meters per pixel (same as the track generator)
KP = 3.0
BASE = 0.28
LIMIAR = 0.55              # reading above this = sensor on the line
LARGURA_FAIXA = 0.14       # cross stripe length (m)


def desenhar_faixa(path, pontos):
    """Draw a black stripe perpendicular to the track at the first point."""
    imagem = Image.open(path)
    draw = ImageDraw.Draw(imagem)
    x0, y0 = pontos[0]
    x1, y1 = pontos[12 % len(pontos)]
    theta = np.arctan2(y1 - y0, x1 - x0)
    nx, ny = -np.sin(theta), np.cos(theta)
    meio = LARGURA_FAIXA / 2.0
    largura = max(1, int(round(0.02 / RESOLUCAO)))
    altura = imagem.height
    a = ((x0 + nx * meio) / RESOLUCAO, (altura - 1) - (y0 + ny * meio) / RESOLUCAO)
    b = ((x0 - nx * meio) / RESOLUCAO, (altura - 1) - (y0 - ny * meio) / RESOLUCAO)
    draw.line([a, b], fill=(0, 0, 0), width=largura)
    imagem.save(path)


def chegou(robot):
    """True when the finish stripe is under every sensor."""
    # TODO: use robot.sensor_readings and LIMIAR. Return True when every
    # reading is above the threshold (all sensors on the line).
    return False


def controlador_chegada(robot, world, goal, cfg, dt, lidar_readings=None):
    line_map = getattr(world, "line_map", None)
    if line_map is None or not hasattr(robot, "read_line_sensors"):
        return {"v": 0.0, "omega": 0.0}

    robot.read_line_sensors(line_map)

    if chegou(robot):
        if not getattr(robot, "_chegada_anunciada", False):
            print("CHEGADA DETECTADA")
            robot._chegada_anunciada = True
        return {"v": 0.0, "omega": 0.0}

    erro = robot.line_error
    omega = KP * erro
    # Slow down when the deviation grows to leave time to correct.
    v = BASE * max(0.2, 1.0 - 0.7 * abs(erro))
    omega = max(-robot.max_omega, min(robot.max_omega, omega))
    return {"v": v, "omega": omega}


def rodar(sim, limite=100.0):
    while sim.running:
        sim.step()
        if getattr(sim.robot, "_chegada_anunciada", False) or sim.sim_time > limite:
            sim.running = False


if __name__ == "__main__":
    config = load_config("config/line_follower.yaml")
    pontos = LineFollowerRobot.generate_track(TRACK_PATH)
    desenhar_faixa(TRACK_PATH, pontos)
    config["world"]["line_map_image"] = str(TRACK_PATH)

    sim = Simulator(config=config, controller=controlador_chegada)
    # Start just before the stripe: the sensor bar has already passed it, so
    # the robot must drive a full lap before finding it again.
    x0, y0, theta0 = sim.robot.set_pose_on_track(pontos, index=len(pontos) - 1)

    print(f"Track: {len(pontos)} points")
    print("Stop the robot when every sensor crosses the finish stripe.")
    rodar(sim)

    print(f"Laps: {len(sim.robot.lap_times)}")
    if sim.robot.lap_times:
        print(f"Best lap: {min(sim.robot.lap_times):.2f} s")
    print("Simulation finished.")
