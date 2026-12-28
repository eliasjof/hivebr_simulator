"""A.27 · DH test bench

Use assert to reject T with wrong 4×4 shape, invalid last row or improper rotation."""

import numpy as np


def verificar(T):
    raise NotImplementedError  # TODO


T = np.array([[0,-1,0,2], [1,0,0,3], [0,0,1,-1], [0,0,0,1]])
verificar(T)
verificar(np.eye(4))
for ruim in [np.eye(3), np.diag([1,1,1,0]), np.diag([-1,1,1,1]), np.diag([2,.5,1,1])]:
    try:
        verificar(ruim)
    except AssertionError:
        continue
    raise AssertionError(ruim)
print("TUDO CERTO")
