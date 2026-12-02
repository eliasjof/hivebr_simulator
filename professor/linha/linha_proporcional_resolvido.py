"""Solução do professor: seguidor de linha com controle proporcional.

Esta é a versão resolvida da atividade ``linha-proporcional``. O arquivo fica
em ``professor/linha`` e não entra no build do HiveBr Web.

O erro normalizado vale -1 (linha à direita) a +1 (linha à esquerda).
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

    # Correção proporcional: quanto maior o desvio, maior a velocidade angular.
    # A velocidade linear cai nos desvios grandes para dar tempo de corrigir.
    omega = KP * erro
    v = BASE * max(0.35, 1.0 - 0.5 * abs(erro))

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

    print(f"Pista: {len(pontos)} pontos")
    print(f"Ganho KP: {KP}")
    rodar(sim)

    print(f"Voltas: {len(sim.robot.lap_times)}")
    if sim.robot.lap_times:
        print(f"Melhor volta: {min(sim.robot.lap_times):.2f} s")
    print("Simulacao encerrada.")
