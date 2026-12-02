"""Atividade: seguidor de linha com velocidade adaptativa.

Quanto maior o erro de linha, mais devagar o robo deve andar para nao perder a
pista. Complete velocidade_adaptativa() e correcao(): a primeira reduz a
velocidade com |erro| e a segunda devolve omega = KP * erro.

O erro normalizado vale -1 (linha a direita) a +1 (linha a esquerda).
"""

from pathlib import Path

from hivebr.engine import Simulator, load_config
from hivebr.engine.robots import LineFollowerRobot

TRACK_PATH = Path("config") / "line_track.png"
KP = 3.0
BASE = 0.28
VELOCIDADE_MINIMA = 0.10


def velocidade_adaptativa(erro):
    """Velocidade linear para o erro atual (nunca abaixo de VELOCIDADE_MINIMA)."""
    # TODO: BASE * (1 - 0.35 * abs(erro)), limitada por VELOCIDADE_MINIMA.
    raise NotImplementedError


def correcao(erro):
    """Velocidade angular do controle proporcional."""
    # TODO: devolva KP * erro.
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

    print(f"Pista: {len(pontos)} pontos")
    rodar(sim)

    print(f"Voltas: {len(sim.robot.lap_times)}")
    if sim.robot.lap_times:
        print(f"Melhor volta: {min(sim.robot.lap_times):.2f} s")
    print("Simulacao encerrada.")
