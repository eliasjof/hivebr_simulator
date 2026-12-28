"""A.14 · How far?

Return the vector from robot to target and its Euclidean norm. Accept 2D and 3D lists."""

import numpy as np


def falta(origem, alvo):
    raise NotImplementedError  # TODO


for a, b, d, n in [([2, 1], [-1, 5], [-3, 4], 5), ([1, 1, 1], [2, 3, 3], [1, 2, 2], 3)]:
    v, r = falta(a, b)
    print(v, r)
    assert np.allclose(v, d) and np.isclose(r, n)
print("TUDO CERTO")
