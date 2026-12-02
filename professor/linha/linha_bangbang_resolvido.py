"""Solução do professor: seguidor de linha com controle bang-bang.

Esta é a versão resolvida da atividade ``linha-bangbang``. O arquivo fica em
``professor/linha`` e não entra no build do HiveBr Web.

O robô lê a linha com sensores TCRT5000. O erro normalizado vale -1 quando a
linha está à direita, +1 quando está à esquerda e 0 quando está centrada.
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

    # Resposta liga-desliga: o sinal do erro escolhe o sentido da correção.
    # Quando a linha se perde, line_error mantém o último sinal e o robô gira
    # para o lado onde ela foi vista por último.
    if erro > LIMIAR:
        omega = OMEGA
    elif erro < -LIMIAR:
        omega = -OMEGA
    else:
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

    print(f"Pista: {len(pontos)} pontos")
    print(f"Pose inicial: ({x0:.2f}, {y0:.2f})")
    rodar(sim)

    print(f"Voltas: {len(sim.robot.lap_times)}")
    print(f"Tempo total: {sim.robot.time:.2f} s")
    print("Simulacao encerrada.")
