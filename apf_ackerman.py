"""
APF (Artificial Potential Field) + FSM de recuperação de colisão.

Núcleo de controle **independente de simulador**: não importa pygame. Toda a
configuração vive na classe `constants` abaixo, mas pode ser sobrescrita pelo
dicionário do hivebr (`config["controller"]`, `config["lidar"]` e
`config["robot"]`) através de `configure()`.

Uso com o hivebr (controlador de baixo nível do `hivebr.engine.Simulator`):

    from hivebr.engine import Simulator, load_config
    from apf_ackerman import apf_controller

    config = load_config("config/default.yaml")
    config["robot"]["type"] = "ackermann"
    config["lidar"]["enabled"] = True
    sim = Simulator(config=config, controller=apf_controller)
    sim.run()

A função `apf_controller` aceita exatamente a assinatura do motor:

    controller(robot, world, goal, config, dt, lidar_readings=None)

e devolve `{"speed": m/s, "steer": rad}` para um B-bot Ackermann. Uma
`ApfState` independente é mantida automaticamente por robô (a frota pode
compartilhar o mesmo controlador).

O APF precisa do LiDAR. A API de alto nível `HiveBrAgent`/`SwarmExperiment`
recebe apenas `RobotState` + vizinhos, e o `RobotState` atual não carrega as
leituras do sensor; por isso a integração aqui é com o controlador de baixo
nível do `Simulator`, que recebe `lidar_readings` a cada passo.

Para chamadas diretas, sem o motor, use `apf_control(robot, goal, dt,
lidar_readings, state)` — a assinatura antiga também continua aceita por
`apf_controller(robot, goal, dt, lidar_readings)`.

Contrato com o robô (objetivo ou simulador):

    position   : array[2]  — (x, y) no referencial do mundo/mapa
    theta      : float     — heading [rad]
    speed      : float     — velocidade medida (para a FSM); opcional
    radius     : float     — raio do robô
    max_speed  : float     — velocidade máxima [m/s]
    max_steer  : float     — esterçamento máximo [rad]
    wheel_base : float     — wheelbase; se ausente, usa constants.wheelbase

Contrato com o lidar: lista de leituras, cada uma

    (angle, distance)  ou  (angle, distance, hit_point)

com `distance` em metros (`inf`/`NaN`/>= constants.lidar_range = sem hit).
O ângulo pode estar no referencial do mundo (simulador hivebr/nav_sim2d, que
emite `theta ± fov/2`) ou no referencial do robô (ROS `LaserScan`, relativo ao
eixo x do sensor). Isso é controlado por
`constants.lidar_angles_are_world_frame`.

Observação importante para o hivebr: o LiDAR do motor devolve
`distance == lidar.range` quando o raio não encontra obstáculo. Por isso
`configure()` copia `config["lidar"]["range"]` para `constants.lidar_range`;
sem isso, um alcance configurado maior que o real transformaria cada raio
livre em um "obstáculo" a `range` metros.
"""
from __future__ import annotations

import logging
import math
import weakref
from collections import deque
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Protocol

import numpy as np

log = logging.getLogger("apf")

# (ângulo relativo ao robô, distância [m], ponto de impacto no mundo)
LidarReading = tuple[float, float, np.ndarray]


# ---------------------------------------------------------------
# Geometria (autocontida — não importar do simulador)
# ---------------------------------------------------------------
def wrap_to_pi(angle: float) -> float:
    return float((angle + np.pi) % (2 * np.pi) - np.pi)


def clamp(value: float, min_value: float, max_value: float) -> float:
    return max(min_value, min(value, max_value))


class RobotLike(Protocol):
    """Documenta os atributos que o APF exige do robô."""

    position: np.ndarray
    theta: float
    radius: float
    max_speed: float
    max_steer: float


class DriveState(Enum):
    NORMAL  = auto()   # navegação APF padrão
    BRAKE   = auto()   # frenagem de emergência
    REVERSE = auto()   # ré controlada para afastamento
    ESCAPE  = auto()   # continua o arco da ré, para frente, com o esterço oposto


class constants():
    # CONTROLLER
    k_att                = 1.0      # attractive_gain
    k_rep                = 1.5      # repulsive_gain
    d_s                  = 5.0      # repulsive_radius
    max_att              = 8.0      # max_attractive_force
    max_rep              = 10.0     # max_repulsive_force
    max_rep_phantom      = 5.0      # limite da repulsão dos obstáculos fantasmas (aplicado DEPOIS de max_rep)
    alpha                = 0.35     # force_filter_alpha
    slowdown_distance    = 4.0      # obstacle_slowdown_distance
    min_factor           = 0.5      # min_obstacle_speed_factor
    min_d                = 0.08     # min_lidar_distance
    k_lin                = 0.6      # linear_gain
    k_tang               = 1.0      # tangential_gain
    stagnation_radius    = 0.15     # stagnation_radius
    angle_threshold_deg  = 90.0     # local_minima_angle_deg
    virtual_offset       = 3.0      # virtual_subgoal_offset
    d_brake              = 0.8      # emergency_brake_distance
    d_safe               = 0.85     # emergency_safe_distance
    d_rear               = 0.5      # emergency_rear_clearance
    rev_speed            = -0.25    # reverse_speed
    rev_time             = 1.2      # reverse_duration_s — duração MÍNIMA da ré
    # [MOD-11] A ré precisa durar até o robô ganhar espaço de manobra. Com 1,2 s
    # a 0,25 m/s o robô recua 0,3 m, mas `d_safe` exige ~0,7 m neste cenário:
    # ele voltava para frente ainda colado no obstáculo e reentrava no laço.
    rev_time_max         = 3.0      # reverse_duration_s — teto antes de desistir
    rev_steer_frac       = 0.8      # fração de max_steer usada na ré (ver colisão_recovery_fsm)
    # [MOD-11] continuação do arco após a ré. Sem ela o robô voltava para
    # frente com o MESMO esterçamento da ré e refazia exatamente o mesmo
    # arco ao contrário, retornando ao ponto de onde partiu (laço fechado).
    escape_speed         = 0.25     # [m/s] velocidade da manobra de escape
    escape_time_frac     = 1.0      # escape dura o mesmo que a ré (arco simétrico)
    escape_abort_margin  = 0.05     # [m] aborta o escape se aproximar mais que isto
                                    # do obstáculo em relação à entrada na manobra
    lateral_gain         = 0.35     # lateral_field_gain

    # direção de referência da força atrativa (linha de visão)
    lookahead_base       = 0.5      # [m]
    lookahead_gain       = 0.3      # [m/m]
    lookahead_min        = 0.6      # [m]
    lookahead_max        = 1.5      # [m]

    # --- antes fixados como números mágicos nas expressões ---
    min_forward_body     = 0.2      # força mínima em x no referencial do corpo
    att_saturation       = 1.5      # [m] saturação linear da força atrativa
    tangential_limit     = 0.5      # fração de max_rep aplicada à F_tang
    capture_heading_gain = 1.5      # ganho do erro de heading na captura
    capture_heading_decay= 2.0      # decaimento da velocidade na captura
    capture_speed_factor = 0.35     # fração de max_speed na captura
    curvature_slowdown   = 0.7      # [MOD-4] lei velocidade-curvatura
    min_creep_speed      = 0.15     # [m/s] piso de velocidade na captura
    min_speed            = 0.0      # [m/s] piso de velocidade (0 = pode parar)
    local_minima_factor  = 0.5      # redução de velocidade em mínimo local

    # LIDAR
    lidar_range          = 12.0     # lidar_range
    # True  -> ângulos chegam no referencial do mundo (simulador nav_sim2d)
    # False -> ângulos chegam relativos ao robô (ROS LaserScan)
    lidar_angles_are_world_frame = True

    # ROBOT (fallback quando o objeto `robot` não expõe o atributo)
    wheelbase            = 0.5      # wheelbase
    robot_radius         = 0.4473   # robot_radius

    # GOAL
    goal_repulsive_decay = 1.5      # goal_repulsive_decay
    goal_capture_radius  = 1.0      # goal_capture_radius
    goal_stop_radius     = 0.4      # goal_stop_radius

    # [MOD-7] contagem de ciclos sem progresso da FSM / obstáculo fantasma
    stuck_cycle_limit       = 10     # nº de ciclos brake/reverse sem progresso até ação corretiva
    cycle_progress_min      = 0.3    # deslocamento mínimo (m) para considerar "progresso"
    rev_time_big            = 4.0    # duração da ré "maior" após atingir o limite de ciclos
    phantom_obstacle_radius = 0.35   # raio de inflagem do ponto fantasma
    phantom_max_points      = 50     # limite de pontos fantasmas guardados
    phantom_ttl_s           = 10.0   # validade do ponto fantasma [s] (0 = sem expiração)
    # [MOD-12] quando o robô fica preso de novo PERTO de um fantasma que já
    # existe, o fantasma existente é INFLADO em vez de se criar outro ponto.
    phantom_merge_radius    = 1.5    # [m] distância abaixo da qual os dois
                                     # pontos são a mesma armadilha
    phantom_inflate_step    = 0.25   # [m] quanto o raio cresce por nova detecção
    phantom_obstacle_max_radius = 2.0  # [m] teto do raio após as inflações
    # [MOD-14] fantasma nasce à frente do robô, não sobre ele: assim a repulsão
    # tem direção definida e empurra para o lado escolhido pelo MOD-9.
    phantom_front_offset    = 1.0    # [m] à frente, no eixo do robô
    phantom_lateral_offset  = 1.0    # [m] lateral, para o lado oposto ao de fuga
    k_rep_phantom           = 4.0    # ganho da repulsão (vence a atração do goal)
    k_tang_phantom          = 1.0    # ganho da tangencial (contorna o fantasma)

    # [MOD-15] BOLHA ANISOTRÓPICA ORIENTADA PELA CINEMÁTICA (formulações 5–7)
    # A bolha deixa de ser um círculo: o semieixo longitudinal depende de R_min
    # e antecipa a curva; o transversal cobre a largura do veículo e a distância
    # percorrida durante a reação. Os limites evitam bloquear corredores viáveis.
    bubble_major_base       = 0.45    # [m] semieixo longitudinal mínimo
    bubble_minor_base       = 0.30    # [m] semieixo transversal mínimo
    bubble_major_rmin_gain  = 0.45    # parcela de R_min adicionada ao eixo maior
    bubble_minor_robot_gain = 1.20    # parcela do raio/pegada no eixo menor
    bubble_reaction_time    = 0.60    # [s] horizonte de reação v*tau
    bubble_major_max        = 2.50    # [m] teto do semieixo longitudinal
    bubble_minor_max        = 1.50    # [m] teto do semieixo transversal
    bubble_major_step       = 0.35    # [m] crescimento longitudinal por nova prisão
    bubble_minor_step       = 0.15    # [m] crescimento transversal por nova prisão

    # [MOD-16] ESCOLHA DO LADO POR ALCANÇABILIDADE ACKERMANN
    # São simuladas primitivas de curvatura constante para esquerda/direita.
    reach_horizon_s         = 2.0     # [s] horizonte curto das primitivas
    reach_dt_s              = 0.10    # [s] discretização da integração cinemática
    reach_speed_floor       = 0.25    # [m/s] velocidade mínima usada na previsão
    reach_clearance_margin  = 0.20    # [m] margem além do raio do robô
    reach_collision_cost    = 1.0e4   # penalidade para primitiva em colisão
    reach_goal_weight       = 1.00    # peso da distância terminal ao objetivo
    reach_clearance_weight  = 1.50    # peso do inverso do menor clearance
    reach_curvature_weight  = 0.10    # peso do esforço de curvatura
    reach_switch_hysteresis = 0.35    # vantagem mínima para trocar o lado atual
    reach_steer_fractions   = (0.55, 0.80, 1.00) # esterçamentos avaliados por lado

    # [MOD-8] checagem de obstáculo na trajetória de curva pretendida
    turn_check_lookahead    = 2.0    # m — distância à frente considerada na checagem de curva
    turn_check_cone_deg     = 25.0   # graus — meia-abertura do cone de verificação
    turn_check_k_rep        = 2.0    # ganho extra para obstáculo detectado na curva

    # [MOD-9] desempate CW/CCW por histerese, com leitura estritamente lateral:
    # 35° evita invadir o cone frontal (±30°) e trocar de lado sem motivo.
    rotation_clearance_cone_deg = 35.0  # meia-abertura do cone lateral (esq./dir.) avaliado
    rotation_tie_margin  = 0.3       # diferença de clearance (m) abaixo disso é considerado empate
    rotation_switch_margin = 2.5     # multiplicador do tie_margin para TROCAR de lado
    rotation_bias_alpha  = 0.2       # taxa de atualização do viés de rotação (histerese)

    # FSM
    speed_stop_threshold  = 0.05     # [m/s] abaixo disso o robô é considerado parado
    reset_memory_on_new_goal = True  # limpa memória de recuperação ao trocar de goal

    # MINIMO LOCAL
    stagnation_window     = 30      # amostras de posição usadas na detecção

    # [MOD-10] detecção de "preso" por REPETIÇÃO no mesmo local
    repeat_radius         = 1.0     # [m] raio que define "o mesmo local"
    repeat_count          = 3       # nº de visitas ao mesmo local => preso
    repeat_window_s       = 40.0    # [s] janela na qual as visitas são contadas
    repeat_exit_radius    = 1.20    # [m] raio p/ considerar que o robô SAÍU do local
    repeat_forget_radius  = 1.50    # [m] local mais distante que ainda entra na memória
    repeat_max_sites      = 24      # máx. de locais monitorados (memória limitada)
    repeat_log_throttle_s = 2.0     # [s] intervalo mínimo entre logs do mesmo local
    # [MOD-10] segunda condição: robô PARADO no mesmo local (oscilação de poucos
    # centímetros), que a contagem de visitas não detecta. Critério temporal em
    # vez de área. `dwell_max_s` deve permitir que um robô a dwell_min_speed
    # saia de repeat_radius; senão trajeto lento seria acusado como preso.
    dwell_max_s           = 6.0     # [s] máximo parado dentro do mesmo local
    dwell_min_speed       = 0.30    # [m/s] velocidade de referência: usada para
                                     # derivar o raio mínimo de saída

    # [MOD-18] PLANEJADOR LOCAL DE HORIZONTE CURTO
    # Em vez de executar o gradiente do APF passo a passo, o controlador
    # avalia trajetórias Ackermann completas por ~2 s e executa apenas o
    # primeiro comando (receding horizon). O custo combina progresso ao
    # objetivo, folga aos obstáculos/bolhas, suavidade do volante, alinhamento
    # final e uma penalidade por voltar a locais recentemente visitados.
    planner_enabled              = True
    planner_horizon_s            = 1.8     # [s] horizonte da previsão
    planner_dt_s                 = 0.15    # [s] passo da integração da previsão
    planner_steer_offsets        = (-0.75, -0.45, -0.20, 0.0, 0.20, 0.45, 0.75)
    planner_speed_fractions      = (0.45, 0.70, 1.00)
    planner_speed_floor          = 0.25    # [m/s] piso usado na amostragem
    planner_goal_weight          = 1.00    # peso da distância terminal ao goal
    planner_clearance_weight     = 1.00    # peso do déficit de folga (hinge)
    planner_clearance_margin     = 0.10    # [m] folga mínima além do raio do robô
    planner_clearance_preferred  = 0.25    # [m] folga desejada: só o déficit pesa
    planner_nominal_safety_margin = 0.02   # [m] folga só para ACEITAR o arco nominal
    planner_collision_cost       = 1.0e4   # penalidade de trajetória em colisão
    planner_curvature_weight     = 0.12    # esforço de curvatura × comprimento
    planner_steer_change_weight  = 0.00    # (o rate limiter já garante suavidade)
    planner_speed_change_weight  = 0.00    # (idem; evita penalizar o alvo)
    planner_heading_weight       = 0.35    # alinhamento terminal com o goal
    planner_visited_weight       = 0.00    # 0 = desligado; a FSM/dwell já cobre o vaivém
    planner_visited_radius       = 0.55    # [m] raio de "local já visitado"
    planner_visited_age_s        = 1.20    # [s] idade mínima do histórico
    planner_nominal_steer_weight = 0.90    # aderência ao volante sugerido pelo APF
    planner_nominal_speed_weight = 0.15    # aderência à velocidade sugerida
    planner_accept_visited_penalty = 0.06  # abaixo disso, o arco nominal é aceito
    planner_switch_hysteresis    = 0.15    # vantagem mínima para trocar de plano
    planner_commit_s             = 0.25    # [s] tempo mínimo antes de trocar o alvo
    planner_history_samples      = 180     # amostras de posição guardadas
    planner_max_steer_rate       = 4.00    # [rad/s] taxa máxima do volante
    planner_max_accel            = 2.00    # [m/s²] aceleração máxima
    planner_local_minima_turn_weight = 0.35  # [MOD-5] prefere curva ampla no mínimo
    planner_escape_speed_fraction = 0.55   # fração de velocidade na manobra de escape

    # [MOD-19] VISUALIZAÇÃO DO CAMPO DE FORÇAS NO SIMULADOR
    # setas desenhadas a partir do robô: atrativa (verde), repulsiva real
    # (azul), repulsiva das bolhas (laranja), tangencial (magenta) e resultante
    # (branco). O comprimento é proporcional à magnitude, com piso/teto.
    draw_forces                  = True
    force_arrow_scale            = 0.22    # [m] comprimento por unidade de força
    force_arrow_min              = 0.12    # [m] seta mínima para força não nula
    force_arrow_max              = 1.60    # [m] teto do comprimento da seta


# ---------------------------------------------------------------
# Integração com o hivebr
# ---------------------------------------------------------------
# O motor do hivebr chama o controlador com o dicionário completo de
# configuração (o mesmo YAML do simulador). Os nomes usados lá seguem a
# convenção do `potential_field.py` do próprio repositório; a tabela abaixo
# traduz cada chave para o atributo correspondente de `constants`.
_CONTROLLER_CONFIG_ALIASES = (
    ("attractive_gain", "k_att"),
    ("repulsive_gain", "k_rep"),
    ("repulsive_radius", "d_s"),
    ("max_attractive_force", "max_att"),
    ("max_repulsive_force", "max_rep"),
    ("max_repulsive_force_phantom", "max_rep_phantom"),
    ("force_filter_alpha", "alpha"),
    ("command_filter_alpha", "alpha"),
    ("obstacle_slowdown_distance", "slowdown_distance"),
    ("min_obstacle_speed_factor", "min_factor"),
    ("min_lidar_distance", "min_d"),
    ("linear_gain", "k_lin"),
    ("tangential_gain", "k_tang"),
    ("stagnation_radius", "stagnation_radius"),
    ("local_minima_angle_deg", "angle_threshold_deg"),
    ("virtual_subgoal_offset", "virtual_offset"),
    ("emergency_brake_distance", "d_brake"),
    ("emergency_safe_distance", "d_safe"),
    ("emergency_rear_clearance", "d_rear"),
    ("reverse_speed", "rev_speed"),
    ("reverse_duration_s", "rev_time"),
    ("reverse_duration_max_s", "rev_time_max"),
    ("reverse_steer_fraction", "rev_steer_frac"),
    ("escape_speed", "escape_speed"),
    ("goal_repulsive_decay", "goal_repulsive_decay"),
    ("goal_capture_radius", "goal_capture_radius"),
    ("goal_stop_radius", "goal_stop_radius"),
    ("lateral_field_gain", "lateral_gain"),
    ("wheelbase", "wheelbase"),
    ("stuck_cycle_limit", "stuck_cycle_limit"),
    ("phantom_ttl_s", "phantom_ttl_s"),
)


def _apply_config_value(name: str, value) -> None:
    """Copia `value` para `constants.name` preservando o tipo do padrão."""
    current = getattr(constants, name)
    if isinstance(current, bool):
        setattr(constants, name, bool(value))
    elif isinstance(current, int):
        setattr(constants, name, int(value))
    elif isinstance(current, float):
        setattr(constants, name, float(value))
    else:
        setattr(constants, name, value)


def configure(config: dict | None) -> None:
    """
    Sobrescreve `constants` com os valores do YAML do hivebr.

    A leitura é tolerante: só as chaves presentes são aplicadas, então
    chamar `configure(None)` ou passar um dicionário parcial não apaga os
    ajustes feitos diretamente em `constants`.

    Chaves lidas:

      - ``config["controller"]``: ganhos, distâncias e parâmetros da FSM
        (os mesmos nomes usados pelo controlador APF de ``examples``);
      - ``config["lidar"]["range"]``: alcance real do sensor;
      - ``config["robot"]["radius"]`` / ``["wheel_base"]``: fallback do robô;
      - ``config["waypoints"]["goal_tolerance"]``: raio de parada, se o
        controlador não definir ``goal_stop_radius``.
    """
    if not isinstance(config, dict):
        return

    controller_cfg = config.get("controller") or {}
    if isinstance(controller_cfg, dict):
        for source, target in _CONTROLLER_CONFIG_ALIASES:
            if source in controller_cfg and controller_cfg[source] is not None:
                _apply_config_value(target, controller_cfg[source])
        # `force_filter_alpha` tem prioridade sobre `command_filter_alpha`
        if controller_cfg.get("force_filter_alpha") is not None:
            _apply_config_value("alpha", controller_cfg["force_filter_alpha"])
        if controller_cfg.get("lidar_angles_are_world_frame") is not None:
            _apply_config_value(
                "lidar_angles_are_world_frame",
                controller_cfg["lidar_angles_are_world_frame"])
        # Qualquer chave `planner_*` do YAML sobrescreve o padrão homônimo.
        for key, value in controller_cfg.items():
            if (key.startswith("planner_") and value is not None
                    and hasattr(constants, key)):
                _apply_config_value(key, value)

    lidar_cfg = config.get("lidar") or {}
    if isinstance(lidar_cfg, dict) and lidar_cfg.get("range") is not None:
        _apply_config_value("lidar_range", lidar_cfg["range"])

    robot_cfg = config.get("robot") or {}
    if isinstance(robot_cfg, dict):
        if robot_cfg.get("radius") is not None:
            _apply_config_value("robot_radius", robot_cfg["radius"])
        if robot_cfg.get("wheel_base") is not None:
            _apply_config_value("wheelbase", robot_cfg["wheel_base"])

    waypoint_cfg = config.get("waypoints") or {}
    if (isinstance(waypoint_cfg, dict)
            and waypoint_cfg.get("goal_tolerance") is not None
            and not (isinstance(controller_cfg, dict)
                     and controller_cfg.get("goal_stop_radius") is not None)):
        _apply_config_value("goal_stop_radius", waypoint_cfg["goal_tolerance"])


# ---------------------------------------------------------------
# [MOD-10] local monitorado: contagem de visitas com histerese
@dataclass
class DwellSite:
    """Bolsão monitorado: onde o robô passou, quantas vezes voltou e há quanto
    tempo está preso nele."""

    position: np.ndarray                  # centro do bolsão [x, y]
    first_seen: float                     # instante da criação [s]
    last_visit_s: float = 0.0             # última vez detectado aqui [s]
    visits: int = 1                       # nº de reentradas contabilizadas
    inside_since: float | None = None     # desde quando está no centro [s]
    away: bool = False                    # saiu do centro desde a última entrada
    reported: bool = False                # já avisou que este local é armadilha
    last_report_s: float = 0.0            # última denúncia de "preso" [s]
                                         # (permite renewedurar o TTL do
                                         #  fantasma enquanto o robô continua
                                         #  preso, em vez de deixá-lo expirar)


# ---------------------------------------------------------------
# [MOD-12] obstáculo fantasma
# ---------------------------------------------------------------
@dataclass
class PhantomObstacle:
    """
    [MOD-15] Obstáculo virtual elíptico (bolha anisotrópica).

    ``position`` é o centro; ``major_axis`` e ``minor_axis`` são os semieixos
    da elipse; ``orientation`` é a orientação do eixo maior no mundo. O eixo
    maior é alinhado com o heading no instante da prisão e cresce com o raio
    mínimo de giro do Ackermann. Assim, o campo força o desvio a começar antes,
    em vez de apenas aumentar isotropicamente a distância ao ponto preso.

    ``radius`` foi mantido como raio equivalente para não quebrar código externo
    que ainda visualize o fantasma como círculo. Internamente, força e distância
    usam sempre a geometria elíptica.
    """
    position: np.ndarray
    ttl: float
    radius: float
    anchor: np.ndarray | None = None
    major_axis: float | None = None
    minor_axis: float | None = None
    orientation: float = 0.0
    # [MOD-18] instante (relógio do ApfState) da criação/último crescimento.
    # Usado só pela visualização para animar a bolha "nascendo".
    birth_s: float = 0.0

    def __post_init__(self):
        if self.major_axis is None:
            self.major_axis = float(self.radius)
        if self.minor_axis is None:
            self.minor_axis = float(self.radius)
        self.radius = float(max(self.major_axis, self.minor_axis))

    def __iter__(self):
        return iter((self.position, self.ttl))

    def __getitem__(self, index):
        return (self.position, self.ttl, self.radius)[index]


def _phantom_parts(phantom) -> tuple[np.ndarray, float, float]:
    """Extrai (posição, ttl, raio equivalente), inclusive do formato antigo."""
    if isinstance(phantom, PhantomObstacle):
        return phantom.position, phantom.ttl, phantom.radius
    point, ttl = phantom[0], phantom[1]
    radius = phantom[2] if len(phantom) > 2 else constants.phantom_obstacle_radius
    return point, ttl, radius


def _phantom_geometry(phantom) -> tuple[np.ndarray, float, float, float]:
    """Retorna centro, semieixo maior, semieixo menor e orientação da bolha."""
    point, _ttl, radius = _phantom_parts(phantom)
    if isinstance(phantom, PhantomObstacle):
        return (np.asarray(point, dtype=float), float(phantom.major_axis),
                float(phantom.minor_axis), float(phantom.orientation))
    return np.asarray(point, dtype=float), float(radius), float(radius), 0.0


def _ellipse_surface_data(position: np.ndarray, phantom):
    """
    Distância aproximada à superfície e normal externa de uma elipse.

    Para z=R(psi)^T(p-c), rho=sqrt((z_x/a)^2+(z_y/b)^2). A fronteira é
    rho=1. A distância assinada aproximada é (rho-1) min(a,b), suficiente
    para manter a lei de Khatib contínua e barata. A normal vem de grad rho.
    """
    center, a, b, psi = _phantom_geometry(phantom)
    a, b = max(a, 1e-6), max(b, 1e-6)
    cp, sp = math.cos(psi), math.sin(psi)
    R = np.array([[cp, -sp], [sp, cp]])
    z = R.T @ (np.asarray(position, dtype=float) - center)
    rho = math.sqrt((z[0] / a) ** 2 + (z[1] / b) ** 2)
    grad_local = np.array([z[0] / (a * a), z[1] / (b * b)])
    normal = R @ grad_local
    n = float(np.linalg.norm(normal))
    if n < 1e-9:
        normal = np.array([-math.cos(psi), -math.sin(psi)])
    else:
        normal /= n
    signed_distance = (rho - 1.0) * min(a, b)
    return signed_distance, normal

def _phantom_anchor(phantom) -> np.ndarray:
    """
    Armadilha a que o ponto fantasma pertence (o bolsão onde o robô ficou
    preso). Para fantasmas antigos (tupla) é a própria posição do ponto.
    """
    if isinstance(phantom, PhantomObstacle) and phantom.anchor is not None:
        return phantom.anchor
    return _phantom_parts(phantom)[0]


# ---------------------------------------------------------------
# [MOD-14] posição do obstáculo virtual: À FRENTE do robô
# ---------------------------------------------------------------
def project_phantom_ahead(
    robot_position: np.ndarray,
    heading: float,
    use_cw: bool = True,
    front_offset: float = None,
    lateral_offset: float = None,
) -> np.ndarray:
    """
    [MOD-14] Calcula o ponto do obstáculo virtual: um ponto À FRENTE do robô
    (no eixo do seu corpo), deslocado lateralmente para o lado OPOSTO ao de
    fuga.

    Por que à frente, e não no local onde o robô ficou preso:

    - Com o fantasma SOBRE o robô (centro do bolsão), a força de repulsão é
      radial e degenerada (o robô está em cima do ponto): a direção da força
      sai do referencial arbitrário do mundo e o robô não ganha nenhuma
      informação sobre QUE DIREÇÃO está bloqueada.
    - Com o fantasma À FRENTE, a repulsão tem direção definida: ela aponta
      para trás (o robô não pode seguir em frente) e, por causa do
      deslocamento lateral, tem uma componente PARA O LADO — que é o que de
      fato DESVIA a trajetória.

    O deslocamento lateral é para o lado oposto ao de fuga: a força de
    repulsão (do ponto para o robô) é a oposta do deslocamento, e portanto
    aponta para o lado escolhido pelo MOD-9 (o lado com mais espaço livre).

    `heading` é o ângulo do robô no mundo [rad]; `use_cw` indica o sentido de
    contorno escolhido pelo MOD-9 (`True` = horário), usando a mesma
    convenção de rotação de `potential_field_force` (`escape_dir`).
    """
    front_offset = (constants.phantom_front_offset
                    if front_offset is None else front_offset)
    lateral_offset = (constants.phantom_lateral_offset
                      if lateral_offset is None else lateral_offset)

    robot_position = np.asarray(robot_position, dtype=float)
    forward = np.array([math.cos(heading), math.sin(heading)])

    # lado de fuga: o MESMO sentido usado por `tangential_repulsive_force` e
    # por `compute_virtual_subgoal` para `use_cw` (rotação de +90° do eixo
    # frontal, com `r_hat` apontando do obstáculo para o robô).
    escape = (np.array([-forward[1], forward[0]]) if use_cw
              else np.array([forward[1], -forward[0]]))

    return robot_position + forward * front_offset - escape * lateral_offset


# Estado (explícito: nada de global nem de atributo emconsegue explicar matematicamente o algoritmo proposto? função)
# ---------------------------------------------------------------
@dataclass
class ApfState:
    drive_state: DriveState = DriveState.NORMAL
    reverse_steps_done: int = 0
    reverse_steps_min: int = 0
    reverse_steps_total: int = 0
    reverse_steer: float = 0.0
    escape_steps_done: int = 0
    escape_steps_total: int = 0
    escape_steer: float = 0.0
    escape_entry_front: float = float("inf")   # d_front ao iniciar o escape
    escape_enabled: bool = False               # a ré conseguiu folga p/ manobrar?

    position_history: deque = field(
        default_factory=lambda: deque(maxlen=constants.stagnation_window))
    cycle_count: int = 0
    last_cycle_position: np.ndarray | None = None
    next_reverse_big: bool = False
    phantom_obstacles: deque = field(
        default_factory=lambda: deque(maxlen=constants.phantom_max_points))

    rotation_bias: float = 0.0

    filtered_force: np.ndarray | None = None
    filtered_speed: float = 0.0
    filtered_steer: float = 0.0
    # [MOD-19] últimas componentes de força (para desenhar no simulador)
    last_forces: dict = field(default_factory=dict)

    last_goal: np.ndarray | None = None
    goal_reached_logged: bool = False

    # [MOD-10] relógio de amostra + locais já visitados (contagem de repetições)
    elapsed_s: float = 0.0
    dwell_sites: deque = field(
        default_factory=lambda: deque(maxlen=constants.repeat_max_sites))
    # site -> instante do último aviso (para não logar toda volta)
    stuck_announced: dict = field(default_factory=dict)
    is_stuck: bool = False
    # [MOD-15/16] geometria e lado escolhidos pela alcançabilidade Ackermann
    escape_use_cw: bool = True
    bubble_major_axis: float = constants.bubble_major_base
    bubble_minor_axis: float = constants.bubble_minor_base
    bubble_orientation: float = 0.0
    reachability_cost_cw: float = float("inf")
    reachability_cost_ccw: float = float("inf")

    # [MOD-18] plano local escolhido (para execução e desenho)
    planner_trajectory: list = field(default_factory=list)
    planner_speed: float = 0.0
    planner_steer: float = 0.0
    planner_cost: float = float("inf")
    # alvo comprometido (antes dos limites de taxa): evita trocar de lado a
    # cada quadro quando a força do APF oscila
    planner_target_speed: float = 0.0
    planner_target_steer: float = 0.0
    planner_commit_until_s: float = 0.0
    # histórico (instante, posição) usado para punir o retorno a locais antigos
    planner_history: deque = field(
        default_factory=lambda: deque(maxlen=constants.planner_history_samples))

    def reset(self) -> None:
        """Restaura o estado inicial (novo episódio / novo objetivo)."""
        self.__init__()

    def reset_recovery_memory(self) -> None:
        """Limpa só a memória de recuperação (fantasmas, ciclos, histerese)."""
        self.cycle_count = 0
        self.last_cycle_position = None
        self.next_reverse_big = False
        self.phantom_obstacles.clear()
        self.position_history.clear()
        self.rotation_bias = 0.0
        self.drive_state = DriveState.NORMAL
        self.reverse_steps_done = 0
        self.reverse_steps_min = 0
        self.reverse_steps_total = 0
        self.reverse_steer = 0.0
        self.escape_steps_done = 0
        self.escape_steps_total = 0
        self.escape_steer = 0.0
        self.escape_entry_front = float("inf")
        self.escape_enabled = False
        self.dwell_sites.clear()
        self.stuck_announced.clear()
        self.planner_trajectory = []
        self.planner_speed = 0.0
        self.planner_steer = 0.0
        self.planner_cost = float("inf")
        self.planner_target_speed = 0.0
        self.planner_target_steer = 0.0
        self.planner_commit_until_s = 0.0
        self.planner_history.clear()

    def add_stuck_site(self, position: np.ndarray, ttl_s: float,
                       anchor: np.ndarray = None, major_axis: float = None,
                       minor_axis: float = None, orientation: float = None) -> bool:
        """
        [MOD-15] Registra ou expande uma bolha artificial anisotrópica.

        Reentradas na mesma armadilha aumentam mais o eixo longitudinal que o
        transversal. Isso preserva passagem lateral e antecipa a curva exigida
        pela cinemática Ackermann, em vez de fechar o mapa com um círculo grande.
        """
        position = np.asarray(position, dtype=float)
        anchor = position if anchor is None else np.asarray(anchor, dtype=float)
        major_axis = float(self.bubble_major_axis if major_axis is None else major_axis)
        minor_axis = float(self.bubble_minor_axis if minor_axis is None else minor_axis)
        orientation = float(self.bubble_orientation if orientation is None else orientation)
        major_axis = clamp(major_axis, constants.bubble_major_base,
                           constants.bubble_major_max)
        minor_axis = clamp(minor_axis, constants.bubble_minor_base,
                           constants.bubble_minor_max)
        merge_radius = constants.phantom_merge_radius
        for index, phantom in enumerate(self.phantom_obstacles):
            point, _ttl, _radius = _phantom_parts(phantom)
            other_anchor = _phantom_anchor(phantom)
            same_anchor = float(np.linalg.norm(other_anchor - anchor)) <= merge_radius
            nearby_point = (not isinstance(phantom, PhantomObstacle)
                            or phantom.anchor is None) and float(np.linalg.norm(
                                np.asarray(point) - position)) <= merge_radius
            if not (same_anchor or nearby_point):
                continue
            _c, old_a, old_b, old_psi = _phantom_geometry(phantom)
            new_a = min(max(old_a, major_axis) + constants.bubble_major_step,
                        constants.bubble_major_max)
            new_b = min(max(old_b, minor_axis) + constants.bubble_minor_step,
                        constants.bubble_minor_max)
            items = list(self.phantom_obstacles)
            items[index] = PhantomObstacle(
                position=np.asarray(point, dtype=float).copy(), ttl=ttl_s,
                radius=max(new_a, new_b), anchor=other_anchor.copy(),
                major_axis=new_a, minor_axis=new_b, orientation=old_psi,
                birth_s=self.elapsed_s)
            self.phantom_obstacles = deque(items, maxlen=constants.phantom_max_points)
            return False
        self.phantom_obstacles.append(PhantomObstacle(
            position=position.copy(), ttl=ttl_s, radius=max(major_axis, minor_axis),
            anchor=anchor.copy(), major_axis=major_axis, minor_axis=minor_axis,
            orientation=orientation, birth_s=self.elapsed_s))
        return True

    def tick(self, dt: float) -> None:
        """Avança o relógio interno e expira fantasmas e locais monitorados."""
        self.elapsed_s += dt
        self.age_phantoms(dt)

        if constants.repeat_window_s <= 0.0:
            return
        # expira pela última VISITA, não pela criação: um local em que o robô
        # ainda está dentro do raio precisa continuar sendo monitorado, mesmo
        # que tenha sido descoberto há muito tempo
        while self.dwell_sites and \
                self.elapsed_s - self.dwell_sites[0].last_visit_s \
                > constants.repeat_window_s:
            self.dwell_sites.popleft()

    def age_phantoms(self, dt: float) -> None:
        """Expira pontos fantasmas antigos (a força de fuga perde força com o tempo)."""
        if constants.phantom_ttl_s <= 0.0:
            return
        still_alive = deque()
        for phantom in self.phantom_obstacles:
            point, ttl, radius = _phantom_parts(phantom)
            ttl -= dt
            if ttl > 0.0:
                still_alive.append(
                    PhantomObstacle(position=np.asarray(point, dtype=float).copy(),
                                    ttl=ttl,
                                    radius=radius,
                                    anchor=_phantom_anchor(phantom).copy(),
                                      major_axis=_phantom_geometry(phantom)[1],
                                      minor_axis=_phantom_geometry(phantom)[2],
                                      orientation=_phantom_geometry(phantom)[3],
                                      birth_s=getattr(phantom, "birth_s", 0.0)))
        self.phantom_obstacles = deque(
            still_alive, maxlen=constants.phantom_max_points)


# ---------------------------------------------------------------
# Funções de base
# ---------------------------------------------------------------
def limit_vector_norm(v: np.ndarray, max_norm: float) -> np.ndarray:
    norm = np.linalg.norm(v)
    if norm < 1e-9:
        return v
    if norm > max_norm:
        return v / norm * max_norm
    return v


def robot_radius(robot) -> float:
    return float(getattr(robot, "radius", constants.robot_radius))


def robot_wheelbase(robot) -> float:
    return float(getattr(robot, "wheel_base", None)
                 or getattr(robot, "wheelbase", constants.wheelbase))


def low_pass_filter(previous, value, alpha: float):
    """Filtro de 1ª ordem; `previous=None` inicializa sem suavizar o 1º comando."""
    if previous is None:
        return value.copy() if isinstance(value, np.ndarray) else value
    return (1.0 - alpha) * previous + alpha * value


# ---------------------------------------------------------------
# LIDAR — normalização para o referencial do robô
# ---------------------------------------------------------------
def prepare_lidar_readings(
    lidar_readings,
    robot_position: np.ndarray,
    robot_theta: float,
) -> list[LidarReading]:
    """
    Normaliza as leituras para um formato único e SEMPRE no referencial do
    robô, que é o referencial usado por todo o resto do controlador:

      - descarta leituras sem hit (`inf`, `NaN`, `>= lidar_range`);
      - converte o ângulo para relativo ao heading (`wrap_to_pi`);
      - garante um `hit_point` finito (reconstrói a partir do raio quando a
        leitura vem em 2-tupla, como em `rospy`/rplidar);
      - converte tudo para `float`/numpy (protege contra `np.float32` e listas).

    Sem isso, um `lidar_range` configurado maior que o real faz um raio sem hit
    virar "obstáculo" a N metros — bug que só aparece no carro real.
    """
    prepared: list[LidarReading] = []

    for item in lidar_readings or ():
        try:
            raw_angle = float(item[0])
            distance = float(item[1])
            raw_point = item[2] if len(item) > 2 else None
        except (TypeError, ValueError, IndexError):
            log.warning("Leitura de lidar ignorada (formato inválido): %r", item)
            continue

        if not math.isfinite(distance) or distance < 0.0 \
                or distance >= constants.lidar_range:
            continue  # sem hit

        # ângulo no mundo -> ângulo relativo ao robô
        angle_world = (raw_angle if constants.lidar_angles_are_world_frame
                       else wrap_to_pi(raw_angle + robot_theta))
        angle_body = wrap_to_pi(angle_world - robot_theta)

        point: np.ndarray | None = None
        if raw_point is not None:
            candidate = np.asarray(raw_point, dtype=float).ravel()
            if candidate.size >= 2 and np.all(np.isfinite(candidate[:2])):
                point = candidate[:2]

        if point is None:
            point = robot_position + distance * np.array(
                [math.cos(angle_world), math.sin(angle_world)])

        prepared.append((angle_body, distance, point))

    return prepared


def lateral_obstacle_clearance(
    readings: list[LidarReading],
    relative_center_angle: float,
    half_angle_deg: float,
) -> float:
    """
    [MOD-9] Distância do obstáculo mais próximo dentro de um cone lateral
    centrado em `relative_center_angle` (ângulo relativo ao heading do
    robô — as leituras já vêm normalizadas nesse referencial).
    Reaproveita a mesma lógica de cone do MOD-8 (`turn_path_obstacle_check`),
    fixada nos lados esquerdo/direito do robô em vez da direção de curva
    pretendida.
    """
    half = math.radians(half_angle_deg)
    distances = [
        d for angle, d, _ in readings
        if abs(wrap_to_pi(angle - relative_center_angle)) <= half
    ]
    return min(distances) if distances else constants.lidar_range


def resolve_rotation_direction(
    readings: list[LidarReading],
    state: ApfState,
    cone_half_angle_deg: float = None,
    tie_margin: float = None,
    bias_alpha: float = None,
) -> bool:
    """
    [MOD-9] Decide entre sentido horário (True) e anti-horário (False) com
    base na leitura real de obstáculos (clearance lateral do lidar) — em vez
    de comparar produtos escalares de força, que já carregariam o próprio viés
    que se quer eliminar. Compara a distância livre do lado direito do robô
    (sentido horário) com a do lado esquerdo (anti-horário); o lado com mais
    espaço livre é preferido. Em caso de empate (diferença dentro de
    `tie_margin`), usa o viés de histerese acumulado de decisões recentes.

    IMPORTANTE: deve ser chamada **uma única vez por ciclo de controle** — a
    histerese é atualizada aqui, então chamar duas vezes (uma para a tangential
    e outra para o subobjetivo virtual) dobra a taxa de aprendizado e faz as
    duas decisões divergirem.
    """
    cone_half_angle_deg = (constants.rotation_clearance_cone_deg
                           if cone_half_angle_deg is None else cone_half_angle_deg)
    tie_margin = constants.rotation_tie_margin if tie_margin is None else tie_margin
    bias_alpha = (constants.rotation_bias_alpha
                  if bias_alpha is None else bias_alpha)

    clearance_right = lateral_obstacle_clearance(
        readings, -math.pi / 2.0, cone_half_angle_deg)
    clearance_left = lateral_obstacle_clearance(
        readings,  math.pi / 2.0, cone_half_angle_deg)

    diff = clearance_right - clearance_left  # > 0 => mais espaço à direita (CW)

    # Histerese tipo Schmitt: trocar de lado exige vantagem maior
    # (switch_margin) para não chacoalhar em obstáculo quase simétrico.
    switch_margin = tie_margin * constants.rotation_switch_margin

    if state.rotation_bias > 1e-6:       # já estava contornando em CW
        choose_cw = diff > -switch_margin
    elif state.rotation_bias < -1e-6:    # já estava contornando em CCW
        choose_cw = diff > switch_margin
    else:                                # sem histórico: primeiro desempate
        choose_cw = diff >= -tie_margin

    target = 1.0 if choose_cw else -1.0
    state.rotation_bias = (1.0 - bias_alpha) * state.rotation_bias \
        + bias_alpha * target

    return choose_cw


def _simulate_ackermann_primitive(robot, steer: float, speed: float,
                                  horizon: float, dt: float):
    """Integra uma primitiva de curvatura constante do modelo Ackermann."""
    x, y = map(float, robot.position[:2])
    theta = float(robot.theta)
    wheelbase = max(robot_wheelbase(robot), 1e-6)
    trajectory = []
    for _ in range(max(1, int(math.ceil(horizon / dt)))):
        x += speed * math.cos(theta) * dt
        y += speed * math.sin(theta) * dt
        theta = wrap_to_pi(theta + speed * math.tan(steer) / wheelbase * dt)
        trajectory.append(np.array([x, y]))
    return trajectory


def _primitive_cost(robot, goal: np.ndarray, readings: list[LidarReading],
                    steer: float, speed: float) -> tuple[float, float]:
    """
    [MOD-16/17] Custo de uma trajetória alcançável de curto horizonte.
    Combina progresso ao objetivo, clearance, esforço de curvatura e colisão.
    """
    traj = _simulate_ackermann_primitive(robot, steer, speed,
                                         constants.reach_horizon_s,
                                         constants.reach_dt_s)
    obstacle_points = [np.asarray(p, dtype=float) for _, _, p in readings]
    required = robot_radius(robot) + constants.reach_clearance_margin
    min_clearance = constants.lidar_range
    if obstacle_points:
        for p in traj:
            min_clearance = min(min_clearance, *(float(np.linalg.norm(p-o))
                                                  for o in obstacle_points))
    terminal_distance = float(np.linalg.norm(traj[-1] - goal))
    curvature = abs(math.tan(steer) / max(robot_wheelbase(robot), 1e-6))
    collision = min_clearance <= required
    cost = (constants.reach_goal_weight * terminal_distance
            + constants.reach_clearance_weight / max(min_clearance-required, 0.05)
            + constants.reach_curvature_weight * curvature * curvature
            + (constants.reach_collision_cost if collision else 0.0))
    return cost, min_clearance


def update_reachability_escape(robot, goal: np.ndarray,
                               readings: list[LidarReading],
                               state: ApfState) -> bool:
    """
    [MOD-16/17] Escolhe esquerda/direita por alcançabilidade Ackermann.

    Para cada lado são testados arcos com diferentes frações do esterçamento
    máximo. O menor custo representa a melhor taxa de progresso viável dentro
    do horizonte. Uma histerese impede alternância rápida entre os lados. A
    mesma análise parametriza a elipse: a=L/tan(delta_max) e b inclui pegada e
    distância de reação.
    """
    speed = max(abs(float(getattr(robot, "speed", 0.0) or 0.0)),
                constants.reach_speed_floor)
    side_cost = {}
    for use_cw, sign in ((True, -1.0), (False, 1.0)):
        candidates = []
        for frac in constants.reach_steer_fractions:
            steer = sign * float(robot.max_steer) * float(frac)
            candidates.append(_primitive_cost(robot, goal, readings, steer, speed)[0])
        side_cost[use_cw] = min(candidates)
    current = state.escape_use_cw
    alternative = not current
    # Só troca se a alternativa superar o lado atual por uma margem real.
    if side_cost[alternative] + constants.reach_switch_hysteresis < side_cost[current]:
        current = alternative
    state.escape_use_cw = current
    state.reachability_cost_cw = side_cost[True]
    state.reachability_cost_ccw = side_cost[False]
    target = 1.0 if current else -1.0
    state.rotation_bias = (1.0 - constants.rotation_bias_alpha) * state.rotation_bias \
        + constants.rotation_bias_alpha * target

    delta_max = max(abs(float(robot.max_steer)), 1e-4)
    r_min = robot_wheelbase(robot) / max(math.tan(delta_max), 1e-4)
    state.bubble_major_axis = clamp(
        constants.bubble_major_base + constants.bubble_major_rmin_gain * r_min,
        constants.bubble_major_base, constants.bubble_major_max)
    state.bubble_minor_axis = clamp(
        constants.bubble_minor_base
        + constants.bubble_minor_robot_gain * robot_radius(robot)
        + speed * constants.bubble_reaction_time,
        constants.bubble_minor_base, constants.bubble_minor_max)
    state.bubble_orientation = float(robot.theta)
    return current


def tangential_repulsive_force(
    robot_position: np.ndarray,
    readings: list[LidarReading],
    use_cw: bool,
    r_robot: float,
    d_s: float,
    k_tang: float,
    min_distance: float,
) -> np.ndarray:
    """Componente tangencial da força de contorno do obstáculo."""
    F_tang = np.zeros(2)

    for angle, distance, hit_point in readings:
        d = max(distance - r_robot, min_distance)
        if d > d_s:
            continue

        r = robot_position - hit_point
        r_norm = np.linalg.norm(r)
        if r_norm < 1e-9:
            continue

        r_hat = r / r_norm
        # tangente no sentido horário / anti-horário em torno do obstáculo
        tang = (np.array([r_hat[1], -r_hat[0]]) if use_cw
                else np.array([-r_hat[1], r_hat[0]]))

        magnitude = k_tang * ((1.0 / d) - (1.0 / d_s)) * (1.0 / d ** 2)
        weight = max(math.cos(angle), 0.0)   # só obstáculos à frente empurram
        F_tang += weight * magnitude * tang

    return F_tang



def _nearest_dwell_site(state: ApfState, position: np.ndarray, radius: float):
    """Índice e distância do local monitorado mais próximo dentro de `radius`."""
    best_index, best_dist = None, radius
    for index, site in enumerate(state.dwell_sites):
        dist = float(np.linalg.norm(site.position - position))
        if dist <= best_dist:
            best_index, best_dist = index, dist
    return best_index, best_dist


def phantom_radius_for_anchor(state: ApfState, anchor: np.ndarray) -> float:
    """Raio do fantasma que cobre `anchor` (o criado ou o inflado), não o de
    outro bolsão qualquer da fila — usado pelos logs da FSM e do MOD-10."""
    anchor = np.asarray(anchor, dtype=float)
    best = None
    radius = constants.phantom_obstacle_radius
    for phantom in state.phantom_obstacles:
        _point, _ttl, phantom_radius = _phantom_parts(phantom)
        dist = float(np.linalg.norm(_phantom_anchor(phantom) - anchor))
        if best is None or dist < best:
            best = dist
            radius = phantom_radius
    return radius


def _report_stuck(state: ApfState, site: "DwellSite", reason: str,
                   heading: float = None, robot_position=None,
                   goal: np.ndarray = None) -> None:
    """
    Registra o obstáculo virtual no local e avisa (com throttle por local).

    [MOD-14] O ponto do FANTASMA é criado À FRENTE do robô (projetado no eixo
    do seu corpo, com um deslocamento lateral para o lado oposto ao de fuga).
    O `anchor` continua sendo o CENTRO do bolsão onde o robô ficou preso: é a
    identidade da armadilha, e é por ele que as denúncias seguintes infliam o
    MESMO ponto em vez de espalhar fantasmas novos.

    A distinção importa porque os dois pontos têm papéis diferentes:

    - `position` (fantasma) é o ponto que REPEL: por estar à frente, a força
      tem direção definida e uma componente lateral que desvia o caminho;
    - `anchor` (armadilha) é onde o robô ficou preso: é o que identifica a
      armadilha para inflar e deduplicar.

    `heading` (theta do robô) é usado para projetar o ponto à frente; se
    faltar, usa-se a direção do goal (quando informado).
    """
    anchor = np.asarray(site.position, dtype=float)

    position = _phantom_point_ahead(state, anchor, heading, robot_position,
                                    goal=goal)

    created = state.add_stuck_site(position, constants.phantom_ttl_s,
                                   anchor=anchor)

    # raio do fantasma que cobre este bolsão (o que foi criado ou inflado)
    radius = phantom_radius_for_anchor(state, anchor)

    site_id = (round(float(anchor[0]), 2), round(float(anchor[1]), 2))
    last_log = state.stuck_announced.get(site_id)
    if last_log is not None and \
            state.elapsed_s - last_log <= constants.repeat_log_throttle_s:
        return
    if created:
        log.warning("PRESO (%s) em %s — obstáculo virtual criado à frente "
                    "em %s (r=%.2f m)",
                    reason, np.round(anchor, 2), np.round(position, 2), radius)
    else:
        # [MOD-12] já existia um fantasma perto: ele foi INFLADO, e é a
        # armadilha que está crescendo, não uma nova armadilha.
        log.warning("PRESO (%s) em %s — obstáculo virtual existente inflado "
                    "(r=%.2f m)",
                    reason, np.round(anchor, 2), radius)
    state.stuck_announced[site_id] = state.elapsed_s


def _phantom_point_ahead(state: ApfState, anchor: np.ndarray,
                         heading: float = None, robot_position=None,
                         goal: np.ndarray = None) -> np.ndarray:
    """
    [MOD-14] Ponto do obstáculo virtual: projetado À FRENTE do robô.

    A direção frontal vem do heading do robô; na falta dele, da direção do
    goal. O sentido lateral (de fuga) vem do `rotation_bias` acumulado pelo
    MOD-9 — o mesmo lado para onde o robô já está contornando.
    """
    origin = anchor if robot_position is None else np.asarray(
        robot_position, dtype=float)

    angle = heading
    if angle is None and goal is not None:
        delta = np.asarray(goal, dtype=float) - origin
        if float(np.linalg.norm(delta)) > 1e-6:
            angle = math.atan2(delta[1], delta[0])
    if angle is None:
        return np.asarray(origin, dtype=float).copy()

    use_cw = state.rotation_bias >= 0.0

    return project_phantom_ahead(origin, angle, use_cw)


def detect_repeated_dwell(
    robot_position: np.ndarray,
    state: ApfState,
    goal: np.ndarray = None,
    radius: float = None,
    repeat_count: int = None,
    exit_radius: float = None,
    forget_radius: float = None,
    heading: float = None,
    speed: float = None,
) -> bool:
    """
    [MOD-10] Detecta que o robô está PRESO, repetindo o mesmo lugar, e infla
    um obstáculo virtual no ponto em que ele ficou.

    `heading` (theta do robô) é repassado ao relato de "preso": hoje o ponto
    fantasma é criado no centro do bolsão (a posição não depende do
    heading), mas o parâmetro fica disponível para a estratégia de
    posicionamento do ponto.

    Dois modos de travamento, ambos invisíveis para `detect_local_minima` (que
    só mede espalhamento numa janela curta de amostras):

    1. PERMANÊNCIA — o robô nunca sai do bolsão (oscilação de poucos
       centímetros). Diagnóstico TEMPORAL: `dwell_max_s` dentro do mesmo local.

    2. REVISITA — o robô sai do bolsão e volta várias vezes. É o shuttle
       A→B→A→B da recuperação: percorre distância real, então nunca parece
       "parado" numa janela curta, mas não sai do lugar.

    O critério é puramente de POSIÇÃO: a cada passo o robô é associado ao
    bolsão_monitorado mais próximo (raio `exit_radius`), e uma revisita conta
    quando ele REENTRA nesse bolsão depois de ter saído. Nenhum limiar de
    deslocamento é usado — um shuttle pode percorrer 2 m por volta e ainda ser
    uma repetição, enquanto navegação normal apenas atravessa bolsões antigos
    sem reentrar neles.

    Por isso a memória dos bolsões é limitada a `forget_radius`: o robô não
    guarda para sempre os bolsões que deixou para trás.

    Devolve `True` apenas no passo em que o local é diagnosticado como preso.
    """
    radius = constants.repeat_radius if radius is None else radius
    repeat_count = constants.repeat_count if repeat_count is None else repeat_count
    exit_radius = (constants.repeat_exit_radius
                   if exit_radius is None else exit_radius)
    forget_radius = (constants.repeat_forget_radius
                     if forget_radius is None else forget_radius)
    forget_radius = max(forget_radius, exit_radius)
    if repeat_count <= 0:
        return False

    # [MOD-18] O timeout de permanência pressupõe que o robô cruze
    # `repeat_radius` a `dwell_min_speed`. Perto de obstáculos o APF reduz a
    # velocidade legitimamente; sem esta correção, um trajeto lento (porém
    # seguro) era acusado de "preso", criava uma bolha e provocava vaivém.
    # Robô parado (speed ≈ 0) mantém o timeout normal, para ainda detectar
    # travamento real.
    effective_dwell_s = constants.dwell_max_s
    if speed is not None and 0.0 < float(speed) < constants.dwell_min_speed:
        effective_dwell_s *= constants.dwell_min_speed / max(float(speed), 1e-3)
        effective_dwell_s = min(effective_dwell_s,
                                3.0 * constants.dwell_max_s)

    # 1) descarta bolsões que o robô deixou para trás
    if forget_radius > 0.0:
        kept = deque(
            site for site in state.dwell_sites
            if float(np.linalg.norm(site.position - robot_position))
            <= forget_radius)
        if kept is not state.dwell_sites:
            state.dwell_sites = kept

    # 2) bolsão em que o robô está agora
    index, dist = _nearest_dwell_site(state, robot_position, exit_radius)

    if index is None:
        state.dwell_sites.append(
            DwellSite(position=robot_position.copy(),
                      first_seen=state.elapsed_s, last_visit_s=state.elapsed_s,
                      visits=1, away=False))
        return False

    site = state.dwell_sites[index]
    inside = dist <= radius
    # [MOD-12] histerese: sair exige `exit_radius`, não `radius`, para a
    # oscilação normal não criar fantasmas novos em vez de inflar o existente.
    far_away = dist > exit_radius

    if inside:
        # PERMANÊNCIA: tempo demais no centro do bolsão, sem sair
        if site.inside_since is None:
            site.inside_since = state.elapsed_s
        elif (state.elapsed_s - site.inside_since >= effective_dwell_s
              and state.elapsed_s - site.last_report_s
              >= effective_dwell_s):
            # [MOD-12] renova o TTL e infla o raio a cada `dwell_max_s`
            # enquanto o robô continua preso.
            site.reported = True
            site.last_report_s = state.elapsed_s
            _report_stuck(state, site, "permanência", heading,
                          robot_position=robot_position, goal=goal)
            return True

        # REVISITA: voltou ao bolsão depois de ter saído dele
        if site.away:
            site.away = False
            site.visits += 1
            if site.visits >= repeat_count:
                _report_stuck(state, site, f"{site.visits} visitas",
                               heading, robot_position=robot_position,
                               goal=goal)
                site.visits = 0
                return True
    else:
        # saiu do centro do bolsão
        site.inside_since = None
        if far_away:
            site.away = True
            # [MOD-12] ao sair de verdade, o local pode ser acusado de novo:
            # uma nova prisão aqui infla o fantasma em vez de duplicá-lo.
            site.reported = False

    site.last_visit_s = state.elapsed_s
    return False


def detect_local_minima(
    robot_position: np.ndarray,
    F_total: np.ndarray,
    goal: np.ndarray,
    state: ApfState,
    stagnation_radius: float = None,
    angle_threshold_deg: float = None,
) -> bool:
    stagnation_radius = (constants.stagnation_radius
                         if stagnation_radius is None else stagnation_radius)
    angle_threshold_deg = (constants.angle_threshold_deg
                           if angle_threshold_deg is None else angle_threshold_deg)

    state.position_history.append(robot_position.copy())

    if len(state.position_history) < state.position_history.maxlen:
        return False

    positions = np.array(state.position_history)
    spread = np.max(np.linalg.norm(positions - positions[0], axis=1))
    stagnated = spread < stagnation_radius

    goal_vec = goal - robot_position
    norm_F = np.linalg.norm(F_total)
    norm_g = np.linalg.norm(goal_vec)
    diverged = False
    if norm_F > 1e-6 and norm_g > 1e-6:
        cos_angle = np.dot(F_total, goal_vec) / (norm_F * norm_g)
        angle_deg = math.degrees(math.acos(clamp(cos_angle, -1.0, 1.0)))
        diverged = angle_deg > angle_threshold_deg

    return stagnated and diverged


def compute_virtual_subgoal(
    robot_position: np.ndarray,
    goal: np.ndarray,
    F_rep: np.ndarray,
    use_cw: bool,
    virtual_offset: float = None,
) -> np.ndarray:
    """Subobjetivo perpendicular a F_rep, no lado com mais espaço livre."""
    virtual_offset = constants.virtual_offset if virtual_offset is None \
        else virtual_offset

    rep_norm = np.linalg.norm(F_rep)
    if rep_norm < 1e-6:
        return goal
    if np.linalg.norm(goal - robot_position) < 1e-6:
        return goal

    rep_dir = F_rep / rep_norm
    escape_dir = (np.array([rep_dir[1], -rep_dir[0]]) if use_cw
                  else np.array([-rep_dir[1], rep_dir[0]]))
    return robot_position + escape_dir * virtual_offset


def nearest_front_obstacle(
    readings: list[LidarReading],
    front_half_angle_deg: float = 40.0,
) -> float:
    half = math.radians(front_half_angle_deg)
    distances = [d for angle, d, _ in readings if abs(angle) <= half]
    return min(distances) if distances else constants.lidar_range


def nearest_rear_obstacle(
    readings: list[LidarReading],
    rear_half_angle_deg: float = 40.0,
) -> float:
    half = math.radians(rear_half_angle_deg)
    distances = [d for angle, d, _ in readings
                 if abs(angle) > (math.pi - half)]
    return min(distances) if distances else constants.lidar_range


# ---------------------------------------------------------------
# [MOD-7] recuperação: ciclos sem progresso + obstáculos fantasmas
# ---------------------------------------------------------------
def _evaluate_cycle_progress(state: ApfState,
                             current_position: np.ndarray,
                             heading: float = None) -> None:
    """
    Compara a posição atual com a registrada quando o robô entrou no ciclo
    BRAKE/REVERSE. Deslocamento pequeno => incrementa "ciclo sem progresso".
    Ao atingir `stuck_cycle_limit`, infla um obstáculo fantasma no ponto de
    mínimo local e sinaliza que a próxima ré deve ser maior.

    [MOD-14] O ponto do FANTASMA é criado À FRENTE do robô (mesma projeção do
    MOD-10); a identidade da armadilha (`anchor`) é o CENTRO do bolsão
    monitorado (o mesmo usado pelo MOD-10), para que a FSM e o detector de
    "preso" inflem o MESMO fantasma em vez de criar dois.
    """
    if state.last_cycle_position is None:
        state.last_cycle_position = current_position.copy()
        return

    displacement = np.linalg.norm(current_position - state.last_cycle_position)

    state.cycle_count = (0 if displacement >= constants.cycle_progress_min
                         else state.cycle_count + 1)

    if state.cycle_count >= constants.stuck_cycle_limit:
        # [MOD-12] passa por `add_stuck_site`: se já existe um fantasma perto
        # (mesma armadilha), ele é inflado em vez de duplicado.
        index, _dist = _nearest_dwell_site(
            state, current_position, constants.repeat_exit_radius)
        anchor = (state.dwell_sites[index].position.copy() if index is not None
                  else np.asarray(current_position, dtype=float))
        position = _phantom_point_ahead(
            state, anchor, heading, robot_position=current_position)
        created = state.add_stuck_site(
            position, constants.phantom_ttl_s, anchor=anchor)
        if created:
            log.warning("FSM: %d ciclos sem progresso — obstáculo fantasma "
                        "criado à frente em %s",
                        constants.stuck_cycle_limit, np.round(position, 3))
        else:
            log.warning("FSM: %d ciclos sem progresso — obstáculo fantasma "
                        "próximo inflado (r=%.2f m)",
                        constants.stuck_cycle_limit,
                        phantom_radius_for_anchor(state, anchor))
        state.cycle_count = 0
        state.last_cycle_position = None
        state.next_reverse_big = True
    else:
        state.last_cycle_position = current_position.copy()


def phantom_repulsive_force(
    robot_position: np.ndarray, phantom_points, d_s: float, k_rep: float,
    min_d: float, inflate_radius: float = None,
    fallback_direction: np.ndarray = None,
) -> np.ndarray:
    """
    [MOD-15] Repulsão da bolha elíptica. A distância é medida até a fronteira
    anisotrópica e a direção é a normal externa da elipse.
    """
    F = np.zeros(2)
    for phantom in phantom_points:
        signed_distance, normal = _ellipse_surface_data(robot_position, phantom)
        if signed_distance > d_s:
            continue
        d = max(signed_distance, min_d)
        if signed_distance <= 0.0 and fallback_direction is not None:
            fb = np.asarray(fallback_direction, dtype=float)
            if np.linalg.norm(fb) > 1e-9 and np.linalg.norm(normal) < 1e-9:
                normal = fb / np.linalg.norm(fb)
        F += k_rep * ((1.0 / d) - (1.0 / d_s)) * (1.0 / d ** 2) * normal
    return F


def phantom_tangential_force(
    robot_position: np.ndarray, phantom_points, use_cw: bool, r_robot: float,
    d_s: float, k_tang: float, min_d: float, robot_theta: float = None,
) -> np.ndarray:
    """
    [MOD-15/16] Tangente à bolha elíptica, orientada pelo lado alcançável.
    A tangente é obtida rotacionando a normal da elipse; portanto acompanha a
    geometria anisotrópica em vez de contornar um círculo equivalente.
    """
    F = np.zeros(2)
    for phantom in phantom_points:
        point, _ttl, _radius = _phantom_parts(phantom)
        signed_distance, normal = _ellipse_surface_data(robot_position, phantom)
        if signed_distance > d_s:
            continue
        d = max(signed_distance, min_d)
        tang = (np.array([normal[1], -normal[0]]) if use_cw
                else np.array([-normal[1], normal[0]]))
        magnitude = k_tang * ((1.0 / d) - (1.0 / d_s)) * (1.0 / d ** 2)
        weight = 1.0
        if robot_theta is not None:
            angle_body = wrap_to_pi(math.atan2(point[1]-robot_position[1],
                                                point[0]-robot_position[0])
                                    - robot_theta)
            weight = max(math.cos(angle_body), 0.0)
        F += weight * magnitude * tang
    return F


# ---------------------------------------------------------------
# [MOD-8] checagem de obstáculo na trajetória de curva pretendida
# ---------------------------------------------------------------
def turn_path_obstacle_check(
    robot_position: np.ndarray,
    candidate_steer: float,
    readings: list[LidarReading],
    lookahead_distance: float,
    cone_half_angle_deg: float,
    k_rep: float,
    d_s: float,
    min_d: float,
) -> tuple[np.ndarray, bool]:
    """
    [MOD-8] Verifica se existe obstáculo dentro do cone de trajetória da curva
    que o robô está prestes a executar (steer candidato, já saturado em
    `max_steer`). Se houver, devolve uma força repulsiva extra no referencial
    do mundo, somada a F_total antes do recálculo final do comando.

    O segundo retorno indica **contribuição efetiva** de força (não simples
    visibilidade): um raio dentro do cone mas além de `d_s` não influence nada,
    então não deve disparar um recálculo de curva.
    """
    F_extra = np.zeros(2)
    if abs(candidate_steer) < 1e-6:
        return F_extra, False

    cone_half = math.radians(cone_half_angle_deg)

    for angle, distance, hit_point in readings:
        if distance > lookahead_distance:
            continue
        if abs(wrap_to_pi(angle - candidate_steer)) > cone_half:
            continue

        r = robot_position - hit_point
        r_norm = np.linalg.norm(r)
        if r_norm < 1e-9:
            continue
        d = max(r_norm, min_d)
        if d > d_s:
            continue

        r_hat = r / r_norm          # direção unitária de fato
        F_extra += k_rep * ((1.0 / d) - (1.0 / d_s)) * (1.0 / d ** 2) * r_hat

    return F_extra, bool(np.linalg.norm(F_extra) > 1e-9)


# ---------------------------------------------------------------
# [MOD-6] FSM de emergência (tem prioridade sobre o APF)
# ---------------------------------------------------------------
def _enter_escape(state: ApfState, position: np.ndarray,
                  d_front: float, heading: float = None) -> None:
    """Sai da ré e inicia a continuação do arco para frente."""
    state.drive_state = DriveState.ESCAPE
    state.escape_steps_done = 0
    state.escape_steps_total = max(1, state.escape_steps_total)
    state.escape_entry_front = d_front
    _evaluate_cycle_progress(state, position, heading)


def collision_recovery_fsm(
    robot,
    readings: list[LidarReading],
    dt: float,
    state: ApfState,
) -> dict | None:
    """
    FSM de recuperação de colisão, com prioridade sobre o APF.

    Ciclo:  NORMAL → BRAKE → REVERSE → ESCAPE → NORMAL

      NORMAL   navega pelo APF até `d_front < d_brake`
      BRAKE    freia; se o obstáculo sumir, volta a NORMAL
      REVERSE  recua até ganhar espaço de manobra (`d_safe`) ou até o teto
               `rev_time_max`
      ESCAPE   segue para frente com o esterçamento OPOSTO ao da ré, o que
               continua o mesmo arco em vez de refazê-lo ao contrário

    Retorna `None` quando o robô deve ser governado pelo APF; caso contrário,
    o comando de recuperação (`{"speed", "steer"}`) — **sem filtro**, para que
    a frenagem não seja suavizada por um LPF com passo lento.
    """
    r_robot = robot_radius(robot)

    d_front = nearest_front_obstacle(readings) - r_robot
    d_back  = nearest_rear_obstacle(readings) - r_robot

    # ----------------------------------------------------------
    # TRANSIÇÕES
    # ----------------------------------------------------------
    if state.drive_state == DriveState.NORMAL:
        if d_front < constants.d_brake:
            state.drive_state = DriveState.BRAKE
            if state.last_cycle_position is None:
                state.last_cycle_position = robot.position.copy()

    elif state.drive_state == DriveState.BRAKE:
        robot_speed = abs(float(getattr(robot, "speed", 0.0) or 0.0))
        speed_ok = robot_speed < constants.speed_stop_threshold

        if d_front >= constants.d_safe:
            # obstáculo se afastou (ex.: obstáculo dinâmico)
            state.drive_state = DriveState.NORMAL
            _evaluate_cycle_progress(state, robot.position, robot.theta)
        elif speed_ok:
            # passou pela frenagem — inicia ré
            state.drive_state = DriveState.REVERSE

            duration = (constants.rev_time_big if state.next_reverse_big
                        else constants.rev_time)
            dt_safe = max(dt, 1e-6)
            state.reverse_steps_total = max(
                1, int(round(constants.rev_time_max / dt_safe)))
            state.reverse_steps_min = max(
                1, int(round(duration / dt_safe)))
            state.next_reverse_big = False
            state.reverse_steps_done = 0

            # Esterçamento da ré não vem de `filtered_steer` (zerado no BRAKE):
            # inclina para o lado livre do MOD-9 para não refazer o mesmo arco.
            steer_away = robot.max_steer * constants.rev_steer_frac
            state.reverse_steer = clamp(
                -steer_away if state.rotation_bias >= 0.0 else steer_away,
                -robot.max_steer, robot.max_steer)

            # [MOD-11] esterçamento oposto ao da ré mantém o sentido de rotação
            # (θ̇ troca sinal com v, não com δ), evitando refazer o mesmo arco.
            state.escape_steer = clamp(-state.reverse_steer,
                                       -robot.max_steer, robot.max_steer)
            state.escape_steps_total = max(
                1, int(round(state.reverse_steps_total
                             * constants.escape_time_frac)))
            state.escape_steps_done = 0

    elif state.drive_state == DriveState.REVERSE:
        state.reverse_steps_done += 1

        # [MOD-11] A ré só termina quando o robô tem espaço de manobra
        # (`d_safe`) ou quando o teto de tempo estourar. Sair da ré sem folga
        # fazia o robô voltar para frente ainda colado no obstáculo.
        has_room = d_front >= constants.d_safe
        long_enough = state.reverse_steps_done >= state.reverse_steps_min
        timed_out = state.reverse_steps_done >= state.reverse_steps_total

        if (has_room and long_enough) or timed_out:
            state.escape_enabled = has_room
            _enter_escape(state, robot.position, d_front, robot.theta)
        elif d_back < constants.d_rear:
            # obstáculo atrás — interrompe a ré imediatamente
            state.escape_enabled = has_room
            _enter_escape(state, robot.position, d_front, robot.theta)

    elif state.drive_state == DriveState.ESCAPE:
        state.escape_steps_done += 1

        if not state.escape_enabled:
            # a ré terminou sem folga: dirigir para frente só empurraria o
            # robô contra o obstáculo. Fica na frenagem; o detector de preso
            # (MOD-10) infla o obstáculo virtual que desloca o robô de lado.
            state.drive_state = DriveState.NORMAL
            _evaluate_cycle_progress(state, robot.position, robot.theta)
        elif state.escape_steps_done >= state.escape_steps_total:
            # terminou o arco: devolve o comando ao APF
            state.drive_state = DriveState.NORMAL
            _evaluate_cycle_progress(state, robot.position, robot.theta)
        elif d_front < state.escape_entry_front - constants.escape_abort_margin:
            # o arco empurra o robô para dentro do obstáculo: aborta
            state.drive_state = DriveState.BRAKE
            _evaluate_cycle_progress(state, robot.position, robot.theta)

    # ----------------------------------------------------------
    # SAÍDAS POR ESTADO
    # ----------------------------------------------------------
    if state.drive_state == DriveState.NORMAL:
        return None  # deixa o APF assumir normalmente

    if state.drive_state == DriveState.BRAKE:
        cmd = {"speed": 0.0, "steer": 0.0}
    elif state.drive_state == DriveState.REVERSE:
        cmd = {"speed": constants.rev_speed, "steer": state.reverse_steer}
    else:
        cmd = {"speed": constants.escape_speed, "steer": state.escape_steer}

    # comando de emergência vai direto ao atuador (sem LPF) e zera a memória
    # do filtro, para o APF não retomar em rampa a partir da ré
    state.filtered_speed = cmd["speed"]
    state.filtered_steer = cmd["steer"]
    return cmd


# ---------------------------------------------------------------
# Campo de potencial
# ---------------------------------------------------------------
def attractive_force(robot_position: np.ndarray, goal: np.ndarray) -> np.ndarray:
    goal_vector = goal - robot_position
    goal_dist = np.linalg.norm(goal_vector)
    if goal_dist < 1e-6:
        return np.zeros(2)
    F_att = constants.k_att * (goal_vector / goal_dist) \
        * min(goal_dist, constants.att_saturation)
    return F_att


def repulsive_force(
    robot_position: np.ndarray,
    readings: list[LidarReading],
    goal_distance: float,
    r_robot: float,
) -> np.ndarray:
    """Força repulsiva de Khatib (1986), com peso por direção e proximidade do goal."""
    F_rep = np.zeros(2)
    goal_weight = 1.0 - math.exp(-goal_distance / constants.goal_repulsive_decay)

    for angle, distance, hit_point in readings:
        d = max(distance - r_robot, constants.min_d)
        if d > constants.d_s:
            continue

        r = robot_position - hit_point
        r_norm = np.linalg.norm(r)
        r_hat = (r / r_norm if r_norm >= 1e-9
                 else -np.array([math.cos(angle), math.sin(angle)]))
        F_rep_i = constants.k_rep * ((1.0 / d) - (1.0 / constants.d_s)) \
            * (1.0 / d ** 2) * r_hat
        weight = max(math.cos(angle), 0.0)  # só o que está à frente empurra
        F_rep += goal_weight * weight * F_rep_i

    return F_rep


def potential_field_force(
    robot,
    goal,
    lidar_readings,
    state: ApfState,
) -> dict:
    """Calcula as componentes do campo e o total filtrado."""
    q = robot.position
    goal_arr = np.asarray(goal, dtype=float).reshape(-1)[:2]
    goal_distance = float(np.linalg.norm(goal_arr - q))

    # [MOD-9] UM desempate CW/CCW por ciclo, compartilhado pela tangential e
    # pelo subobjetivo virtual (decidir duas vezes contaminava a histerese)
    # [MOD-16] lado já escolhido pelas primitivas Ackermann no controlador.
    use_cw = state.escape_use_cw

    F_att = attractive_force(q, goal_arr)

    r_robot = robot_radius(robot)

    F_rep = repulsive_force(q, lidar_readings, goal_distance, r_robot)

    F_rep = limit_vector_norm(F_rep, constants.max_rep)

    # Fantasmas somados após max_rep, com limite próprio e raio individual
    # (último arg = padrão para fantasmas antigos). Se o robô estiver sobre o
    # centro, usa a direção de fuga do subobjetivo como reserva.
    escape_dir = None
    if goal_distance > 1e-6:
        goal_dir = (goal_arr - q) / goal_distance
        escape_dir = (np.array([goal_dir[1], -goal_dir[0]]) if use_cw
                      else np.array([-goal_dir[1], goal_dir[0]]))

    # [MOD-14] `k_rep_phantom` (e não `k_rep`): o fantasma precisa vencer a
    # força atrativa do goal — é ele que tem de DESVIAR o robô, não só
    # atrapalhar.
    F_rep_phantom = limit_vector_norm(
        phantom_repulsive_force(
            q, state.phantom_obstacles, constants.d_s, constants.k_rep_phantom,
            constants.min_d, constants.phantom_obstacle_radius, escape_dir),
        constants.max_rep_phantom)
    F_rep = F_rep + F_rep_phantom

    F_tang = tangential_repulsive_force(
        q, lidar_readings, use_cw, r_robot,
        constants.d_s, constants.k_tang, constants.min_d)

    # [MOD-14] tangencial dos fantasmas: contorna o ponto como obstáculo real,
    # em vez de apenas empurrar o robô para trás.
    F_tang_phantom = phantom_tangential_force(
        q, state.phantom_obstacles, use_cw, r_robot,
        constants.d_s, constants.k_tang_phantom, constants.min_d,
        robot_theta=robot.theta)
    F_tang = F_tang + F_tang_phantom

    F_tang = limit_vector_norm(
        F_tang, constants.max_rep * constants.tangential_limit)

    F_total = F_att + F_rep + F_tang

    in_local_minima = detect_local_minima(q, F_total, goal_arr, state)

    virtual_goal = None
    if in_local_minima:
        virtual_goal = compute_virtual_subgoal(q, goal_arr, F_rep, use_cw)
        vg_vec = virtual_goal - q
        vg_dist = float(np.linalg.norm(vg_vec))
        if vg_dist > 1e-6:
            F_total = attractive_force(q, virtual_goal) + F_rep + F_tang

    state.filtered_force = low_pass_filter(
        state.filtered_force, F_total, constants.alpha)

    # [MOD-19] guarda as componentes para visualização (setas no simulador)
    state.last_forces = {
        "attractive": F_att.copy(),
        "repulsive": F_rep.copy(),
        "repulsive_phantom": F_rep_phantom.copy(),
        "tangential": F_tang.copy(),
        "tangential_phantom": F_tang_phantom.copy(),
        "total": state.filtered_force.copy(),
        "in_local_minima": in_local_minima,
    }

    return {
        "attractive": F_att, "repulsive": F_rep,
        "tangential": F_tang, "total": state.filtered_force,
        "in_local_minima": in_local_minima, "virtual_goal": virtual_goal,
    }


def lidar_obstacle_speed_factor(readings: list[LidarReading]) -> float:
    if not readings:
        return 1.0
    nearest = min(d for _, d, _ in readings)
    if nearest >= constants.slowdown_distance:
        return 1.0
    return clamp(nearest / constants.slowdown_distance,
                 constants.min_factor, 1.0)


# ---------------------------------------------------------------
# Curva: direção de referência -> curvatura -> esterçamento
# ---------------------------------------------------------------
def steer_from_body_force(F: np.ndarray, robot, lookahead: float) -> float:
    """Transforma a força (referencial do mundo) em comando de esterçamento."""
    R_wr = np.array([
        [math.cos(robot.theta), math.sin(robot.theta)],
        [-math.sin(robot.theta), math.cos(robot.theta)],
    ])
    F_body = R_wr @ F
    F_body[1] *= constants.lateral_gain
    F_body[0] = max(F_body[0], constants.min_forward_body)

    norm = np.linalg.norm(F_body)
    if norm < 1e-6:
        return clamp(0.0, -robot.max_steer, robot.max_steer)

    _, y_t = F_body / norm * lookahead
    curvature = (2.0 * y_t) / (lookahead ** 2)
    steer = math.atan(robot_wheelbase(robot) * curvature)
    return clamp(steer, -robot.max_steer, robot.max_steer)


# ---------------------------------------------------------------
# [MOD-18] planejador local de horizonte curto (receding horizon)
# ---------------------------------------------------------------
def _ellipse_signed_distances(points: np.ndarray, phantom) -> np.ndarray:
    """Distância assinada (aproximada) de vários pontos à elipse do fantasma."""
    center, a, b, psi = _phantom_geometry(phantom)
    a, b = max(a, 1e-6), max(b, 1e-6)
    cp, sp = math.cos(psi), math.sin(psi)
    rotation = np.array([[cp, -sp], [sp, cp]])
    z = (np.asarray(points, dtype=float) - center) @ rotation
    rho = np.sqrt((z[:, 0] / a) ** 2 + (z[:, 1] / b) ** 2)
    return (rho - 1.0) * min(a, b)


def _planner_min_clearance(robot, trajectory: np.ndarray,
                            obstacle_points, phantoms) -> float:
    """Menor folga entre a trajetória prevista e obstáculos/bolhas."""
    min_clear = constants.lidar_range
    traj = np.asarray(trajectory, dtype=float)
    if traj.size == 0:
        return min_clear

    if obstacle_points:
        obstacles = np.asarray(obstacle_points, dtype=float)
        if obstacles.size:
            distances = np.linalg.norm(
                traj[:, None, :] - obstacles[None, :, :], axis=2)
            min_clear = min(min_clear,
                            float(distances.min()) - robot_radius(robot))

    for phantom in phantoms:
        # Quando o robô já está DENTRO da bolha, o início do arco é comum a
        # todos os candidatos e uma "folga mínima" não os diferenciaria (todos
        # ficariam com a mesma penetração inicial). Nesse caso recompensamos o
        # arco que MAIS SAI da bolha (maior distância assinada) em vez de medir
        # o ponto de menor folga. Fora da bolha, mantém-se o critério normal de
        # aproximação máxima.
        start_signed = float(_ellipse_signed_distances(
            np.asarray(robot.position, dtype=float).reshape(1, 2), phantom)[0])
        signed = _ellipse_signed_distances(traj, phantom)
        clear = float(signed.max()) if start_signed <= 0.0 else float(signed.min())
        min_clear = min(min_clear, clear)
    return min_clear


def _planner_visited_penalty(state: ApfState, trajectory: np.ndarray) -> float:
    """
    Penaliza trajetórias que voltam a locais visitados há mais de
    `planner_visited_age_s`. É o que desencoraja o vaivém A→B→A→B.
    """
    if not state.planner_history:
        return 0.0
    old = [position for instant, position in state.planner_history
           if state.elapsed_s - instant >= constants.planner_visited_age_s]
    if not old:
        return 0.0

    skip = max(1, int(round(0.30 / max(constants.planner_dt_s, 1e-3))))
    points = np.asarray(trajectory, dtype=float)[skip:]
    if points.size == 0:
        return 0.0

    old_array = np.asarray(old, dtype=float)
    distance = float(np.linalg.norm(
        points[:, None, :] - old_array[None, :, :], axis=2).min())
    if distance >= constants.planner_visited_radius:
        return 0.0
    return (constants.planner_visited_radius - distance) ** 2


def _evaluate_planner_candidate(robot, goal, state: ApfState,
                                steer: float, speed: float,
                                obstacle_points, in_local_minima: bool,
                                nominal_steer: float | None = None,
                                nominal_speed: float | None = None):
    """Custo de uma trajetória Ackermann de horizonte curto."""
    trajectory = _simulate_ackermann_primitive(
        robot, steer, speed, constants.planner_horizon_s,
        constants.planner_dt_s)
    if not trajectory:
        return float("inf"), np.empty((0, 2)), constants.lidar_range

    traj = np.asarray(trajectory, dtype=float)
    terminal = traj[-1]
    goal = np.asarray(goal, dtype=float)
    terminal_distance = float(np.linalg.norm(terminal - goal))

    min_clear = _planner_min_clearance(
        robot, traj, obstacle_points, state.phantom_obstacles)
    required = robot_radius(robot) + constants.planner_clearance_margin
    collision = min_clear <= required

    # [MOD-18] Folga como *déficit* (hinge) e não como 1/d: estar longe do
    # obstáculo não deve penalizar trajetórias mais rápidas. Sem isso, o custo
    # de aproximação dominava o progresso e o planejador preferia rastejar.
    preferred = robot_radius(robot) + constants.planner_clearance_preferred
    clearance_deficit = max(0.0, preferred - min_clear)
    clearance_span = max(preferred - required, 0.05)
    clearance_cost = constants.planner_clearance_weight * (
        clearance_deficit / clearance_span) ** 2

    wheelbase = max(robot_wheelbase(robot), 1e-6)
    curvature = abs(math.tan(steer) / wheelbase)
    path_length = (float(np.sum(np.linalg.norm(np.diff(traj, axis=0), axis=1)))
                   if len(traj) > 1 else 0.0)

    goal_vector = goal - terminal
    goal_norm = float(np.linalg.norm(goal_vector))
    if goal_norm > 1e-6:
        final_heading = wrap_to_pi(
            robot.theta + speed * math.tan(steer) / wheelbase
            * constants.planner_horizon_s)
        heading_error = wrap_to_pi(
            math.atan2(goal_vector[1], goal_vector[0]) - final_heading)
        heading_cost = 1.0 - math.cos(heading_error)
    else:
        heading_cost = 0.0

    steer_change = abs(steer - state.filtered_steer)
    speed_change = abs(speed - state.filtered_speed)
    visited = _planner_visited_penalty(state, traj)

    # [MOD-18] O APF continua sendo a referência de direção: desviar do
    # volante nominal só compensa quando o arco nominal colide ou revisita.
    # Sem esse termo, um custo puramente "distância euclidiana ao goal" em
    # horizonte curto preferia ir reto (e devagar) em vez de curvar para o goal.
    nominal_cost = 0.0
    if nominal_steer is not None:
        steer_scale = max(float(robot.max_steer), 1e-6)
        nominal_cost += constants.planner_nominal_steer_weight * (
            (steer - nominal_steer) / steer_scale) ** 2
    if nominal_speed is not None and nominal_speed > 1e-6:
        # Normaliza pela velocidade MÁXIMA (e não pela nominal): com a nominal
        # baixa perto de obstáculos, a normalização relativa explodia e o
        # planejador ficava preso na velocidade mínima.
        speed_scale = max(float(robot.max_speed), 1e-6)
        nominal_cost += constants.planner_nominal_speed_weight * (
            (speed - nominal_speed) / speed_scale) ** 2

    cost = (
        constants.planner_goal_weight * terminal_distance
        + clearance_cost
        + nominal_cost
        + constants.planner_curvature_weight
        * curvature * curvature * max(path_length, 1.0)
        + constants.planner_steer_change_weight * steer_change * steer_change
        + constants.planner_speed_change_weight * speed_change * speed_change
        + constants.planner_heading_weight * heading_cost
        + constants.planner_visited_weight * visited
        + (constants.planner_collision_cost if collision else 0.0)
    )
    if in_local_minima:
        cost += constants.planner_local_minima_turn_weight * max(
            0.0, 1.0 - abs(steer) / max(robot.max_steer, 1e-6))
    return cost, traj, min_clear


def plan_motion(robot, goal, readings, state: ApfState,
                nominal_speed: float, nominal_steer: float,
                dt: float, in_local_minima: bool = False):
    """
    [MOD-18] Escolhe o próximo comando avaliando trajetórias à frente.

    A cada ciclo são simulados arcos Ackermann com diferentes esterçamentos e
    velocidades. O melhor custo é executado apenas no primeiro passo; no ciclo
    seguinte o plano é recalculado com o estado atualizado. A histerese evita
    trocar de arco a cada quadro e a taxa máxima de volante/velocidade suaviza
    a transição. Devolve `(speed, steer, trajetória_escolhida, custo)`.
    """
    if not constants.planner_enabled:
        return nominal_speed, nominal_steer, [], float("inf")

    max_steer = float(robot.max_steer)
    offsets = constants.planner_steer_offsets

    steer_candidates = []
    for fraction in offsets:
        steer = clamp(nominal_steer + fraction * max_steer,
                      -max_steer, max_steer)
        if not any(abs(steer - other) < 1e-4 for other in steer_candidates):
            steer_candidates.append(steer)
    for steer in (-max_steer, 0.0, max_steer):
        if not any(abs(steer - other) < 1e-4 for other in steer_candidates):
            steer_candidates.append(steer)

    # [MOD-18] O piso de velocidade evita que o planejador "congele" quando a
    # lei do APF reduz demais a velocidade perto de um obstáculo. A segurança
    # passa a ser responsabilidade da folga prevista no horizonte: o piso só é
    # usado como candidato, e arcos que colidem/encostam são descartados.
    base_speed = max(abs(float(nominal_speed)), constants.planner_speed_floor)
    speed_cap = base_speed
    speed_candidates = []
    for fraction in constants.planner_speed_fractions:
        speed = clamp(base_speed * fraction, 0.0, speed_cap)
        if not any(abs(speed - other) < 1e-4 for other in speed_candidates):
            speed_candidates.append(speed)
    if in_local_minima:
        escape_speed = clamp(base_speed * constants.planner_escape_speed_fraction,
                             0.0, speed_cap)
        if not any(abs(escape_speed - other) < 1e-4
                   for other in speed_candidates):
            speed_candidates.append(escape_speed)

    obstacle_points = [np.asarray(point, dtype=float)
                       for _, _, point in readings]

    required_clearance = (robot_radius(robot)
                          + constants.planner_clearance_margin)
    nominal_required_clearance = (robot_radius(robot)
                                  + constants.planner_nominal_safety_margin)

    # [MOD-18] Regra de ouro: o arco NOMINAL do APF é executado sempre que
    # estiver livre no horizonte. O planejador só investiga alternativas quando
    # esse arco colide ou volta a um local já visitado. Assim ele suaviza o APF
    # sem inventar desvios próprios (o que fazia o robô dar voltas maiores).
    nominal_cost, nominal_trajectory, nominal_clearance = \
        _evaluate_planner_candidate(
            robot, goal, state, nominal_steer, nominal_speed,
            obstacle_points, in_local_minima, nominal_steer, nominal_speed)
    nominal_visited = _planner_visited_penalty(state, nominal_trajectory)
    visited_gate = (constants.planner_visited_weight > 0.0
                    and nominal_visited
                    > constants.planner_accept_visited_penalty)
    nominal_ok = (
        nominal_cost < float("inf")
        and nominal_clearance > nominal_required_clearance
        and not visited_gate)

    if nominal_ok:
        target_cost = nominal_cost
        target_speed = max(float(nominal_speed), 0.0)
        target_steer = float(nominal_steer)
        target_trajectory = nominal_trajectory
    else:
        # O plano anterior é um ALVO (antes dos limites de taxa), e não o
        # comando já clipado. Mantê-lo por `planner_commit_s` evita o vaivém
        # quando a força do APF alterna de lado entre quadros.
        previous = None
        if state.planner_target_speed > 1e-6:
            previous = _evaluate_planner_candidate(
                robot, goal, state, state.planner_target_steer,
                state.planner_target_speed, obstacle_points, in_local_minima,
                nominal_steer, nominal_speed)
        if previous is None:
            previous_cost, previous_trajectory, previous_clearance = (
                float("inf"), np.empty((0, 2)), 0.0)
        else:
            previous_cost, previous_trajectory, previous_clearance = previous
        previous_safe = (previous_cost < float("inf")
                         and previous_clearance > required_clearance)

        committed = (previous_safe
                     and state.elapsed_s < state.planner_commit_until_s)

        if committed:
            target_cost = previous_cost
            target_speed = state.planner_target_speed
            target_steer = state.planner_target_steer
            target_trajectory = previous_trajectory
        else:
            best = None
            for steer in steer_candidates:
                for speed in speed_candidates:
                    cost, trajectory, clearance = _evaluate_planner_candidate(
                        robot, goal, state, steer, speed, obstacle_points,
                        in_local_minima, nominal_steer, nominal_speed)
                    if best is None or cost < best[0]:
                        best = (cost, speed, steer, trajectory, clearance)
            if best is None:
                return nominal_speed, nominal_steer, [], float("inf")

            target_cost, target_speed, target_steer, \
                target_trajectory, _ = best

            # Histerese: mantém o alvo anterior se ele não for pior por margem.
            if previous_safe and previous_cost <= target_cost + \
                    constants.planner_switch_hysteresis:
                target_cost = previous_cost
                target_speed = state.planner_target_speed
                target_steer = state.planner_target_steer
                target_trajectory = previous_trajectory

            # Um novo compromisso a cada replanejamento; se o alvo ficar
            # insustentável antes disso, a checagem de colisão libera a troca.
            state.planner_commit_until_s = (state.elapsed_s
                                            + constants.planner_commit_s)

    # Limites de taxa: o volante e a velocidade não saltam entre ciclos.
    max_steer_step = constants.planner_max_steer_rate * max(dt, 1e-6)
    steer = clamp(target_steer,
                  state.filtered_steer - max_steer_step,
                  state.filtered_steer + max_steer_step)
    steer = clamp(steer, -max_steer, max_steer)

    max_speed_step = constants.planner_max_accel * max(dt, 1e-6)
    speed = clamp(target_speed,
                  state.filtered_speed - max_speed_step,
                  state.filtered_speed + max_speed_step)
    speed = clamp(speed, 0.0, robot.max_speed)

    # Reavalia o comando efetivamente executado (após os limites de taxa) para
    # que a trajetória desenhada corresponda ao plano real.
    _executed_cost, executed_trajectory, _ = _evaluate_planner_candidate(
        robot, goal, state, steer, speed, obstacle_points, in_local_minima,
        nominal_steer, nominal_speed)

    state.planner_target_speed = float(target_speed)
    state.planner_target_steer = float(target_steer)
    state.planner_speed = float(speed)
    state.planner_steer = float(steer)
    state.planner_cost = float(target_cost)
    state.planner_trajectory = [np.asarray(point, dtype=float)
                                for point in executed_trajectory]
    return speed, steer, state.planner_trajectory, target_cost


# ---------------------------------------------------------------
# Controlador
# ---------------------------------------------------------------
def apf_control(
    robot,
    goal,
    dt: float,
    lidar_readings=None,
    state: ApfState | None = None,
) -> dict:
    """
    Núcleo do APF + FSM de recuperação (sem acoplamento ao hivebr).

        robot          : objeto com position/theta/max_speed/max_steer/radius
        goal           : (x, y) ou (x, y, theta) — None = sem objetivo
        dt             : passo de integração [s]
        lidar_readings : lista de (angle, distance[, hit_point])
        state          : `ApfState` explícita (crie uma por robô/recuperável)

    Devolve `{"speed": m/s, "steer": rad}`.

    Use `apf_controller` quando for plugar no `hivebr.engine.Simulator`;
    esta função é o passo puro, útil para testes e para robôs reais.
    """
    if goal is None:
        return {"speed": 0.0, "steer": 0.0}

    state = _DEFAULT_STATE if state is None else state
    dt = max(float(dt), 1e-6)

    goal_arr = np.asarray(goal, dtype=float).reshape(-1)[:2]

    # memória de recuperação é por objetivo: ao trocar de waypoint, limpa
    if constants.reset_memory_on_new_goal and (
            state.last_goal is None
            or np.linalg.norm(state.last_goal - goal_arr) > 1e-6):
        if state.last_goal is not None:
            state.reset_recovery_memory()
            state.filtered_speed = 0.0
            state.filtered_steer = 0.0
            log.info("Novo objetivo %s — memória de recuperação limpa",
                     np.round(goal_arr, 2))
        state.last_goal = goal_arr.copy()
        state.goal_reached_logged = False

    state.tick(dt)

    # [MOD-18] histórico usado para desencorajar o vaivém (ver plan_motion).
    state.planner_history.append(
        (state.elapsed_s, np.asarray(robot.position, dtype=float).copy()))

    readings = prepare_lidar_readings(lidar_readings, robot.position, robot.theta)
    # [MOD-16/17] a escolha do lado e os semieixos dependem do estado atual do
    # Ackermann; por isso são atualizados antes da detecção que cria a bolha.
    update_reachability_escape(robot, goal_arr, readings, state)

    # [MOD-10] avaliado antes da força: o fantasma criado aqui já entra no
    # cálculo deste passo, inclusive durante a recuperação.
    state.is_stuck = detect_repeated_dwell(robot.position, state, goal_arr,
                                             heading=robot.theta,
                                             speed=getattr(robot, "speed", None))

    # ----------------------------------------------------------
    # [MOD-6] FSM DE EMERGÊNCIA — prioridade sobre o APF
    # ----------------------------------------------------------
    fsm_cmd = collision_recovery_fsm(robot, readings, dt, state)
    if fsm_cmd is not None:
        # O arco do planejador é de marcha à frente; não desenhe um plano
        # obsoleto enquanto a FSM recua ou freia.
        state.planner_trajectory = []
        return fsm_cmd

    # ----------------------------------------------------------
    # APF normal
    # ----------------------------------------------------------
    forces = potential_field_force(robot, goal_arr, readings, state)
    F = forces["total"]
    norm = float(np.linalg.norm(F))
    if norm < 1e-8:
        return {"speed": 0.0, "steer": state.filtered_steer}

    goal_vector = goal_arr - robot.position
    goal_distance = float(np.linalg.norm(goal_vector))

    if goal_distance < constants.goal_stop_radius:
        if not state.goal_reached_logged:
            log.info("Goal reached! Stopping.")
            state.goal_reached_logged = True
        return {"speed": 0.0, "steer": 0.0}

    lookahead = clamp(constants.lookahead_base
                      + constants.lookahead_gain * goal_distance,
                      constants.lookahead_min, constants.lookahead_max)

    steer = steer_from_body_force(F, robot, lookahead)

    # ----------------------------------------------------------
    # [MOD-8] obstáculo na trajetória da curva pretendida
    # ----------------------------------------------------------
    F_extra, obstacle_in_turn = turn_path_obstacle_check(
        robot.position, steer, readings,
        constants.turn_check_lookahead, constants.turn_check_cone_deg,
        constants.turn_check_k_rep, constants.d_s, constants.min_d)

    if obstacle_in_turn:
        steer = steer_from_body_force(F + F_extra, robot, lookahead)
        F = F + F_extra       # a lei de velocidade-curvatura usa a força ajustada
        norm = float(np.linalg.norm(F))

    # captura final: alinha o heading com o goal
    if goal_distance < constants.goal_capture_radius:
        theta_goal = math.atan2(goal_vector[1], goal_vector[0])
        heading_error = wrap_to_pi(theta_goal - robot.theta)
        steer = clamp(constants.capture_heading_gain * heading_error,
                      -robot.max_steer, robot.max_steer)
        speed = max(robot.max_speed * constants.capture_speed_factor
                    * math.exp(-constants.capture_heading_decay
                               * abs(heading_error)),
                    constants.min_creep_speed)
        return _filtered_command(speed, steer, state)

    speed_factor = lidar_obstacle_speed_factor(readings)

    # [MOD-4] lei velocidade-curvatura (Lefévre 2014)
    speed = robot.max_speed * math.tanh(constants.k_lin * norm)
    kappa_normalized = abs(steer) / max(robot.max_steer, 1e-6)
    speed *= (1.0 - constants.curvature_slowdown * math.sqrt(kappa_normalized))

    # [MOD-5] redução em mínimo local
    if forces["in_local_minima"]:
        speed *= constants.local_minima_factor

    speed *= speed_factor
    # piso aplicado DEPOIS das reduções e dentro da faixa do atuador:
    # um piso alto aqui anulava o slowdown por obstáculo
    speed = clamp(speed, constants.min_speed, robot.max_speed)

    # ----------------------------------------------------------
    # [MOD-18] PLANEJAMENTO DE HORIZONTE CURTO
    # O APF acima fornece o comando nominal. Antes de planejar, aplicamos o
    # MESMO filtro de 1ª ordem usado quando o planejador está desligado: é ele
    # que remove o ruído do gradiente perto de obstáculos. Sem isso, o
    # planejador perseguia o nominal cru (oscilante) e o robô dava voltas
    # maiores do que no APF puro. O planejador avalia arcos Ackermann em torno
    # desse nominal já suavizado e executa apenas o primeiro passo.
    # ----------------------------------------------------------
    _filtered_command(speed, steer, state)
    speed, steer, _trajectory, _cost = plan_motion(
        robot, goal_arr, readings, state,
        state.filtered_speed, state.filtered_steer, dt,
        in_local_minima=forces["in_local_minima"])

    # O planejador devolve o comando efetivamente executado (já com limites de
    # taxa). Guardá-lo como memória do filtro mantém a continuidade entre
    # quadros, mas o ruído do APF cru não entra mais na decisão.
    state.filtered_speed = float(speed)
    state.filtered_steer = float(steer)
    return {"speed": state.filtered_speed, "steer": state.filtered_steer}


def _filtered_command(speed: float, steer: float,
                      state: ApfState) -> dict:
    state.filtered_speed = low_pass_filter(
        state.filtered_speed, speed, constants.alpha)
    state.filtered_steer = low_pass_filter(
        state.filtered_steer, steer, constants.alpha)
    return {"speed": float(state.filtered_speed),
            "steer": float(state.filtered_steer)}


# Estado usado quando `state=None` (compatibilidade com uso simples/simulador).
# Para produção, prefira passar uma `ApfState` explícita por robô.
_DEFAULT_STATE = ApfState()

# Uma `ApfState` por objeto de robô. `WeakKeyDictionary` evita guardar
# referências fortes aos B-bots (e vazar memória entre episódios).
_ROBOT_STATES: "weakref.WeakKeyDictionary[object, ApfState]" = \
    weakref.WeakKeyDictionary()


def state_for_robot(robot, state: ApfState | None = None) -> ApfState:
    """Devolve a `ApfState` do robô, criando-a na primeira chamada."""
    if state is not None:
        return state
    try:
        robot_state = _ROBOT_STATES.get(robot)
        if robot_state is None:
            robot_state = ApfState()
            _ROBOT_STATES[robot] = robot_state
        return robot_state
    except TypeError:
        # Objeto sem suporte a weakref/hash: cai no estado global antigo.
        return _DEFAULT_STATE


def reset_robot_state(robot=None) -> None:
    """
    Limpa a memória de recuperação de um robô (ou de todos, sem argumento).

    Útil quando o experimento reinicia e os mesmos objetos de robô são
    reaproveitados pelo motor.
    """
    if robot is None:
        _ROBOT_STATES.clear()
        _DEFAULT_STATE.reset()
        return
    state = _ROBOT_STATES.pop(robot, None)
    if state is not None:
        state.reset()


def apf_controller(
    robot,
    world=None,
    goal=None,
    config=None,
    dt: float | None = None,
    lidar_readings=None,
    state: ApfState | None = None,
) -> dict:
    """
    Entrada compatível com o controlador de baixo nível do hivebr.

    O motor chama:

        apf_controller(robot, world, goal, config, dt, lidar_readings)

    e espera ``{"speed": ..., "steer": ...}`` para um B-bot Ackermann.

    Também aceita a assinatura direta antiga:

        apf_controller(robot, goal, dt, lidar_readings[, state])

    A configuração do YAML (``config["controller"]``, ``config["lidar"]`` e
    ``config["robot"]``) é aplicada a cada chamada; o estado de recuperação é
    mantido separadamente por robô, então uma frota pode compartilhar esta
    mesma função.
    """
    # Assinatura antiga: o terceiro argumento posicional é o dt (float),
    # enquanto na assinatura do hivebr ele é o goal (array/tupla/None).
    if isinstance(goal, (int, float, np.floating)):
        legacy_goal = world
        legacy_dt = float(goal)
        legacy_lidar = config
        legacy_state = dt if isinstance(dt, ApfState) else state
        return apf_control(robot, legacy_goal, legacy_dt,
                           legacy_lidar, legacy_state)

    configure(config)

    if dt is None:
        dt = 0.03
    robot_state = state_for_robot(robot, state)
    return apf_control(robot, goal, float(dt), lidar_readings, robot_state)


# Nome explícito para quem preferir deixar claro que é o controlador do hivebr.
hivebr_controller = apf_controller


def reset_recovery_state() -> None:
    """Reseta o estado padrão do módulo (compatibilidade com a API antiga)."""
    reset_robot_state()


# ---------------------------------------------------------------
# Demonstração com o simulador hivebr
# ---------------------------------------------------------------
def build_demo_config(config_path=None) -> dict:
    """Configuração mínima de um B-bot Ackermann para testar o APF no hivebr."""
    from pathlib import Path

    from hivebr.engine import load_config

    if config_path is None:
        config_path = Path(__file__).resolve().parent / "config" / "default.yaml"
    config = load_config(config_path)

    robot = {
        "id": 0,
        "type": "ackermann",
        "initial_pose": [1.0, 1.0, 0.0],
        "radius": 0.30,
        "length": 0.70,
        "width": 0.40,
        "wheel_base": 0.50,
        "max_speed": 1.20,
        "max_steer": 0.60,
        "waypoints": [[6.0, 4.0, 0.0]],
    }
    config.setdefault("robot", {}).update(
        {k: v for k, v in robot.items() if k not in ("id", "waypoints")})
    config["robots"] = [robot]

    config.setdefault("lidar", {}).update({
        "enabled": True,
        "num_rays": 181,
        "range": 6.0,
        "fov_deg": 360,
    })

    # `Simulator.load_scene_from_config` lê a lista top-level `obstacles`.
    config["obstacles"] = [
        {"x": 3.5, "y": 2.5, "radius": 0.45},
    ]

    config.setdefault("controller", {}).update({
        "goal_stop_radius": 0.30,
        "repulsive_radius": 2.5,
        "emergency_brake_distance": 0.70,
        "emergency_safe_distance": 0.90,
        "reverse_duration_s": 1.2,
    })
    config.setdefault("waypoints", {})["goal_tolerance"] = 0.30
    return config


def _ellipse_world_points(center, major_axis: float, minor_axis: float,
                          orientation: float, samples: int = 64) -> np.ndarray:
    """Pontos do contorno da elipse no referencial do mundo."""
    angles = np.linspace(0.0, 2.0 * math.pi, samples)
    cp, sp = math.cos(orientation), math.sin(orientation)
    local = np.column_stack((major_axis * np.cos(angles),
                             minor_axis * np.sin(angles)))
    rotation = np.array([[cp, -sp], [sp, cp]])
    return np.asarray(center, dtype=float) + local @ rotation.T


def _screen_points(camera, points) -> list[tuple[int, int]]:
    return [camera.world_to_screen(float(p[0]), float(p[1])) for p in points]


def _draw_arrow(surface, start, end, color, width: int = 3) -> None:
    """Desenha uma seta (linha + cabeça) em pixels sobre `surface`."""
    import pygame

    if start == end:
        return
    pygame.draw.line(surface, color, start, end, width)
    angle = math.atan2(end[1] - start[1], end[0] - start[0])
    head = max(6.0, width * 3.0)
    wing = 0.5
    head_points = [
        end,
        (end[0] - head * math.cos(angle - wing),
         end[1] - head * math.sin(angle - wing)),
        (end[0] - head * math.cos(angle + wing),
         end[1] - head * math.sin(angle + wing)),
    ]
    pygame.draw.polygon(surface, color, head_points)


def _draw_force_arrows(overlay, camera, robot, state: ApfState) -> None:
    """
    [MOD-19] Desenha as componentes do campo de forças a partir do robô.

    A resultante (branco) é o vetor que de fato orienta o Ackermann; as
    componentes mostram *por que* ele aponta para ali. A repulsiva das bolhas
    é destacada em laranja para deixar claro quanto do desvio vem do fantasma.
    """
    forces = getattr(state, "last_forces", None)
    if not forces:
        return

    import pygame

    origin = camera.world_to_screen(float(robot.x), float(robot.y))

    def arrow(vector, color, width):
        vec = np.asarray(vector, dtype=float)
        norm = float(np.linalg.norm(vec))
        if norm < 1e-6:
            return
        length = clamp(norm * constants.force_arrow_scale,
                       constants.force_arrow_min,
                       constants.force_arrow_max)
        tip_world = np.asarray(robot.position, dtype=float) + vec / norm * length
        tip = camera.world_to_screen(float(tip_world[0]), float(tip_world[1]))
        _draw_arrow(overlay, origin, tip, color, width)

    repulsive = np.asarray(forces.get("repulsive", np.zeros(2)), dtype=float)
    rep_phantom = np.asarray(forces.get("repulsive_phantom", np.zeros(2)),
                             dtype=float)
    repulsive_real = repulsive - rep_phantom

    # componentes (linhas finas) primeiro; resultante por cima
    arrow(forces.get("attractive"), (80, 225, 120, 220), 2)
    arrow(repulsive_real, (80, 150, 255, 220), 2)
    arrow(rep_phantom, (255, 165, 60, 235), 3)
    arrow(forces.get("tangential"), (220, 120, 255, 200), 2)
    arrow(forces.get("total"), (255, 255, 255, 255), 3)

    # marca o robô na origem das setas
    pygame.draw.circle(overlay, (255, 255, 255, 220), origin, 3)


_LEGEND_FONT = None


def _draw_force_legend(surface) -> None:
    """Legenda compacta das cores das setas de força."""
    global _LEGEND_FONT
    import pygame

    if _LEGEND_FONT is None:
        try:
            _LEGEND_FONT = pygame.font.SysFont("consolas", 14)
        except Exception:
            _LEGEND_FONT = pygame.font.Font(None, 16)

    entries = [
        ((255, 255, 255), "resultante"),
        ((80, 225, 120), "atrativa"),
        ((80, 150, 255), "repulsiva"),
        ((255, 165, 60), "bolha"),
        ((220, 120, 255), "tangencial"),
    ]
    x, y = 12, 12
    line_h = 18
    box = pygame.Surface((150, line_h * len(entries) + 10), pygame.SRCALPHA)
    box.fill((0, 0, 0, 120))
    for index, (color, label) in enumerate(entries):
        row_y = 5 + index * line_h
        pygame.draw.line(box, color, (8, row_y + 7), (30, row_y + 7), 3)
        text = _LEGEND_FONT.render(label, True, color)
        box.blit(text, (36, row_y))
    surface.blit(box, (x, y))


def draw_debug(sim, screen) -> None:
    """
    Desenha as bolhas (obstáculos fantasma) e o plano local do APF.

    Use como ``draw_callback`` do ``Simulator``:

        Simulator(config=..., controller=apf_controller,
                  draw_callback=draw_debug)

    Cada bolha aparece preenchida em vermelho translúcido, com contorno
    amarelo. Quando nasce (ou cresce após uma nova prisão), ela "estufa" de
    ~35% até o tamanho real em 0,6 s e o contorno pulsa; assim o crescimento
    fica visível em tempo real. A trajetória ciano é o arco escolhido pelo
    planejador de horizonte curto.
    """
    import pygame

    camera = sim.camera
    overlay = pygame.Surface(screen.get_size(), pygame.SRCALPHA)

    for robot in list(getattr(sim, "robots", [])):
        state = _ROBOT_STATES.get(robot)
        if state is None:
            continue

        now = state.elapsed_s
        for phantom in state.phantom_obstacles:
            center, major, minor, psi = _phantom_geometry(phantom)
            age = max(0.0, now - getattr(phantom, "birth_s", now))
            growth = min(1.0, 0.35 + age / 0.6)
            growing = age < 0.6

            ttl_total = max(constants.phantom_ttl_s, 1e-3)
            life = clamp(getattr(phantom, "ttl", ttl_total) / ttl_total,
                         0.0, 1.0)
            fill_alpha = int(clamp(45.0 + 85.0 * life, 0.0, 140.0))
            edge_alpha = int(clamp(120.0 + 120.0 * life, 0.0, 255.0))

            points = _screen_points(camera, _ellipse_world_points(
                center, major * growth, minor * growth, psi))
            if len(points) >= 3:
                pygame.draw.polygon(overlay, (235, 60, 60, fill_alpha),
                                    points)
                pygame.draw.polygon(overlay, (255, 210, 60, edge_alpha),
                                    points, width=2)

            if growing:
                # contorno do tamanho final: mostra para onde a bolha cresce
                final_points = _screen_points(camera, _ellipse_world_points(
                    center, major, minor, psi))
                if len(final_points) >= 3:
                    pulse = 1.0 - age / 0.6
                    pygame.draw.polygon(
                        overlay, (255, 210, 60, int(180 * pulse)),
                        final_points, width=1)

            anchor = _phantom_anchor(phantom)
            pygame.draw.circle(overlay, (255, 255, 255, edge_alpha),
                               camera.world_to_screen(float(anchor[0]),
                                                      float(anchor[1])), 3)

        trajectory = state.planner_trajectory
        if len(trajectory) >= 2:
            points = _screen_points(camera, trajectory)
            pygame.draw.lines(overlay, (70, 220, 255, 200), False, points, 2)
            pygame.draw.circle(overlay, (70, 220, 255, 230), points[-1], 4)

        if constants.draw_forces:
            _draw_force_arrows(overlay, camera, robot, state)

    if constants.draw_forces:
        _draw_force_legend(overlay)

    screen.blit(overlay, (0, 0))


def run_demo() -> None:
    """Abre o hivebr com um B-bot Ackermann controlado pelo APF."""
    from hivebr.engine import Simulator

    sim = Simulator(config=build_demo_config(), controller=apf_controller,
                    draw_callback=draw_debug)
    sim.run()


if __name__ == "__main__":
    run_demo()