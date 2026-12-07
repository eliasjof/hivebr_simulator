"""Atividade: parada na faixa de chegada.

O robô segue a pista com um controlador proporcional. No ponto inicial existe
uma faixa preta transversal: quando o robô volta a ela, todos os sensores
enxergam a linha ao mesmo tempo e o robô deve parar.

Sua tarefa:
  1. complete chegou() para detectar a faixa de chegada;
  2. rode a simulação e confira a mensagem CHEGADA DETECTADA.

O erro normalizado vale -1 (linha à direita) a +1 (linha à esquerda).
"""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from hivebr.engine import Simulator, load_config
from hivebr.engine.robots import LineFollowerRobot

TRACK_PATH = Path("config") / "line_chegada.png"
RESOLUCAO = 0.005          # metros por pixel (igual ao gerador da pista)
KP = 3.0
BASE = 0.28
LIMIAR = 0.55              # leitura acima disso = sensor sobre a linha
LARGURA_FAIXA = 0.14       # comprimento da faixa transversal (m)


def desenhar_faixa(path, pontos):
    """Desenha uma faixa preta perpendicular à pista no primeiro ponto."""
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
    """True quando a faixa de chegada está sob todos os sensores."""
    # TODO: use robot.sensor_readings e LIMIAR. Retorne True quando todas as
    # leituras estiverem acima do limiar (todos os sensores na linha).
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
    # Reduz a velocidade quando o desvio cresce para dar tempo de corrigir.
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
    # Começa logo antes da faixa: a barra de sensores já passou por ela e o
    # robô precisa dar uma volta inteira para reencontrá-la.
    x0, y0, theta0 = sim.robot.set_pose_on_track(pontos, index=len(pontos) - 1)

    print(f"Pista: {len(pontos)} pontos")
    print("Pare o robô quando todos os sensores cruzarem a faixa de chegada.")
    rodar(sim)

    print(f"Voltas: {len(sim.robot.lap_times)}")
    if sim.robot.lap_times:
        print(f"Melhor volta: {min(sim.robot.lap_times):.2f} s")
    print("Simulacao encerrada.")
