"""Solucao do professor - transformacao 3D homogenea (nivel 5).

Atividade `transformacao-3d`. Monta a matriz 4x4 completa
(Rz(yaw) @ Ry(pitch) @ Rx(roll) + translacao) e leva pontos 3D ao mundo.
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
    a = math.radians(angulo_graus)
    c, s = math.cos(a), math.sin(a)
    return np.array([
        [1.0, 0.0, 0.0],
        [0.0, c, -s],
        [0.0, s, c],
    ])


def rotacao_y(angulo_graus):
    """Matriz 3x3 de rotacao em torno de Y."""
    a = math.radians(angulo_graus)
    c, s = math.cos(a), math.sin(a)
    return np.array([
        [c, 0.0, s],
        [0.0, 1.0, 0.0],
        [-s, 0.0, c],
    ])


def rotacao_z(angulo_graus):
    """Matriz 3x3 de rotacao em torno de Z."""
    a = math.radians(angulo_graus)
    c, s = math.cos(a), math.sin(a)
    return np.array([
        [c, -s, 0.0],
        [s, c, 0.0],
        [0.0, 0.0, 1.0],
    ])


def matriz_homogenea_3d(x, y, z, roll, pitch, yaw):
    """Matriz 4x4 com Rz(yaw) @ Ry(pitch) @ Rx(roll) e translacao."""
    R = rotacao_z(yaw) @ rotacao_y(pitch) @ rotacao_x(roll)
    T = np.eye(4)
    T[:3, :3] = R
    T[:3, 3] = [x, y, z]
    return T


def transformar_pontos(pontos, T):
    """Aplica T a uma lista (N, 3) de pontos e devolve (N, 3)."""
    arr = np.asarray(pontos, dtype=float)
    homogeneos = np.hstack([arr, np.ones((len(arr), 1))])
    return (T @ homogeneos.T).T[:, :3]


def main():
    T = matriz_homogenea_3d(*POSE)
    assert T is not None, "matriz_homogenea_3d devolveu None"
    assert T.shape == (4, 4), "a matriz homogenea 3D precisa ser 4x4"
    assert np.allclose(T[3], [0.0, 0.0, 0.0, 1.0]), "a ultima linha deve ser [0, 0, 0, 1]"
    assert np.allclose(T @ np.array([0.0, 0.0, 0.0, 1.0]), [*POSE[:3], 1.0]), "translacao errada"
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
