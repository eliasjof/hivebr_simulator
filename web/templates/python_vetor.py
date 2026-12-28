"""A.12 · Posição em coluna

Converta as coordenadas em coluna NumPy de dimensão (3, 1). Devolva também a versão unidimensional."""

import numpy as np


def representar(xyz):
    raise NotImplementedError  # TODO


for xyz in [(2, -1, 4), (0, 3, 8)]:
    p, v = representar(xyz)
    print(p, v)
    assert p.shape == (3, 1) and v.shape == (3,)
    assert np.array_equal(p[:, 0], xyz) and np.array_equal(v, xyz)
print("TUDO CERTO")
