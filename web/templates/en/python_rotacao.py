"""A.14 · Rotation or reflection?

Decide whether a 2D or 3D square matrix is a proper rotation. Reject reflections and scaling."""

import numpy as np


def rotacao(R):
    raise NotImplementedError  # TODO


for R, ok in [(np.array([[0,-1],[1,0]]), True), (np.eye(3), True),
              (np.diag([-1,1]), False), (np.diag([2,0.5]), False)]:
    print(R, rotacao(R))
    assert rotacao(R) == ok, R
print("TUDO CERTO")
