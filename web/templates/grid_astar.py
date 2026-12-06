"""Atividade: planejamento de caminho com A* em uma grade.

O A* e o BFS com uma fila de prioridade: cada celula tem custo g (passos desde o
inicio) e heuristica h (distancia estimada ate o alvo). A fila ordena por f = g + h.

Complete heuristica(), astar() e reconstruir_caminho(). O console deve mostrar
expandidos=<numero de celulas expandidas>.
"""

import heapq
import math
from collections import deque

import numpy as np

from hivebr.engine import Simulator, load_config

LARGURA, ALTURA = 7.5, 5.0
RESOLUCAO = 0.1875
INICIO = (0.75, 0.75)
ALVO = (6.375, 3.375)
OBSTACULOS = [(2.25, 1.5, 0.45), (4.125, 2.625, 0.525), (5.25, 1.312, 0.375)]
RAIO_ROBO = 0.075
MARGEM = 0.169

VMAX = 1.2
KP_DIST = 1.5
KP_ANG = 4.0


def construir_grade():
    nx = int(LARGURA / RESOLUCAO)
    ny = int(ALTURA / RESOLUCAO)
    grade = np.zeros((nx, ny), dtype=bool)
    for i in range(nx):
        for j in range(ny):
            x = (i + 0.5) * RESOLUCAO
            y = (j + 0.5) * RESOLUCAO
            for ox, oy, raio in OBSTACULOS:
                if math.hypot(x - ox, y - oy) <= raio + RAIO_ROBO + MARGEM:
                    grade[i, j] = True
                    break
    return grade


def celula(ponto):
    return (int(ponto[0] / RESOLUCAO), int(ponto[1] / RESOLUCAO))


def centro(celula_):
    return ((celula_[0] + 0.5) * RESOLUCAO, (celula_[1] + 0.5) * RESOLUCAO)


def vizinhos(celula_, grade):
    x, y = celula_
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
        nx, ny = x + dx, y + dy
        if 0 <= nx < grade.shape[0] and 0 <= ny < grade.shape[1] and not grade[nx, ny]:
            yield (nx, ny)


def heuristica(a, b):
    """Distancia estimada entre duas celulas (Manhattan ou Euclidiana)."""
    # TODO: use math.hypot ou |dx| + |dy|.
    return 0.0


def astar(grade, inicio, objetivo):
    """Devolve (pais, expandidos) ou (None, 0)."""
    # TODO: use heapq, custos g e f e um conjunto fechado.
    return None, 0


def reconstruir_caminho(pais, inicio, objetivo):
    # TODO: volte do objetivo ao inicio usando o dicionario de pais.
    return None


def caminho_para_waypoints(caminho):
    return [(x, y, math.nan) for x, y in (centro(c) for c in caminho)]


def normaliza(angulo):
    return math.atan2(math.sin(angulo), math.cos(angulo))


def controlador(robot, world, goal, cfg, dt, lidar_readings=None):
    if goal is None:
        return {"v": 0.0, "omega": 0.0}
    dx, dy = goal[0] - robot.x, goal[1] - robot.y
    dist = math.hypot(dx, dy)
    if dist < 0.03:
        return {"v": 0.0, "omega": 0.0}
    ang = normaliza(math.atan2(dy, dx) - robot.theta)
    v = min(VMAX, KP_DIST * dist) * max(0.0, math.cos(ang))
    omega = max(-robot.max_omega, min(robot.max_omega, KP_ANG * ang))
    return {"v": v, "omega": omega}


def rodar(sim, limite=90.0):
    while sim.running:
        sim.step()
        if not sim.waypoints.has_waypoint() or sim.sim_time > limite:
            sim.running = False


if __name__ == "__main__":
    grade = construir_grade()
    inicio = celula(INICIO)
    objetivo = celula(ALVO)

    pais, expandidos = astar(grade, inicio, objetivo)
    if pais is None:
        print("A* ainda nao implementado.")
        caminho = [inicio]
    else:
        caminho = reconstruir_caminho(pais, inicio, objetivo)
        if not caminho:
            print("Caminho nao encontrado.")
            caminho = [inicio]
        else:
            print(f"expandidos={expandidos}")
            print(f"caminho={len(caminho)}")

    config = load_config("config/default.yaml")
    config["robot"]["initial_pose"] = [INICIO[0], INICIO[1], 0.0]
    config["obstacles"] = [{"x": x, "y": y, "radius": r} for x, y, r in OBSTACULOS]
    config["waypoints"]["goal_tolerance"] = 0.075

    sim = Simulator(config=config, controller=controlador)
    waypoints = caminho_para_waypoints(caminho)
    waypoints[-1] = (ALVO[0], ALVO[1], math.nan)
    sim.set_robot_waypoints(0, waypoints)

    print(f"Celulas livres: {int((~grade).sum())}")
    rodar(sim)
    print(f"Posicao final: ({sim.robot.x:.2f}, {sim.robot.y:.2f})")
    print("Simulacao encerrada.")
