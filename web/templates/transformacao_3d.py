"""Atividade: transformacao 3D homogenea completa.

Um sensor 3D esta na pose POSE = (x, y, z, roll, pitch, yaw), com os angulos
em graus, e detecta PONTOS no seu referencial. Monte a matriz homogenea 4x4
completa e leve os pontos para o mundo, plotando o resultado em 3D.

Lembretes:
  - Rz(yaw) @ Ry(pitch) @ Rx(roll) e a rotacao; a translacao (x, y, z)
    ocupa a quarta coluna da matriz 4x4.
  - Acrescente uma quarta coordenada 0 (direcao) ou 1 (ponto) antes de
    multiplicar e descarte-a depois.
  - A ordem importa: gire em torno do sensor e depois translade o conjunto.

O script imprime TRANSFORMACAO 3D OK e salva mapa_3d.png.
"""

import math

import matplotlib.pyplot as plt
import numpy as np

POSE = (1.5, 0.5, 0.8, 10.0, -5.0, 30.0)

PONTOS = [
    (1.0, 0.0, 0.0),
    (0.0, 1.0, 0.0),
    (0.0, 0.0, 1.0),
    (1.2, 0.4, 0.6),
    (-0.7, 0.9, 0.2),
    (0.5, -0.8, 1.1),
]


def rotacao_x(angulo_graus):
    """Matriz 3x3 de rotacao em torno de X."""
    # TODO: use math.cos e math.sin de math.radians(angulo_graus).
    raise NotImplementedError


def rotacao_y(angulo_graus):
    """Matriz 3x3 de rotacao em torno de Y."""
    # TODO: use math.cos e math.sin de math.radians(angulo_graus).
    raise NotImplementedError


def rotacao_z(angulo_graus):
    """Matriz 3x3 de rotacao em torno de Z."""
    # TODO: use math.cos e math.sin de math.radians(angulo_graus).
    raise NotImplementedError


def matriz_homogenea_3d(x, y, z, roll, pitch, yaw):
    """Matriz 4x4 com Rz(yaw) @ Ry(pitch) @ Rx(roll) e translacao."""
    # TODO: monte R = Rz @ Ry @ Rx, coloque em uma matriz 4x4 e preencha a
    # ultima coluna com (x, y, z, 1). A ultima linha e [0, 0, 0, 1].
    raise NotImplementedError


def transformar_pontos(pontos, T):
    """Aplica T a uma lista (N, 3) de pontos e devolve (N, 3)."""
    # TODO: monte (N, 4) com 1 na quarta coluna, multiplique por T.T e
    # descarte a ultima coluna.
    raise NotImplementedError


def main():
    T = matriz_homogenea_3d(*POSE)
    assert T is not None, "matriz_homogenea_3d devolveu None"
    assert T.shape == (4, 4), "a matriz homogenea 3D precisa ser 4x4"
    assert np.allclose(T[3], [0.0, 0.0, 0.0, 1.0]), "a ultima linha deve ser [0, 0, 0, 1]"
    assert np.allclose(T @ np.array([0.0, 0.0, 0.0, 1.0]), [*POSE[:3], 1.0]), "translacao errada"
    # A parte de rotacao precisa continuar ortogonal (sem escala ou cisalhamento).
    R = T[:3, :3]
    assert np.allclose(R @ R.T, np.eye(3), atol=1e-9), "a rotacao nao e ortogonal"

    mundo = transformar_pontos(PONTOS, T)
    assert mundo is not None, "transformar_pontos devolveu None"
    assert mundo.shape == (len(PONTOS), 3), "esperado um ponto 3D por entrada"

    original = np.asarray(PONTOS, dtype=float)
    fig = plt.figure(figsize=(8, 6))
    ax = fig.add_subplot(projection="3d")
    ax.scatter(original[:, 0], original[:, 1], original[:, 2], c="tab:blue", label="sensor")
    ax.scatter(mundo[:, 0], mundo[:, 1], mundo[:, 2], c="tab:red", label="mundo")
    ax.scatter(*POSE[:3], c="black", marker="^", s=60, label="pose")
    for a, b in zip(original, mundo):
        ax.plot([a[0], b[0]], [a[1], b[1]], [a[2], b[2]], color="gray", linewidth=0.6)
    ax.set_xlabel("x (m)")
    ax.set_ylabel("y (m)")
    ax.set_zlabel("z (m)")
    ax.set_title("Transformacao 3D homogenea")
    ax.legend()
    plt.savefig("mapa_3d.png")
    plt.show()

    print("Primeiro ponto no mundo:", np.round(mundo[0], 3))
    print("TRANSFORMACAO 3D OK")


if __name__ == "__main__":
    main()
