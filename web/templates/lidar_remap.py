"""Atividade: mapa do LiDAR visto de outra pose.

O robo A esta em POSE_A = (x, y, theta_graus) e faz a varredura LEITURAS,
com pares (angulo_graus, distancia_m) no seu referencial. O robo B, mais a
frente na rota, esta em POSE_B e precisa enxergar o mesmo mapa no seu proprio
referencial.

Complete as funcoes:
  - matriz_homogenea: pose -> matriz 3x3 (rotacao + translacao).
  - inversa_homogenea: inversa de uma transformacao rigida.
  - scan_para_mundo: leituras de A -> pontos no mundo.
  - mundo_para_local: pontos do mundo -> referencial de B.

Dicas:
  - A inversa de uma transformacao rigida 3x3 e [[R.T, -R.T @ t], [0, 0, 1]].
  - Primeiro use POSE_A para ir ao mundo; depois aplique a inversa de POSE_B.
  - Plote o mapa no mundo e a mesma nuvem no referencial de B para comparar.

O script imprime MAPA OK e salva mapa_remap.png.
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
    # TODO: monte [[cos, -sin, x], [sin, cos, y], [0, 0, 1]].
    raise NotImplementedError


def inversa_homogenea(T):
    """Inversa de uma transformacao rigida 3x3."""
    # TODO: use R = T[:2, :2] e t = T[:2, 2]; devolva [[R.T, -R.T @ t], [0, 0, 1]].
    raise NotImplementedError


def scan_para_mundo(leituras, pose):
    """Converte (angulo, distancia) do robo A em pontos (x, y) do mundo."""
    # TODO: leitura local (d*cos, d*sin) -> multiplicar pela matriz de pose.
    raise NotImplementedError


def mundo_para_local(pontos, pose):
    """Leva pontos do mundo para o referencial da pose informada."""
    # TODO: use a inversa da matriz homogenea da pose.
    raise NotImplementedError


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
