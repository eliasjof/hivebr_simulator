"""Activity: LiDAR map seen from another pose.

Robot A is at POSE_A = (x, y, theta_degrees) and takes the READINGS scan,
with (angle_degrees, distance_m) pairs in its own frame. Robot B, farther
ahead on the route, is at POSE_B and must see the same map in its own frame.

Complete the functions:
  - homogeneous_matrix: pose -> 3x3 matrix (rotation + translation).
  - homogeneous_inverse: inverse of a rigid transformation.
  - scan_to_world: readings from A -> points in the world.
  - world_to_local: world points -> robot B frame.

Hints:
  - The inverse of a rigid 3x3 transformation is [[R.T, -R.T @ t], [0, 0, 1]].
  - First use POSE_A to go to the world; then apply the inverse of POSE_B.
  - Plot the map in the world and the same cloud in B's frame to compare.

The script prints MAPA OK and saves mapa_remap.png.
"""

import math

import matplotlib.pyplot as plt
import numpy as np

POSE_A = (1.2, 1.0, 20.0)
POSE_B = (4.0, 3.0, -35.0)

READINGS = [
    (0, 1.46), (10, 1.00), (20, 1.04), (30, 1.24), (40, 1.60), (50, 2.34),
    (60, 5.08), (70, 5.00), (80, 5.08), (90, 3.51), (100, 2.40), (110, 1.87),
    (120, 1.57), (130, 1.39), (140, 1.28), (150, 1.22), (160, 1.20), (170, 1.22),
    (180, 1.28), (190, 1.39), (200, 1.56), (210, 1.31), (220, 1.15), (230, 1.06),
    (240, 1.02), (250, 1.00), (260, 1.02), (270, 1.06), (280, 1.15), (290, 1.31),
    (300, 1.56), (310, 2.00), (320, 2.92), (330, 5.76), (340, 6.80), (350, 6.90),
]


def homogeneous_matrix(x, y, theta_degrees):
    """3x3 matrix rotating by theta followed by the translation (x, y)."""
    # TODO: build [[cos, -sin, x], [sin, cos, y], [0, 0, 1]].
    raise NotImplementedError


def homogeneous_inverse(T):
    """Inverse of a rigid 3x3 transformation."""
    # TODO: use R = T[:2, :2] and t = T[:2, 2]; return [[R.T, -R.T @ t], [0, 0, 1]].
    raise NotImplementedError


def scan_to_world(readings, pose):
    """Turn (angle, distance) from robot A into (x, y) points in the world."""
    # TODO: local reading (d*cos, d*sin) -> multiply by the pose matrix.
    raise NotImplementedError


def world_to_local(points, pose):
    """Take world points into the frame of the informed pose."""
    # TODO: use the inverse of the homogeneous matrix of the pose.
    raise NotImplementedError


def main():
    T_A = homogeneous_matrix(*POSE_A)
    T_B = homogeneous_matrix(*POSE_B)
    assert T_A.shape == (3, 3) and T_B.shape == (3, 3), "the matrices must be 3x3"
    assert np.allclose(homogeneous_inverse(T_B) @ T_B, np.eye(3), atol=1e-9), "wrong inverse"

    mundo = scan_to_world(READINGS, POSE_A)
    assert mundo is not None and mundo.shape == (len(READINGS), 2)

    local = world_to_local(mundo, POSE_B)
    assert local is not None and local.shape == (len(READINGS), 2)

    xa, ya, ta = POSE_A
    xb, yb, tb = POSE_B

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))

    ax1.scatter(mundo[:, 0], mundo[:, 1], c="tab:red", s=16, label="map")
    ax1.plot(xa, ya, "b^", markersize=9, label="robot A")
    ax1.arrow(xa, ya, math.cos(math.radians(ta)), math.sin(math.radians(ta)),
              color="blue", head_width=0.15, length_includes_head=True)
    ax1.plot(xb, yb, "g^", markersize=9, label="robot B")
    ax1.arrow(xb, yb, math.cos(math.radians(tb)), math.sin(math.radians(tb)),
              color="green", head_width=0.15, length_includes_head=True)
    ax1.set_title("Map in the world")
    ax1.set_xlabel("x (m)")
    ax1.set_ylabel("y (m)")
    ax1.axis("equal")
    ax1.grid(True, alpha=0.3)
    ax1.legend()

    ax2.scatter(local[:, 0], local[:, 1], c="tab:purple", s=16, label="map seen from B")
    ax2.plot(0, 0, "g^", markersize=9, label="robot B")
    ax2.arrow(0, 0, 1.0, 0.0, color="green", head_width=0.15, length_includes_head=True)
    ax2.set_title("Map in robot B frame")
    ax2.set_xlabel("x (m)")
    ax2.set_ylabel("y (m)")
    ax2.axis("equal")
    ax2.grid(True, alpha=0.3)
    ax2.legend()

    plt.tight_layout()
    plt.savefig("mapa_remap.png")
    plt.show()

    print("Points in the world:", len(mundo))
    print("Centroid seen from B:", np.round(local.mean(axis=0), 3))
    print("MAPA OK")


if __name__ == "__main__":
    main()
