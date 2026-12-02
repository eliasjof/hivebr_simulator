"""Solução do professor: seguidor de linha com velocidades das rodas.

Esta é a versão resolvida da atividade ``linha-rodas``. O arquivo fica em
``professor/linha`` e não entra no build do HiveBr Web.

O controlador calcula a velocidade de cada roda, como no código de um Arduino
(``motor_esquerda.setSpeed`` e ``motor_direita.setSpeed``), e a função
``acionar_rodas`` converte o par para ``(v, omega)`` pela cinemática do robô
diferencial. O erro normalizado vale -1 (linha à direita) a +1 (linha à
esquerda).
"""

from pathlib import Path

from hivebr.engine import Simulator, load_config
from hivebr.engine.robots import LineFollowerRobot

TRACK_PATH = Path("config") / "line_track.png"
VELOCIDADE = 0.28              # velocidade base de cada roda (m/s)
GANHO_RODA = 0.20              # correção proporcional aplicada às rodas
DISTANCIA_ENTRE_RODAS = 0.10   # bitola do robô (m)


def acionar_rodas(robot, velocidade_esquerda, velocidade_direita):
    """Converte as velocidades das rodas para (v, omega), como no Arduino.

    O Arduino aciona cada motor separadamente; o simulador resume o par em
    velocidade linear e angular pela cinemática do robô diferencial:

        v = (v_esq + v_dir) / 2
        omega = (v_dir - v_esq) / bitola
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

    # Correção proporcional nas rodas: a roda do lado da linha desacelera e a
    # roda oposta acelera. Quando a linha se perde, line_error mantém o último
    # sinal, então a mesma fórmula gira o robô para reencontrar a pista.
    correcao = GANHO_RODA * erro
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

    print(f"Pista: {len(pontos)} pontos")
    print(f"Velocidade base: {VELOCIDADE:.2f} m/s | bitola: {DISTANCIA_ENTRE_RODAS:.2f} m")
    rodar(sim)

    print(f"Voltas: {len(sim.robot.lap_times)}")
    if sim.robot.lap_times:
        print(f"Melhor volta: {min(sim.robot.lap_times):.2f} s")
    print("Simulacao encerrada.")
