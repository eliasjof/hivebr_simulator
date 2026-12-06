"""Activity: path planning with RRT*.

RRT* is an RRT that improves the tree: when inserting a node it chooses the
lowest-cost parent (choose_parent) and rewires neighbours that become shorter
(rewire).

Complete choose_parent(), rewire() and planejar_rrt_star(). The console must show
caminho=<number of points> and otimizado=True; the figure shows the tree and path.
"""

import math

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Circle

from hivebr.engine import Simulator, load_config

INICIO = np.array([0.75, 0.75])
ALVO = np.array([6.375, 3.375])
LIMITES = (0.188, 7.312, 0.188, 4.812)
OBSTACULOS = [(2.25, 1.5, 0.45), (4.125, 2.625, 0.525), (5.25, 1.312, 0.375)]
RAIO_ROBO = 0.075
MARGEM = 0.169
PASSO = 0.262
RAIO_VIZINHOS = 0.6
MAX_ITER = 4000
VIES = 0.15
SEED = 3
TOLERANCIA = 0.169

VMAX = 1.2
KP_DIST = 1.5
KP_ANG = 4.0


def distancia_segmento(p, q, c):
    v = q - p
    w = c - p
    denom = float(np.dot(v, v))
    if denom < 1e-12:
        return float(np.linalg.norm(w))
    t = max(0.0, min(1.0, float(np.dot(w, v)) / denom))
    return float(np.linalg.norm(w - t * v))


def sem_colisao(p, q):
    for ox, oy, raio in OBSTACULOS:
        if distancia_segmento(p, q, np.array([ox, oy])) <= raio + RAIO_ROBO + MARGEM:
            return False
    return True


def amostrar(rng):
    if rng.random() < VIES:
        return ALVO.copy()
    return np.array([rng.uniform(LIMITES[0], LIMITES[1]), rng.uniform(LIMITES[2], LIMITES[3])])


def mais_proximo(arvore, ponto):
    distancias = [np.linalg.norm(ponto - p) for p, _pai in arvore]
    return int(np.argmin(distancias))


def steer(origem, destino):
    delta = destino - origem
    norma = float(np.linalg.norm(delta))
    if norma < 1e-9:
        return origem.copy()
    return origem + delta / norma * min(PASSO, norma)


def custo_ate(arvore, indice):
    custo = 0.0
    while arvore[indice][1] is not None:
        pai = arvore[indice][1]
        custo += float(np.linalg.norm(arvore[indice][0] - arvore[pai][0]))
        indice = pai
    return custo


def vizinhos_proximos(arvore, ponto, raio=RAIO_VIZINHOS):
    return [i for i, (p, _pai) in enumerate(arvore) if np.linalg.norm(ponto - p) <= raio]


def choose_parent(arvore, ponto, vizinhos):
    """Return the index of the lowest-cost parent, or None."""
    # TODO: for each neighbour, compute custo_ate(neighbour) + distance to ponto.
    return None


def rewire(arvore, indice_novo, vizinhos):
    """Rewire neighbours that become shorter through the new node."""
    # TODO: update the parent of neighbours when the new path is shorter.
    pass


def caminho_ate(arvore, indice):
    caminho = []
    while indice is not None:
        caminho.append(arvore[indice][0])
        indice = arvore[indice][1]
    return caminho[::-1]


def planejar_rrt_star():
    """Return (path, tree) or (None, [])."""
    # TODO: like RRT, but use choose_parent and rewire when inserting each node.
    return None, []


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
    caminho, arvore = planejar_rrt_star()
    if caminho is None:
        print("RRT* not implemented yet.")
        caminho = [INICIO]
    else:
        print(f"caminho={len(caminho)}")
        print("otimizado=True")

    waypoints = [(float(p[0]), float(p[1]), math.nan) for p in caminho]

    config = load_config("config/default.yaml")
    config["robot"]["initial_pose"] = [INICIO[0], INICIO[1], 0.0]
    config["obstacles"] = [{"x": x, "y": y, "radius": r} for x, y, r in OBSTACULOS]
    config["waypoints"]["goal_tolerance"] = 0.075

    sim = Simulator(config=config, controller=controlador)
    sim.set_robot_waypoints(0, waypoints)

    if arvore:
        fig, ax = plt.subplots(figsize=(7, 5))
        for ponto, pai in arvore:
            if pai is not None:
                origem = arvore[pai][0]
                ax.plot([origem[0], ponto[0]], [origem[1], ponto[1]], color="tab:blue", linewidth=0.5)
        ax.plot([p[0] for p in caminho], [p[1] for p in caminho], color="tab:red", linewidth=2)
        for ox, oy, raio in OBSTACULOS:
            ax.add_patch(Circle((ox, oy), raio, color="gray", alpha=0.5))
        ax.set_xlim(0, 7.5)
        ax.set_ylim(0, 5)
        ax.set_aspect("equal")
        ax.set_title("RRT*")
        plt.show()

    rodar(sim)
    print(f"Final position: ({sim.robot.x:.2f}, {sim.robot.y:.2f})")
    print("Simulation finished.")
