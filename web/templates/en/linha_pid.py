"""Activity: line follower with a PID class.

The PID adds three actions: proportional (current error), integral (accumulated
error) and derivative (error variation). Complete the update() method of the
class and use the controller to complete one lap.

The normalized error ranges from -1 (line to the right) to +1 (line to the left).
"""

from pathlib import Path

from hivebr.engine import Simulator, load_config
from hivebr.engine.robots import LineFollowerRobot

TRACK_PATH = Path("config") / "line_track.png"
KP = 4.0
KI = 0.05
KD = 0.9
LIMITE_INTEGRAL = 1.0
BASE = 0.30


class ControladorPID:
    """Discrete PID with integral clamping."""

    def __init__(self, kp, ki, kd, limite_integral):
        self.kp = float(kp)
        self.ki = float(ki)
        self.kd = float(kd)
        self.limite_integral = float(limite_integral)
        self.integral = 0.0
        self.anterior = 0.0

    def update(self, erro, dt):
        """Return omega for the current error."""
        # TODO: accumulate integral, compute the derivative, apply the gains and
        # clamp the integral to [-limite_integral, +limite_integral].
        raise NotImplementedError


PID = ControladorPID(KP, KI, KD, LIMITE_INTEGRAL)


def controlador_pid(robot, world, goal, cfg, dt, lidar_readings=None):
    line_map = getattr(world, "line_map", None)
    if line_map is None or not hasattr(robot, "read_line_sensors"):
        return {"v": 0.0, "omega": 0.0}

    robot.read_line_sensors(line_map)
    erro = robot.line_error
    omega = PID.update(erro, dt)
    omega = max(-robot.max_omega, min(robot.max_omega, omega))
    return {"v": BASE, "omega": omega}


def rodar(sim, voltas=1, limite=90.0):
    while sim.running:
        sim.step()
        if len(sim.robot.lap_times) >= voltas or sim.sim_time > limite:
            sim.running = False


if __name__ == "__main__":
    config = load_config("config/line_follower.yaml")
    pontos = LineFollowerRobot.generate_track(TRACK_PATH)
    config["world"]["line_map_image"] = str(TRACK_PATH)

    sim = Simulator(config=config, controller=controlador_pid)
    x0, y0, theta0 = sim.robot.set_pose_on_track(pontos)

    print(f"Track: {len(pontos)} points")
    rodar(sim)

    print(f"Laps: {len(sim.robot.lap_times)}")
    if sim.robot.lap_times:
        print(f"Best lap: {min(sim.robot.lap_times):.2f} s")
    print("Simulation finished.")
