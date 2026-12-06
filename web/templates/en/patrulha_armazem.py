"""Activity: warehouse patrol with one B-bot.

The robot must visit the stations in ROTA in the given order. Complete the
loop() method of the Patrulha agent: compute the distance and angle to
state.goal, set v proportional to the distance and omega proportional to the
angular error.

The console shows the number of stations; the simulation ends when you stop it.
"""

import math

import numpy as np

from hivebr import HiveBrAgent, SwarmExperiment
from hivebr.engine import load_config

ROTA = [(1.875, 3.375), (4.125, 3.375), (6.0, 1.875), (3.75, 0.75), (0.75, 0.75)]
PRATELEIRAS = [(3.0, 2.25, 0.225), (5.25, 3.375, 0.188), (4.875, 0.562, 0.188)]
VMAX = 0.7
KP_DIST = 1.2
KP_ANG = 2.5
TOLERANCIA = 0.056


def normaliza(angulo):
    return float(np.arctan2(np.sin(angulo), np.cos(angulo)))


class Patrulha(HiveBrAgent):
    """Agent that goes from station to station."""

    def setup(self):
        self.vmax = VMAX
        self.tolerancia = TOLERANCIA

    def loop(self, state, neighbors):
        alvo = state.goal
        if alvo is None:
            return (0.0, 0.0)

        dx = alvo[0] - state.x
        dy = alvo[1] - state.y
        distancia = float(np.hypot(dx, dy))
        if distancia < self.tolerancia:
            return (0.0, 0.0)

        # TODO: erro = normaliza(atan2(dy, dx) - state.theta)
        # v = min(vmax, KP_DIST * distancia) * max(0.0, cos(erro))
        # omega = KP_ANG * erro
        return (0.0, 0.0)


if __name__ == "__main__":
    config = load_config("config/default.yaml")
    config["world"]["obstacles"] = []
    config["obstacles"] = [{"x": x, "y": y, "radius": r} for x, y, r in PRATELEIRAS]
    config.setdefault("interaction", {})["collision_policy"] = "resolve"

    frota = [{"id": 0, "type": "differential", "initial_pose": [0.75, 0.75, 0.0], "radius": 0.075}]
    exp = SwarmExperiment(robots=frota, backend="navsim2d", config=config,
                          orientation=False, goal_tolerance=TOLERANCIA)
    exp.assign_agent(robot_id=0, agent_class=Patrulha)
    exp.assign_route(0, ROTA)

    print(f"Stations: {len(ROTA)}")
    exp.run()
    print("Patrol finished.")
