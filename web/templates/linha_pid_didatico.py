"""Atividade do professor: 6 robôs na mesma pista, cada um com uma configuração
clássica de PID (P, I, D, PI, PD, PID).

Objetivo didático:
    Visualizar o efeito de cada termo do PID isoladamente e combinado.

Como funciona:
    - 6 robôs LineFollower partem do MESMO ponto na MESMA pista.
    - Colisão robô-robô DESATIVADA (começam sobrepostos).
    - Cada robô tem seus próprios ganhos PID (atributo robot.pid_params).
    - O controlador line_pid_controller_teacher lê robot.pid_params.
    - Tempos de volta por robô aparecem no painel ("Toggle Times").

Configurações:
    B-Bot0: P  apenas  (kp=3.0,  ki=0.0,  kd=0.0)
    B-Bot1: I  apenas  (kp=0.0,  ki=0.05, kd=0.0)
    B-Bot2: D  apenas  (kp=0.0,  ki=0.0,  kd=0.6)
    B-Bot3: PI       (kp=3.0,  ki=0.05, kd=0.0)
    B-Bot4: PD       (kp=3.0,  ki=0.0,  kd=0.6)
    B-Bot5: PID      (kp=3.0,  ki=0.05, kd=0.6)

Controles padrão:
    Espaço / Botão Start  -> inicia/pausa
    Botão do meio         -> pan | roda -> zoom
    Toggle Times          -> mostra/esconde tempos por robô

Este template é carregado automaticamente ao abrir o modal "Aprender"
em modo professor (Turma contém "professor IFMG" + palavra-chave).
"""

from pathlib import Path
import math
import sys

import numpy as np

from hivebr.engine import Simulator, load_config
from hivebr.engine.geometry import clamp

# Caminho da pista (gera automaticamente se não existir)
TRACK_PATH = Path("config") / "line_track.png"

# ---------------------------------------------------------------------------
# 6 CONJUNTOS DE GANHOS PID - CONFIGURAÇÕES DIDÁTICAS CLÁSSICAS
# ---------------------------------------------------------------------------
GAIN_SETS = [
    {"label": "P",       "kp": 3.0,  "ki": 0.0,  "kd": 0.0,  "base_speed": 0.30, "integral_limit": 1.0},
    {"label": "I",       "kp": 0.0,  "ki": 0.05, "kd": 0.0,  "base_speed": 0.25, "integral_limit": 1.0},
    {"label": "D",       "kp": 0.0,  "ki": 0.0,  "kd": 0.6,  "base_speed": 0.30, "integral_limit": 1.0},
    {"label": "PI",      "kp": 3.0,  "ki": 0.05, "kd": 0.0,  "base_speed": 0.30, "integral_limit": 1.0},
    {"label": "PD",      "kp": 3.0,  "ki": 0.0,  "kd": 0.6,  "base_speed": 0.30, "integral_limit": 1.0},
    {"label": "PID",     "kp": 3.0,  "ki": 0.05, "kd": 0.6,  "base_speed": 0.30, "integral_limit": 1.0},
]

# Estado do termo integral por robô (chave = id(robot)).
_CTRL_STATE: dict[int, dict] = {}


def line_pid_controller_teacher(robot, world, goal, cfg, dt, lidar_readings=None):
    """PID de seguimento de linha com ganhos POR ROBÔ (lidos de robot.pid_params)."""
    line_map = getattr(world, "line_map", None)
    if line_map is None or not hasattr(robot, "read_line_sensors"):
        return {"v": 0.0, "omega": 0.0}

    robot.read_line_sensors(line_map)
    error = robot.line_error

    # Ganhos vêm do atributo robot.pid_params (definido no main).
    pid = getattr(robot, "pid_params", None) or cfg.get("line_pid", {})
    base_speed = float(pid.get("base_speed", 0.35))
    kp = float(pid.get("kp", 3.0))
    ki = float(pid.get("ki", 0.0))
    kd = float(pid.get("kd", 0.8))
    integral_limit = float(pid.get("integral_limit", 1.0))

    state = _CTRL_STATE.setdefault(id(robot), {"integral": 0.0, "prev": 0.0})

    if robot.line_lost:
        # Recuperação: gira no sentido do último erro conhecido
        state["integral"] = 0.0
        omega = 1.5 * (1.0 if error >= 0.0 else -1.0)
        velocity = base_speed * 0.4
    else:
        # PID padrão
        state["integral"] = clamp(
            state["integral"] + error * dt, -integral_limit, integral_limit
        )
        derivative = (error - state["prev"]) / dt if dt > 0.0 else 0.0
        omega = kp * error + ki * state["integral"] + kd * derivative
        # Reduz velocidade proporcional ao erro
        velocity = base_speed * max(0.15, 1.0 - 0.6 * abs(error))

    state["prev"] = error

    velocity = clamp(velocity, 0.0, robot.max_speed)
    omega = clamp(omega, -robot.max_omega, robot.max_omega)
    return {"v": velocity, "omega": omega}


def main():
    # Carrega configuração base do seguidor de linha
    config = load_config("config/line_follower.yaml")

    # Gera pista aleatória (semente fixa para reprodutibilidade)
    # O LineFollowerRobot gera a pista estaticamente
    from hivebr.engine.robots import LineFollowerRobot
    pontos = LineFollowerRobot.generate_track(TRACK_PATH)
    config["world"]["line_map_image"] = str(TRACK_PATH)

    num_robots = len(GAIN_SETS)

    # Ponto inicial comum (mesmo ponto, mesma tangente)
    x0, y0, theta0 = LineFollowerRobot.pose_on_track(pontos)

    # Cria frota de 6 robôs line_follower no mesmo ponto
    config["robots"] = [
        {
            "id": i,
            "type": "line_follower",
            "initial_pose": [x0, y0, theta0],
            "radius": float(config["robot"].get("radius", 0.05)),
        }
        for i in range(num_robots)
    ]

    # Desabilita colisão robô-robô (começam sobrepostos)
    config["interaction"] = {
        "collision_policy": "none",
        "robot_collision": False,
        "robot_safety_margin": 0.0,
        "resolve_push": 0.0,
        "comm_radius": None,
        "show_robot_links": False,
    }

    # Mostra tempos por robô no painel
    config["show_times"] = True

    # Cria simulador com controlador do professor
    sim = Simulator(config=config, controller=line_pid_controller_teacher)

    # Associa ganhos a cada robô
    for i, robot in enumerate(sim.robots):
        robot.pid_params = dict(GAIN_SETS[i])

    # Exibe configuração no console
    print(f"=== PID Didático: {num_robots} robôs na mesma pista ===")
    print(f"Ponto inicial: ({x0:.2f}, {y0:.2f}, {math.degrees(theta0):.1f}°)")
    print("Colisão robô-robô: DESATIVADA")
    print()
    for i, g in enumerate(GAIN_SETS):
        print(f"  B-Bot{i} [{g['label']:3s}]: kp={g['kp']:.2f}, ki={g['ki']:.2f}, kd={g['kd']:.2f}, v0={g['base_speed']:.2f}")
    print()
    print("Pressione Espaço ou clique em Start para iniciar.")
    print("Botão 'Toggle Times' mostra/oculta tempos de volta por robô.")

    sim.run()

    # Relatório final por robô
    print("\n===== Resultado por configuração PID =====")
    for i, robot in enumerate(sim.robots):
        g = GAIN_SETS[i]
        stats = robot.lap_statistics()
        tag = f"B-Bot{i} [{g['label']:3s}] (kp={g['kp']:.2f}, ki={g['ki']:.2f}, kd={g['kd']:.2f})"
        if stats["count"]:
            print(
                f"{tag}: {stats['count']} volta(s) | "
                f"média={stats['mean']:.2f}s | melhor={stats['best']:.2f}s | pior={stats['worst']:.2f}s"
            )
        elif getattr(robot, "finished", False):
            print(f"{tag}: percurso concluído em {robot.finish_time:.2f}s.")
        else:
            print(f"{tag}: encerrado em {robot.time:.2f}s sem voltas completas.")


if __name__ == "__main__":
    main()