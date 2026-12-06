"""Activity: potential field inside an inspection tunnel.

The robot leaves (0.75, 2.25) and must cross the tunnel to (6.75, 2.25). The staggered
obstacles and the central column are circular obstacles. Complete the LiDAR
repulsion and the tangential component that helps escape the column.

Without the repulsion the robot drives straight and collides. The console shows
the number of collisions.
"""

import math

import numpy as np

from hivebr.engine import Simulator, load_config

OBSTACULOS = [
    (2.25, 1.688, 0.262), (3.75, 2.812, 0.262), (5.25, 1.688, 0.262),
    (4.5, 2.25, 0.262),
]
ROTA = [(6.75, 2.25)]
ALCANCE_INFLUENCIA = 0.675
GANHO_REPULSAO = 1.8
GANHO_TANGENCIAL = 0.8
VELOCIDADE_MAXIMA = 0.8
TOLERANCIA = 0.038


def normaliza(angulo):
    return float(np.arctan2(np.sin(angulo), np.cos(angulo)))


def forca_atrativa(robot, goal):
    dx, dy = goal[0] - robot.x, goal[1] - robot.y
    dist = math.hypot(dx, dy)
    if dist < 1e-6:
        return 0.0, 0.0
    return dx / dist, dy / dist


def forca_repulsiva(robot, lidar_readings):
    """Sum the repulsion of the rays inside ALCANCE_INFLUENCIA."""
    fx, fy = 0.0, 0.0
    for angulo, dist, _impacto in lidar_readings or []:
        if dist < ALCANCE_INFLUENCIA:
            forca = GANHO_REPULSAO * (ALCANCE_INFLUENCIA - dist) / ALCANCE_INFLUENCIA
            # TODO: accumulate fx -= forca * cos(angulo) and fy -= forca * sin(angulo).
            pass
    return fx, fy


def componente_tangencial(fx, fy):
    """Rotate the repulsion by 90 degrees so the robot goes around the column."""
    # TODO: return (-fy, fx) when the repulsion is strong; otherwise (0, 0).
    raise NotImplementedError


def controlador_apf(robot, world, goal, cfg, dt, lidar_readings=None):
    if goal is None:
        return {"v": 0.0, "omega": 0.0}

    dx, dy = goal[0] - robot.x, goal[1] - robot.y
    if math.hypot(dx, dy) < TOLERANCIA:
        return {"v": 0.0, "omega": 0.0}

    ax, ay = forca_atrativa(robot, goal)
    rx, ry = forca_repulsiva(robot, lidar_readings)
    tx, ty = componente_tangencial(rx, ry)
    fx, fy = ax + rx + tx, ay + ry + ty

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
    config["world"]["obstacles"] = []
    config["lidar"] = {"enabled": True, "num_rays": 61, "range": 3.0, "fov_deg": 360}
    config["obstacles"] = [{"x": x, "y": y, "radius": r} for x, y, r in OBSTACULOS]
    config["robot"]["initial_pose"] = [0.75, 2.25, 0.0]
    config["robot"]["radius"] = 0.075
    config["waypoints"]["goal_tolerance"] = 0.094

    sim = Simulator(config=config, controller=controlador_apf)
    sim.set_robot_waypoints(0, [(x, y, math.nan) for x, y in ROTA])

    print(f"Obstacles: {len(OBSTACULOS)}")
    rodar(sim)
    print(f"Final position: ({sim.robot.x:.2f}, {sim.robot.y:.2f})")
    print(f"Collisions: {len(sim.collision_events)}")
    print("Simulation finished.")
