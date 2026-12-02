"""Atividade: seguidor de linha com velocidades das rodas.

O robo le a linha com sensores TCRT5000. O erro normalizado vale -1 quando a
linha esta a direita, +1 quando esta a esquerda e 0 quando esta centrada.

Em vez de devolver direto (v, omega), esta atividade calcula a velocidade de
cada roda, como no codigo de um Arduino:

    motor_esquerda.setSpeed(velocidade_esquerda)
    motor_direita.setSpeed(velocidade_direita)

A funcao acionar_rodas() converte as duas velocidades para o comando (v, omega)
que o simulador entende.
"""

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from hivebr.engine import Simulator, load_config

TRACK_PATH = Path("config") / "line_track.png"
VELOCIDADE = 0.28              # velocidade base de cada roda (m/s)
GANHO_RODA = 0.20              # correcao proporcional aplicada as rodas
DISTANCIA_ENTRE_RODAS = 0.10   # bitola do robo (m)


def gerar_pista(caminho=TRACK_PATH, largura=4.0, altura=3.0, resolucao=0.005, seed=7):
    rng = np.random.default_rng(seed)
    width_px = int(round(largura / resolucao))
    height_px = int(round(altura / resolucao))
    t = np.linspace(0.0, 2.0 * np.pi, 2000, endpoint=False)
    radius = np.ones_like(t)
    for k in (2, 3, 4):
        amplitude = rng.uniform(0.03, 0.08) / k
        phase = rng.uniform(0.0, 2.0 * np.pi)
        radius += amplitude * np.cos(k * t + phase)
    radius = np.clip(radius, 0.75, 1.05)

    cx, cy = largura / 2.0, altura / 2.0
    rx, ry = largura * 0.36, altura * 0.36
    xs = cx + rx * radius * np.cos(t)
    ys = cy + ry * radius * np.sin(t)

    image = Image.new("RGB", (width_px, height_px), (255, 255, 255))
    draw = ImageDraw.Draw(image)
    line_px = max(1, int(round(0.02 / resolucao)))
    pontos = [(x / resolucao, (height_px - 1) - y / resolucao) for x, y in zip(xs, ys)]
    draw.line(pontos + [pontos[0]], fill=(0, 0, 0), width=line_px, joint="curve")
    caminho.parent.mkdir(parents=True, exist_ok=True)
    image.save(caminho)
    return np.column_stack([xs, ys])


def pose_inicial(pontos, index=0, lookahead=12):
    n = len(pontos)
    p0 = pontos[index % n]
    p1 = pontos[(index + lookahead) % n]
    theta = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    return float(p0[0]), float(p0[1]), float(theta)


def acionar_rodas(robot, velocidade_esquerda, velocidade_direita):
    """Converte as velocidades das rodas para (v, omega), como no Arduino.

    O Arduino aciona cada motor separadamente; o simulador resume o par em
    velocidade linear e angular pela cinematica do robo diferencial:

        v = (v_esq + v_dir) / 2
        omega = (v_dir - v_esq) / bitola
    """
    limite = robot.max_speed
    v_esq = max(-limite, min(limite, velocidade_esquerda))
    v_dir = max(-limite, min(limite, velocidade_direita))
    v = 0.5 * (v_esq + v_dir)
    omega = (v_dir - v_esq) / DISTANCIA_ENTRE_RODAS
    omega = max(-robot.max_omega, min(robot.max_omega, omega))
    return {"v": v, "omega": omega}


def controlador_rodas(robot, world, goal, cfg, dt, lidar_readings=None):
    line_map = getattr(world, "line_map", None)
    if line_map is None or not hasattr(robot, "read_line_sensors"):
        return {"v": 0.0, "omega": 0.0}

    robot.read_line_sensors(line_map)
    erro = robot.line_error

    # TODO: calcule a correcao a partir de `erro` e aplique nas duas rodas.
    # Linha a esquerda (erro > 0): a roda esquerda desacelera e a direita
    # acelera. Linha a direita (erro < 0): o contrario.
    # Dica: use GANHO_RODA * erro. Quando a linha se perde, o erro mantem o
    # ultimo sinal, entao a mesma formula serve para reencontrar a pista.
    correcao = 0.0
    velocidade_esquerda = VELOCIDADE - correcao
    velocidade_direita = VELOCIDADE + correcao

    return acionar_rodas(robot, velocidade_esquerda, velocidade_direita)


def rodar(sim, voltas=1, limite=90.0):
    while sim.running:
        sim.step()
        if len(sim.robot.lap_times) >= voltas or sim.sim_time > limite:
            sim.running = False


if __name__ == "__main__":
    config = load_config("config/line_follower.yaml")
    pontos = gerar_pista()
    config["world"]["line_map_image"] = str(TRACK_PATH)

    sim = Simulator(config=config, controller=controlador_rodas)
    x0, y0, theta0 = pose_inicial(pontos)
    sim.robot.set_initial_pose(x0, y0, theta0)

    print(f"Pista: {len(pontos)} pontos")
    print(f"Velocidade base: {VELOCIDADE:.2f} m/s | bitola: {DISTANCIA_ENTRE_RODAS:.2f} m")
    rodar(sim)

    print(f"Voltas: {len(sim.robot.lap_times)}")
    print(f"Tempo total: {sim.robot.time:.2f} s")
    print("Simulacao encerrada.")
