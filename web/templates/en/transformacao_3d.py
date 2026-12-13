"""Activity: complete 3D homogeneous transformation.

A 3D sensor is at POSE = (x, y, z, roll, pitch, yaw), with the angles in
degrees, and detects POINTS in its own frame. Build the complete 4x4
homogeneous matrix and take the points to the world, plotting them in 3D.

Reminders:
  - Rz(yaw) @ Ry(pitch) @ Rx(roll) is the rotation; the translation (x, y, z)
    fills the fourth column of the 4x4 matrix.
  - Append a fourth coordinate 0 (direction) or 1 (point) before multiplying
    and drop it afterwards.
  - Order matters: rotate around the sensor and then translate the set.

The script prints TRANSFORMACAO 3D OK and saves mapa_3d.png.
"""

import math

import matplotlib.pyplot as plt
import numpy as np

POSE = (1.5, 0.5, 0.8, 10.0, -5.0, 30.0)

POINTS = [
    (1.0, 0.0, 0.0),
    (0.0, 1.0, 0.0),
    (0.0, 0.0, 1.0),
    (1.2, 0.4, 0.6),
    (-0.7, 0.9, 0.2),
    (0.5, -0.8, 1.1),
]


def rotation_x(angle_degrees):
    """3x3 rotation matrix around X."""
    # TODO: use math.cos and math.sin of math.radians(angle_degrees).
    raise NotImplementedError


def rotation_y(angle_degrees):
    """3x3 rotation matrix around Y."""
    # TODO: use math.cos and math.sin of math.radians(angle_degrees).
    raise NotImplementedError


def rotation_z(angle_degrees):
    """3x3 rotation matrix around Z."""
    # TODO: use math.cos and math.sin of math.radians(angle_degrees).
    raise NotImplementedError


def homogeneous_matrix_3d(x, y, z, roll, pitch, yaw):
    """4x4 matrix with Rz(yaw) @ Ry(pitch) @ Rx(roll) and translation."""
    # TODO: build R = Rz @ Ry @ Rx, place it in a 4x4 matrix and fill the
    # last column with (x, y, z, 1). The last row is [0, 0, 0, 1].
    raise NotImplementedError


def transform_points(points, T):
    """Apply T to an (N, 3) list of points and return (N, 3)."""
    # TODO: build (N, 4) with 1 in the fourth column, multiply by T.T and
    # drop the last column.
    raise NotImplementedError


def main():
    T = homogeneous_matrix_3d(*POSE)
    assert T is not None, "homogeneous_matrix_3d returned None"
    assert T.shape == (4, 4), "the 3D homogeneous matrix must be 4x4"
    assert np.allclose(T[3], [0.0, 0.0, 0.0, 1.0]), "the last row must be [0, 0, 0, 1]"
    assert np.allclose(T @ np.array([0.0, 0.0, 0.0, 1.0]), [*POSE[:3], 1.0]), "wrong translation"
    # The rotation block must stay orthogonal (no scale or shear).
    R = T[:3, :3]
    assert np.allclose(R @ R.T, np.eye(3), atol=1e-9), "the rotation is not orthogonal"

    mundo = transform_points(POINTS, T)
    assert mundo is not None, "transform_points returned None"
    assert mundo.shape == (len(POINTS), 3), "expected one 3D point per input"

    original = np.asarray(POINTS, dtype=float)
    fig = plt.figure(figsize=(8, 6))
    ax = fig.add_subplot(projection="3d")
    ax.scatter(original[:, 0], original[:, 1], original[:, 2], c="tab:blue", label="sensor")
    ax.scatter(mundo[:, 0], mundo[:, 1], mundo[:, 2], c="tab:red", label="world")
    ax.scatter(*POSE[:3], c="black", marker="^", s=60, label="pose")
    for a, b in zip(original, mundo):
        ax.plot([a[0], b[0]], [a[1], b[1]], [a[2], b[2]], color="gray", linewidth=0.6)
    ax.set_xlabel("x (m)")
    ax.set_ylabel("y (m)")
    ax.set_zlabel("z (m)")
    ax.set_title("3D homogeneous transformation")
    ax.legend()
    plt.savefig("mapa_3d.png")
    plt.show()

    print("First point in the world:", np.round(mundo[0], 3))
    print("TRANSFORMACAO 3D OK")


if __name__ == "__main__":
    main()
