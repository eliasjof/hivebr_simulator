"""Activity: line follower with wheel speeds.

The robot reads the line with TCRT5000 sensors. The normalized error is -1 when
the line is to the right, +1 when it is to the left and 0 when it is centered.

Instead of returning (v, omega) directly, this activity computes the speed of
each wheel, like Arduino code:

    motor_left.setSpeed(left_speed)
    motor_right.setSpeed(right_speed)

The acionar_rodas() function converts the two wheel speeds into the (v, omega)
command understood by the simulator.
"""

from pathlib import Path

from hivebr.engine import Simulator, load_config
from hivebr.engine.robots import LineFollowerRobot

TRACK_PATH = Path("config") / "line_track.png"
VELOCIDADE = 0.28              # base speed of each wheel (m/s)
GANHO_RODA = 0.20              # proportional correction applied to the wheels
DISTANCIA_ENTRE_RODAS = 0.10   # robot wheelbase (m)


def acionar_rodas(robot, velocidade_esquerda, velocidade_direita):
    """Convert the wheel speeds into (v, omega), like Arduino code.

    Arduino drives each motor separately; the simulator summarizes the pair as
    linear and angular speed through the differential-drive kinematics:

        v = (v_left + v_right) / 2
        omega = (v_right - v_left) / wheelbase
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

    # TODO: compute the correction from `erro` and apply it to both wheels.
    # Line to the left (erro > 0): the left wheel slows down and the right one
    # speeds up. Line to the right (erro < 0): the opposite.
    # Hint: use GANHO_RODA * erro. When the line is lost, the error keeps the
    # last sign, so the same formula helps to find the track again.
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
    pontos = LineFollowerRobot.generate_track(TRACK_PATH)
    config["world"]["line_map_image"] = str(TRACK_PATH)

    sim = Simulator(config=config, controller=controlador_rodas)
    x0, y0, theta0 = sim.robot.set_pose_on_track(pontos)

    print(f"Track: {len(pontos)} points")
    print(f"Base speed: {VELOCIDADE:.2f} m/s | wheelbase: {DISTANCIA_ENTRE_RODAS:.2f} m")
    rodar(sim)

    print(f"Laps: {len(sim.robot.lap_times)}")
    print(f"Total time: {sim.robot.time:.2f} s")
    print("Simulation finished.")
