"""Atividade: campo potencial artificial com LiDAR.

O robo deve atravessar o corredor de (0.75, 2.25) ate (6.375, 2.25). Cada raio do LiDAR
perto de um obstaculo empurra o robo para longe (repulsao); o alvo o puxa para
frente (atracao).

A atracao ja esta pronta. Complete o somatorio da repulsao em forca_repulsiva.
Sem ela, o robo anda em linha reta e colide.
"""

import math

import numpy as np

from hivebr.engine import Simulator, load_config

OBSTACULOS = [
    (2.625, 2.025, 0.3),
    (4.5, 2.55, 0.375),
    (5.625, 1.575, 0.225),
    (3.562, 1.237, 0.262),
]
ROTA = [(6.375, 2.25)]
ALCANCE_INFLUENCIA = 0.675   # m
GANHO_REPULSAO = 1.6
VELOCIDADE_MAXIMA = 0.8    # m/s
TOLERANCIA = 0.038          # m


def normaliza(angulo):
    return float(np.arctan2(np.sin(angulo), np.cos(angulo)))


def forca_atrativa(robot, goal):
    """Vetor unitario apontando para o alvo."""
    dx, dy = goal[0] - robot.x, goal[1] - robot.y
    dist = math.hypot(dx, dy)
    if dist < 1e-6:
        return 0.0, 0.0
    return dx / dist, dy / dist


def forca_repulsiva(robot, lidar_readings):
    """Soma a repulsao de todos os raios dentro de ALCANCE_INFLUENCIA."""
    fx, fy = 0.0, 0.0
    for angulo, dist, _impacto in lidar_readings or []:
        if dist < ALCANCE_INFLUENCIA:
            forca = GANHO_REPULSAO * (ALCANCE_INFLUENCIA - dist) / ALCANCE_INFLUENCIA
            # TODO: acumule a repulsao no sentido oposto ao raio.
            pass
    return fx, fy


def controlador_apf(robot, world, goal, cfg, dt, lidar_readings=None):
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
    omega = max(-robot.max_omega, min(robot.max_omega, 3.0 * erro))
    mais_perto = min([d for _, d, _ in lidar_readings or []] or [ALCANCE_INFLUENCIA])
    v = VELOCIDADE_MAXIMA * max(0.0, math.cos(erro)) * min(1.0, mais_perto / 0.8)
    return {"v": v, "omega": omega}


def rodar(sim, limite=60.0):
    while sim.running:
        sim.step()
        if not sim.waypoints.has_waypoint() or sim.sim_time > limite:
            sim.running = False


if __name__ == "__main__":
    config = load_config("config/default.yaml")
    config["lidar"] = {"enabled": True, "num_rays": 61, "range": 3.0, "fov_deg": 360}
    config["obstacles"] = [{"x": x, "y": y, "radius": r} for x, y, r in OBSTACULOS]
    config["robot"]["initial_pose"] = [0.75, 2.25, 0.0]
    config["robot"]["radius"] = 0.075
    config["waypoints"]["goal_tolerance"] = 0.094

    sim = Simulator(config=config, controller=controlador_apf)
    sim.set_robot_waypoints(0, [(x, y, math.nan) for x, y in ROTA])

    print(f"Obstaculos: {len(OBSTACULOS)}")
    rodar(sim)
    print(f"Posicao final: ({sim.robot.x:.2f}, {sim.robot.y:.2f})")
    print(f"Colisoes: {len(sim.collision_events)}")
    print("Simulacao encerrada.")
