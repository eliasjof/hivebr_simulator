"""Activity: final autonomous delivery project.

The delivery robot leaves (0.75, 0.75) and must visit the ENTREGAS stops in order,
avoiding the boxes with LiDAR. Complete forca_repulsiva() and the angular part
of controle_entrega(). When the route ends, the script writes entrega.csv and
entrega.png and prints ENTREGA CONCLUIDA.
"""

import csv
import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from hivebr.engine import Simulator, load_config

ENTREGAS = [(1.875, 3.375), (3.75, 0.75), (5.625, 3.375), (6.75, 1.5)]
CAIXAS = [
    (2.812, 2.25, 0.3),
    (4.125, 1.875, 0.338),
    (5.062, 2.25, 0.262),
    (6.0, 0.938, 0.225),
]
ALCANCE_INFLUENCIA = 0.675
GANHO_REPULSAO = 1.7
VELOCIDADE_MAXIMA = 0.8
KP_ANG = 3.0
TOLERANCIA = 0.045


def normaliza(angulo):
    return float(np.arctan2(np.sin(angulo), np.cos(angulo)))


def forca_atrativa(robot, goal):
    dx, dy = goal[0] - robot.x, goal[1] - robot.y
    dist = math.hypot(dx, dy)
    if dist < 1e-6:
        return 0.0, 0.0
    return dx / dist, dy / dist


def forca_repulsiva(robot, lidar_readings):
    fx, fy = 0.0, 0.0
    for angulo, dist, _impacto in lidar_readings or []:
        if dist < ALCANCE_INFLUENCIA:
            forca = GANHO_REPULSAO * (ALCANCE_INFLUENCIA - dist) / ALCANCE_INFLUENCIA
            # TODO: accumulate the repulsion opposite to the ray.
            pass
    return fx, fy


def controle_entrega(robot, world, goal, cfg, dt, lidar_readings=None):
    if goal is None:
        return {"v": 0.0, "omega": 0.0}

    dx, dy = goal[0] - robot.x, goal[1] - robot.y
    if math.hypot(dx, dy) < TOLERANCIA:
        return {"v": 0.0, "omega": 0.0}

    ax, ay = forca_atrativa(robot, goal)
    rx, ry = forca_repulsiva(robot, lidar_readings)
    fx, fy = ax + rx, ay + ry
    if math.hypot(fx, fy) < 1e-6:
        return {"v": 0.0, "omega": 0.0}

    erro = normaliza(math.atan2(fy, fx) - robot.theta)
    omega = max(-robot.max_omega, min(robot.max_omega, KP_ANG * erro))
    mais_perto = min([d for _, d, _ in lidar_readings or []] or [ALCANCE_INFLUENCIA])
    v = VELOCIDADE_MAXIMA * max(0.0, math.cos(erro)) * min(1.0, mais_perto / 0.8)
    return {"v": v, "omega": omega}


def salvar_entrega(trilha, caminho_csv="entrega.csv", caminho_png="entrega.png"):
    with Path(caminho_csv).open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo)
        escritor.writerow(["t", "x", "y"])
        for t, x, y in trilha:
            escritor.writerow([f"{t:.2f}", f"{x:.2f}", f"{y:.2f}"])

    plt.figure(figsize=(8, 5))
    plt.plot([p[1] for p in trilha], [p[2] for p in trilha], label="route")
    plt.scatter([p[0] for p in ENTREGAS], [p[1] for p in ENTREGAS], marker="*", label="stops")
    plt.xlabel("x (m)")
    plt.ylabel("y (m)")
    plt.title("Delivery route")
    plt.axis("equal")
    plt.grid(True)
    plt.legend()
    plt.savefig(caminho_png)
    plt.show()


def rodar(sim, limite=120.0):
    trilha = []
    while sim.running:
        sim.step()
        trilha.append((sim.sim_time, sim.robot.x, sim.robot.y))
        if not sim.waypoints.has_waypoint() or sim.sim_time > limite:
            sim.running = False
    return trilha, not sim.waypoints.has_waypoint()


if __name__ == "__main__":
    config = load_config("config/default.yaml")
    config["world"]["obstacles"] = []
    config["lidar"] = {"enabled": True, "num_rays": 61, "range": 3.0, "fov_deg": 360}
    config["obstacles"] = [{"x": x, "y": y, "radius": r} for x, y, r in CAIXAS]
    config["robot"]["initial_pose"] = [0.75, 0.75, 0.0]
    config["robot"]["radius"] = 0.075
    config["waypoints"]["goal_tolerance"] = 0.075

    sim = Simulator(config=config, controller=controle_entrega)
    sim.set_robot_waypoints(0, [(x, y, math.nan) for x, y in ENTREGAS])

    print(f"Deliveries: {len(ENTREGAS)}")
    trilha, concluido = rodar(sim)
    print(f"Final position: ({sim.robot.x:.2f}, {sim.robot.y:.2f})")
    print(f"Collisions: {len(sim.collision_events)}")
    if concluido:
        salvar_entrega(trilha)
        print("ENTREGA CONCLUIDA")
    print("Simulation finished.")
