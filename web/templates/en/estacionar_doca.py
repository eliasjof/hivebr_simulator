"""Activity: park the robot at the loading dock.

The robot leaves (0.75, 2.25), drives to the dock at (6.0, 2.25) and ends facing the wall
(theta = pi). Complete the two stages of the controller: approach and rotate in
place. The console shows the final pose.
"""

import math

from hivebr.engine import Simulator, load_config

DOCA = (6.0, 2.25)
THETA_DOCA = math.pi
VMAX = 0.9
KP_DIST = 1.2
KP_ANG = 3.0
KP_THETA = 2.5
TOL_POS = 0.045
TOL_ANG = 0.05


def normaliza(angulo):
    return math.atan2(math.sin(angulo), math.cos(angulo))


def controle_estacionamento(robot, world, goal, cfg, dt, lidar_readings=None):
    if goal is None:
        alvo_x, alvo_y = DOCA
    else:
        alvo_x, alvo_y = float(goal[0]), float(goal[1])

    dx = alvo_x - robot.x
    dy = alvo_y - robot.y
    distancia = math.hypot(dx, dy)

    if distancia > TOL_POS:
        # TODO: approach with v proportional and omega = KP_ANG * error.
        v = 0.0
        omega = 0.0
    else:
        # TODO: rotate in place with omega = KP_THETA * (THETA_DOCA - theta).
        v = 0.0
        omega = 0.0

    omega = max(-robot.max_omega, min(robot.max_omega, omega))
    return {"v": max(0.0, min(VMAX, v)), "omega": omega}


def concluiu(sim):
    if sim.waypoints.has_waypoint():
        return False
    return abs(normaliza(THETA_DOCA - sim.robot.theta)) < TOL_ANG


def rodar(sim, limite=60.0):
    while sim.running:
        sim.step()
        if concluiu(sim) or sim.sim_time > limite:
            sim.running = False


if __name__ == "__main__":
    config = load_config("config/default.yaml")
    config["world"]["obstacles"] = []
    config["obstacles"] = [
        {"x": 6.0, "y": 1.8, "radius": 0.131},
        {"x": 6.0, "y": 2.7, "radius": 0.131},
    ]
    config["robot"]["initial_pose"] = [0.75, 2.25, 0.0]
    config["waypoints"]["goal_tolerance"] = 0.075
    config["waypoints"]["define_orientation"] = True

    sim = Simulator(config=config, controller=controle_estacionamento)
    sim.set_robot_waypoints(0, [(DOCA[0], DOCA[1], THETA_DOCA)])

    print(f"Dock: {DOCA}")
    rodar(sim)
    print(f"Final position: ({sim.robot.x:.2f}, {sim.robot.y:.2f})")
    print(f"Final angle: {math.degrees(sim.robot.theta):.1f} degrees")
    print("Simulation finished.")
