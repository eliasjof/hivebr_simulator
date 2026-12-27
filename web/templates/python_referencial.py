"""A.11 · Monte o referencial

Monte uma matriz homogênea 3×3 sem rotação com deslocamento (x,y)."""

import numpy as np


def montar(x, y):
    raise NotImplementedError  # TODO


for x, y in [(1.5, -2), (0, 0)]:
    T = montar(x, y)
    print(T)
    assert T.shape == (3, 3)
    assert np.allclose(T, [[1, 0, x], [0, 1, y], [0, 0, 1]])
print("TUDO CERTO")
