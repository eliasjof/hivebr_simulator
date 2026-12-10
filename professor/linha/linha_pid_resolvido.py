"""Solução do professor: seguidor de linha com uma classe PID.

Esta é a versão resolvida da atividade ``linha-pid``. O arquivo fica em
``professor/linha`` e não entra no build do HiveBr Web.

O PID soma três ações: proporcional (erro atual), integral (erro acumulado) e
derivativa (variação do erro). O erro normalizado vale -1 (linha à direita) a
+1 (linha à esquerda).
"""

from pathlib import Path
import numpy as np

from hivebr.engine import Simulator, load_config
from hivebr.engine.robots import LineFollowerRobot

TRACK_PATH = Path("config") / "line_track.png"
KP = 8.0
KI = 0.1
KD = 0.3
LIMITE_INTEGRAL = 8.0
BASE = 0.3


class ControladorPID:
    """PID discreto com limite no termo integral."""

    def __init__(self, kp, ki, kd, limite_integral):
        self.kp = float(kp)
        self.ki = float(ki)
        self.kd = float(kd)
        self.limite_integral = float(limite_integral)
        self.integral = 0.0
        self.anterior = 0.0

    def update(self, erro, dt):
        """Devolve omega para o erro atual."""
        # Integra o erro e satura o acumulador para evitar windup.
        self.integral += erro * dt
        self.integral = max(-self.limite_integral, min(self.limite_integral, self.integral))

        derivada = (erro - self.anterior) / dt if dt > 0.0 else 0.0
        self.anterior = erro

        return self.kp * erro + self.ki * self.integral + self.kd * derivada


PID = ControladorPID(KP, KI, KD, LIMITE_INTEGRAL)


def controlador_pid(robot, world, goal, cfg, dt, lidar_readings=None):
    line_map = getattr(world, "line_map", None)
    if line_map is None or not hasattr(robot, "read_line_sensors"):
        return {"v": 0.0, "omega": 0.0}

    robot.read_line_sensors(line_map)
    erro = robot.line_error
    omega = PID.update(erro, dt)
    omega = max(-robot.max_omega, min(robot.max_omega, omega))
    v = BASE*(1 - 1*np.abs(erro))
    return {"v": v, "omega": omega}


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

    print(f"Pista: {len(pontos)} pontos")
    rodar(sim)

    print(f"Voltas: {len(sim.robot.lap_times)}")
    if sim.robot.lap_times:
        print(f"Melhor volta: {min(sim.robot.lap_times):.2f} s")
    print("Simulacao encerrada.")
