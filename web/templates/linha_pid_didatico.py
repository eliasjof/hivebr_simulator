"""Atividade do professor: 6 robôs na mesma pista, cada um com uma configuração
clássica de PID (P, I, D, PI, PD, PID).

Baseado na solução do professor em `professor/linha/linha_pid_resolvido.py`,
usa a classe `ControladorPID` com saturação de integral (anti-windup).

Objetivo didático:
    Visualizar o efeito de cada termo do PID isoladamente e combinado.

Como funciona:
    - 6 robôs LineFollower partem do MESMO ponto na MESMA pista.
    - Colisão robô-robô DESATIVADA (começam sobrepostos).
    - Cada robô tem sua própria instância de `ControladorPID` com ganhos específicos.
    - Velocidade linear: `v = BASE * (1 - |erro|)` (reduz em curvas).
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

import numpy as np

from hivebr.engine import Simulator, load_config
from hivebr.engine.robots import LineFollowerRobot

TRACK_PATH = Path("config") / "line_track.png"
BASE = 0.30
MAX_OMEGA = 8.0  # velocidade angular máxima (rad/s) para todos os robôs

# Opção do professor: gere os gráficos comparativos ao final da execução.
# Mude para False para rodar a demonstração apenas no simulador.
MOSTRAR_GRAFICOS = True

# |erro| abaixo deste valor conta como "na linha" no relatório.
ON_LINE_THRESHOLD = 0.05

# ---------------------------------------------------------------------------
# CLASSE PID DO PROFESSOR (com anti-windup via saturação do integral)
# ---------------------------------------------------------------------------
class ControladorPID:
    """PID discreto com limite no termo integral (anti-windup)."""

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


# ---------------------------------------------------------------------------
# 6 CONJUNTOS DE GANHOS PID - CONFIGURAÇÕES DIDÁTICAS CLÁSSICAS
# Cada dicionário cria uma instância de ControladorPID independente.
# ---------------------------------------------------------------------------
GAIN_SETS = [
    {"label": "P",       "kp": 8.0,  "ki": 0.0,  "kd": 0.0,  "limite_integral": 8.0},
    {"label": "I",       "kp": 0.0,  "ki": 0.1,  "kd": 0.0,  "limite_integral": 8.0},
    {"label": "D",       "kp": 0.0,  "ki": 0.0,  "kd": 0.3,  "limite_integral": 8.0},
    {"label": "PI",      "kp": 8.0,  "ki": 0.1,  "kd": 0.0,  "limite_integral": 8.0},
    {"label": "PD",      "kp": 8.0,  "ki": 0.0,  "kd": 0.3,  "limite_integral": 8.0},
    {"label": "PID",     "kp": 8.0,  "ki": 0.1,  "kd": 0.3,  "limite_integral": 8.0},
]

# Instâncias de PID por robô (chave = id(robot)).
_PID_INSTANCES: dict[int, ControladorPID] = {}

# Amostras de |erro| por robô (chave = id(robot)) para o relatório e gráficos.
_RUN_STATS: dict[int, dict] = {}


def line_pid_controller_teacher(robot, world, goal, cfg, dt, lidar_readings=None):
    """Controlador de linha que usa ControladorPID por robô (robot.pid_params)."""
    line_map = getattr(world, "line_map", None)
    if line_map is None or not hasattr(robot, "read_line_sensors"):
        return {"v": 0.0, "omega": 0.0}

    robot.read_line_sensors(line_map)
    error = robot.line_error

    # Amostra de |erro| para o relatório/gráficos do professor.
    stats = _RUN_STATS.setdefault(id(robot), {"times": [], "errors": []})
    stats["times"].append(float(robot.time))
    stats["errors"].append(abs(float(error)))

    # Recupera ou cria a instância de PID para este robô
    pid = _PID_INSTANCES.get(id(robot))
    if pid is None:
        params = getattr(robot, "pid_params", None)
        if params is None:
            return {"v": 0.0, "omega": 0.0}
        pid = ControladorPID(
            params["kp"], params["ki"], params["kd"], params["limite_integral"]
        )
        _PID_INSTANCES[id(robot)] = pid

    # Calcula omega via PID
    omega = pid.update(error, dt)
    omega = max(-robot.max_omega, min(robot.max_omega, omega))

    # Velocidade linear: reduz proporcional ao erro absoluto
    # Fórmula do professor: v = BASE * (1 - |erro|)
    velocity = BASE * (1.0 - abs(error))
    velocity = max(0.10, min(velocity, robot.max_speed))

    return {"v": velocity, "omega": omega}


def _pid_summary(sim):
    """Resume as amostras coletadas: erro médio, máximo e % na linha."""
    rows = []
    for i, robot in enumerate(sim.robots):
        stats = _RUN_STATS.get(id(robot)) or {}
        errors = stats.get("errors") or []
        if not errors:
            continue
        rows.append(
            {
                "index": i,
                "label": GAIN_SETS[i]["label"],
                "times": stats["times"],
                "errors": errors,
                "mean": sum(errors) / len(errors),
                "max": max(errors),
                "on_line": 100.0
                * sum(1 for e in errors if e <= ON_LINE_THRESHOLD)
                / len(errors),
            }
        )
    return rows


def print_pid_metrics(sim):
    """Imprime a tabela de erro médio/máximo por configuração."""
    rows = _pid_summary(sim)
    if not rows:
        return
    print("\n===== Métricas de seguimento (|erro| normalizado) =====")
    for row in rows:
        print(
            f"  B-Bot{row['index']} [{row['label']:3s}]: "
            f"médio={row['mean']:.3f} | máximo={row['max']:.3f} | "
            f"na linha={row['on_line']:.0f}%"
        )


def plot_pid_stats(sim):
    """Gera os gráficos comparativos dos 6 controladores (opção do professor)."""
    rows = _pid_summary(sim)
    if not rows:
        return

    import matplotlib.pyplot as plt

    labels = [row["label"] for row in rows]
    positions = list(range(len(rows)))
    width = 0.38

    # Figura 1: erro médio e erro máximo por configuração.
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(
        [p - width / 2 for p in positions],
        [row["mean"] for row in rows],
        width,
        label="Erro médio |e|",
    )
    ax.bar(
        [p + width / 2 for p in positions],
        [row["max"] for row in rows],
        width,
        label="Erro máximo |e|",
    )
    ax.set_xticks(positions)
    ax.set_xticklabels(labels)
    ax.set_xlabel("Configuração")
    ax.set_ylabel("Erro normalizado (0 = centro da linha)")
    ax.set_title("Erro de seguimento por configuração PID")
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend()
    plt.show()

    # Figura 2: erro absoluto ao longo do tempo.
    fig, ax = plt.subplots(figsize=(7, 4))
    for row in rows:
        # Limita a ~1500 pontos por robô para a figura ficar leve no navegador.
        stride = max(1, len(row["times"]) // 1500)
        ax.plot(
            row["times"][::stride],
            row["errors"][::stride],
            label=f"{row['label']} ({row['on_line']:.0f}% na linha)",
        )
    ax.set_xlabel("Tempo (s)")
    ax.set_ylabel("|Erro| normalizado")
    ax.set_title("Erro absoluto ao longo do tempo")
    ax.grid(True, alpha=0.3)
    ax.legend(ncol=2, fontsize=8)
    plt.show()


def main():
    # Zera as amostras da execução anterior (reabrir/repetir não acumula).
    _RUN_STATS.clear()

    # Carrega configuração base do seguidor de linha
    config = load_config("config/line_follower.yaml")

    # Gera pista aleatória (semente fixa para reprodutibilidade)
    pontos = LineFollowerRobot.generate_track(TRACK_PATH)
    config["world"]["line_map_image"] = str(TRACK_PATH)

    # Mesmo limite de giro para todos os robôs (rad/s)
    config["robot"]["max_omega"] = MAX_OMEGA

    num_robots = len(GAIN_SETS)

    # Cria frota de 6 robôs line_follower. A pose inicial definitiva é aplicada
    # logo abaixo, com `robot.set_pose_on_track`, como nas demais atividades.
    start_pose = list(config["robot"].get("initial_pose", [0.0, 0.0, 0.0]))
    config["robots"] = [
        {
            "id": i,
            "type": "line_follower",
            "initial_pose": start_pose,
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

    # Coloca todos os robôs no MESMO ponto/tangente da pista e associa os PID
    x0, y0, theta0 = 0.0, 0.0, 0.0
    for i, robot in enumerate(sim.robots):
        x0, y0, theta0 = robot.set_pose_on_track(pontos)
        robot.pid_params = dict(GAIN_SETS[i])

    # Exibe configuração no console
    print(f"=== PID Didático: {num_robots} robôs na mesma pista ===")
    print(f"Ponto inicial: ({x0:.2f}, {y0:.2f}, {math.degrees(theta0):.1f}°)")
    print("Colisão robô-robô: DESATIVADA")
    print(f"Velocidade angular máxima: {MAX_OMEGA:.1f} rad/s")
    print("Velocidade: v = BASE * (1 - |erro|)")
    print()
    for i, g in enumerate(GAIN_SETS):
        print(f"  B-Bot{i} [{g['label']:3s}]: kp={g['kp']:.2f}, ki={g['ki']:.2f}, kd={g['kd']:.2f}, lim_int={g['limite_integral']:.1f}")
    print()
    print("Pressione Espaço ou clique em Start para iniciar.")
    print("Botão 'Toggle Times' mostra/oculta tempos de volta por robô.")
    print(f"Gráficos ao final: {'ATIVADOS' if MOSTRAR_GRAFICOS else 'desativados'}")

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

    # Métricas de seguimento (sempre no console) e gráficos (opção do professor)
    print_pid_metrics(sim)
    if MOSTRAR_GRAFICOS:
        plot_pid_stats(sim)
        print("Gráficos gerados na aba Figuras.")


if __name__ == "__main__":
    main()