"""Activity: 2D transformation with a homogeneous matrix.

A robot is at POSE = (x, y, theta_degrees) inside the warehouse. The LiDAR
returns READINGS as (angle_degrees, distance_m) pairs in the robot frame.
Build the 3x3 homogeneous matrix and take every reading to the world,
plotting the map.

Hints:
  - The 3x3 matrix combines the rotation [[cos, -sin], [sin, cos]] with the
    translation (x, y) in the last column.
  - Each reading (angle, distance) becomes (d*cos(a), d*sin(a)) in the robot.
  - Multiply the matrix by the points (x, y, 1) and drop the third component.

The script prints TRANSFORMACAO 2D OK at the end.
"""

import math

import matplotlib.pyplot as plt
import numpy as np

POSE = (1.2, 1.0, 20.0)

READINGS = [
    (0, 1.46), (10, 1.00), (20, 1.04), (30, 1.24), (40, 1.60), (50, 2.34),
    (60, 5.08), (70, 5.00), (80, 5.08), (90, 3.51), (100, 2.40), (110, 1.87),
    (120, 1.57), (130, 1.39), (140, 1.28), (150, 1.22), (160, 1.20), (170, 1.22),
    (180, 1.28), (190, 1.39), (200, 1.56), (210, 1.31), (220, 1.15), (230, 1.06),
    (240, 1.02), (250, 1.00), (260, 1.02), (270, 1.06), (280, 1.15), (290, 1.31),
    (300, 1.56), (310, 2.00), (320, 2.92), (330, 5.76), (340, 6.80), (350, 6.90),
]


def homogeneous_matrix(x, y, theta_degrees):
    """3x3 matrix that rotates by theta and then translates to (x, y)."""
    # TODO: build a numpy 3x3 matrix. The last column holds (x, y, 1) and the
    # last row is [0, 0, 1]. Use math.radians to convert the angle.
    raise NotImplementedError


def readings_to_world(readings, pose):
    """Turn (angle, distance) in the robot into (x, y) points in the world."""
    # TODO: turn each reading into (d*cos(a), d*sin(a)), build a (N, 3)
    # matrix with 1 in the third column and multiply by the transpose of T.
    raise NotImplementedError


def main():
    x, y, theta = POSE
    T = homogeneous_matrix(x, y, theta)
    assert T is not None, "homogeneous_matrix returned None"
    assert T.shape == (3, 3), "the homogeneous matrix must be 3x3"
    assert np.allclose(T[2], [0.0, 0.0, 1.0]), "the last row must be [0, 0, 1]"
    # The robot origin (0, 0) must land exactly on the informed pose.
    assert np.allclose(T @ np.array([0.0, 0.0, 1.0]), [x, y, 1.0]), "wrong translation"

    pontos = readings_to_world(READINGS, POSE)
    assert pontos is not None, "readings_to_world returned None"
    assert pontos.shape == (len(READINGS), 2), "expected one (x, y) point per reading"

    locais = np.array([
        [d * math.cos(math.radians(a)), d * math.sin(math.radians(a))]
        for a, d in READINGS
    ])

    plt.figure(figsize=(7, 5))
    plt.scatter(locais[:, 0], locais[:, 1], c="tab:blue", s=18, label="reading in robot")
    plt.scatter(pontos[:, 0], pontos[:, 1], c="tab:red", s=18, label="map in world")
    plt.plot(x, y, "k^", markersize=10, label="robot pose")
    plt.arrow(x, y, math.cos(math.radians(theta)), math.sin(math.radians(theta)),
              color="green", head_width=0.15, length_includes_head=True)
    plt.axis("equal")
    plt.grid(True, alpha=0.3)
    plt.xlabel("x (m)")
    plt.ylabel("y (m)")
    plt.title("2D map from the LiDAR")
    plt.legend()
    plt.savefig("mapa_2d.png")
    plt.show()

    print("First point in the world:", np.round(pontos[0], 3))
    print("TRANSFORMACAO 2D OK")


if __name__ == "__main__":
    main()
