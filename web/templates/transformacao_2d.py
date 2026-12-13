"""Atividade: transformacao 2D com matriz homogenea.

Um robo esta na pose POSE = (x, y, theta_graus) dentro do armazem. O LiDAR
devolve LEITURAS como pares (angulo_graus, distancia_m) no referencial do
robo. Monte a matriz homogenea 3x3 e leve cada leitura para o mundo,
plotando o mapa.

Dicas:
  - A matriz 3x3 combina a rotacao [[cos, -sin], [sin, cos]] com a
    translacao (x, y) na ultima coluna.
  - Cada leitura (angulo, distancia) vira (d*cos(a), d*sin(a)) no robo.
  - Multiplique a matriz pelos pontos (x, y, 1) e descarte a 3a componente.

O script imprime TRANSFORMACAO 2D OK no final.
"""

import math

import matplotlib.pyplot as plt
import numpy as np

POSE = (1.2, 1.0, 20.0)

LEITURAS = [
    (0, 1.46), (10, 1.00), (20, 1.04), (30, 1.24), (40, 1.60), (50, 2.34),
    (60, 5.08), (70, 5.00), (80, 5.08), (90, 3.51), (100, 2.40), (110, 1.87),
    (120, 1.57), (130, 1.39), (140, 1.28), (150, 1.22), (160, 1.20), (170, 1.22),
    (180, 1.28), (190, 1.39), (200, 1.56), (210, 1.31), (220, 1.15), (230, 1.06),
    (240, 1.02), (250, 1.00), (260, 1.02), (270, 1.06), (280, 1.15), (290, 1.31),
    (300, 1.56), (310, 2.00), (320, 2.92), (330, 5.76), (340, 6.80), (350, 6.90),
]


def matriz_homogenea(x, y, theta_graus):
    """Matriz 3x3 que gira em theta e depois translada para (x, y)."""
    # TODO: monte uma matriz numpy 3x3. A ultima coluna recebe (x, y, 1) e a
    # ultima linha e [0, 0, 1]. Use math.radians para converter o angulo.
    raise NotImplementedError


def leituras_para_mundo(leituras, pose):
    """Converte (angulo, distancia) do robo em pontos (x, y) do mundo."""
    # TODO: transforme cada leitura em (d*cos(a), d*sin(a)), monte uma matriz
    # (N, 3) com 1 na terceira coluna e multiplique pela transposta de T.
    raise NotImplementedError


def main():
    x, y, theta = POSE
    T = matriz_homogenea(x, y, theta)
    assert T is not None, "matriz_homogenea devolveu None"
    assert T.shape == (3, 3), "a matriz homogenea precisa ser 3x3"
    assert np.allclose(T[2], [0.0, 0.0, 1.0]), "a ultima linha deve ser [0, 0, 1]"
    # A origem do robo (0, 0) precisa cair exatamente na pose informada.
    assert np.allclose(T @ np.array([0.0, 0.0, 1.0]), [x, y, 1.0]), "translacao errada"

    pontos = leituras_para_mundo(LEITURAS, POSE)
    assert pontos is not None, "leituras_para_mundo devolveu None"
    assert pontos.shape == (len(LEITURAS), 2), "esperado um ponto (x, y) por leitura"

    locais = np.array([
        [d * math.cos(math.radians(a)), d * math.sin(math.radians(a))]
        for a, d in LEITURAS
    ])

    plt.figure(figsize=(7, 5))
    plt.scatter(locais[:, 0], locais[:, 1], c="tab:blue", s=18, label="leitura no robo")
    plt.scatter(pontos[:, 0], pontos[:, 1], c="tab:red", s=18, label="mapa no mundo")
    plt.plot(x, y, "k^", markersize=10, label="pose do robo")
    plt.arrow(x, y, math.cos(math.radians(theta)), math.sin(math.radians(theta)),
              color="green", head_width=0.15, length_includes_head=True)
    plt.axis("equal")
    plt.grid(True, alpha=0.3)
    plt.xlabel("x (m)")
    plt.ylabel("y (m)")
    plt.title("Mapa 2D a partir do LiDAR")
    plt.legend()
    plt.savefig("mapa_2d.png")
    plt.show()

    print("Primeiro ponto no mundo:", np.round(pontos[0], 3))
    print("TRANSFORMACAO 2D OK")


if __name__ == "__main__":
    main()
