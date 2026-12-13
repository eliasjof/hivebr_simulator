"""Solucao do professor - mapa do LiDAR visto de outra pose (nivel 5).

Atividade `lidar-remap`. Leva a varredura do robo A ao mundo e depois para o
referencial do robo B, usando a inversa de uma transformacao rigida.
"""

import math

import matplotlib.pyplot as plt
import numpy as np

POSE_A = (1.2, 1.0, 20.0)
POSE_B = (4.0, 3.0, -35.0)

LEITURAS = [
    (0, 1.46), (10, 1.00), (20, 1.04), (30, 1.24), (40, 1.60), (50, 2.34),
    (60, 5.08), (70, 5.00), (80, 5.08), (90, 3.51), (100, 2.40), (110, 1.87),
    (120, 1.57), (130, 1.39), (140, 1.28), (150, 1.22), (160, 1.20), (170, 1.22),
    (180, 1.28), (190, 1.39), (200, 1.56), (210, 1.31), (220, 1.15), (230, 1.06),
    (240, 1.02), (250, 1.00), (260, 1.02), (270, 1.06), (280, 1.15), (290, 1.31),
    (300, 1.56), (310, 2.00), (320, 2.92), (330, 5.76), (340, 6.80), (350, 6.90),
]


def matriz_homogenea(x, y, theta_graus):
    """Matriz 3x3 de rotacao em theta seguida da translacao (x, y)."""
    a = math.radians(theta_graus)
    c, s = math.cos(a), math.sin(a)
    return np.array([
        [c, -s, x],
        [s, c, y],
        [0.0, 0.0, 1.0],
    ])


def inversa_homogenea(T):
    """Inversa de uma transformacao rigida 3x3."""
    R = T[:2, :2]
    t = T[:2, 2]
    inv = np.eye(3)
    inv[:2, :2] = R.T
    inv[:2, 2] = -R.T @ t
    return inv


def scan_para_mundo(leituras, pose):
    """Converte (angulo, distancia) do robo A em pontos (x, y) do mundo."""
    T = matriz_homogenea(*pose)
    locais = np.array([
        [d * math.cos(math.radians(a)), d * math.sin(math.radians(a)), 1.0]
        for a, d in leituras
    ])
    return (T @ locais.T).T[:, :2]


def mundo_para_local(pontos, pose):
    """Leva pontos do mundo para o referencial da pose informada."""
    T_inv = inversa_homogenea(matriz_homogenea(*pose))
    arr = np.asarray(pontos, dtype=float)
    homogeneos = np.hstack([arr, np.ones((len(arr), 1))])
    return (T_inv @ homogeneos.T).T[:, :2]


def main():
    T_A = matriz_homogenea(*POSE_A)
    T_B = matriz_homogenea(*POSE_B)
    assert T_A.shape == (3, 3) and T_B.shape == (3, 3), "as matrizes devem ser 3x3"
    assert np.allclose(inversa_homogenea(T_B) @ T_B, np.eye(3), atol=1e-9), "inversa errada"

    mundo = scan_para_mundo(LEITURAS, POSE_A)
    assert mundo is not None and mundo.shape == (len(LEITURAS), 2)

    local = mundo_para_local(mundo, POSE_B)
    assert local is not None and local.shape == (len(LEITURAS), 2)

    xa, ya, ta = POSE_A
    xb, yb, tb = POSE_B

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))

    ax1.scatter(mundo[:, 0], mundo[:, 1], c="tab:red", s=16, label="mapa")
    ax1.plot(xa, ya, "b^", markersize=9, label="robo A")
    ax1.arrow(xa, ya, math.cos(math.radians(ta)), math.sin(math.radians(ta)),
              color="blue", head_width=0.15, length_includes_head=True)
    ax1.plot(xb, yb, "g^", markersize=9, label="robo B")
    ax1.arrow(xb, yb, math.cos(math.radians(tb)), math.sin(math.radians(tb)),
              color="green", head_width=0.15, length_includes_head=True)
    ax1.set_title("Mapa no mundo")
    ax1.set_xlabel("x (m)")
    ax1.set_ylabel("y (m)")
    ax1.axis("equal")
    ax1.grid(True, alpha=0.3)
    ax1.legend()

    ax2.scatter(local[:, 0], local[:, 1], c="tab:purple", s=16, label="mapa visto de B")
    ax2.plot(0, 0, "g^", markersize=9, label="robo B")
    ax2.arrow(0, 0, 1.0, 0.0, color="green", head_width=0.15, length_includes_head=True)
    ax2.set_title("Mapa no referencial do robo B")
    ax2.set_xlabel("x (m)")
    ax2.set_ylabel("y (m)")
    ax2.axis("equal")
    ax2.grid(True, alpha=0.3)
    ax2.legend()

    plt.tight_layout()
    plt.savefig("mapa_remap.png")
    plt.show()

    print("Pontos no mundo:", len(mundo))
    print("Centroide visto de B:", np.round(local.mean(axis=0), 3))
    print("MAPA OK")


if __name__ == "__main__":
    main()
