"""A.11 · Build a frame

Build a 3×3 homogeneous matrix with translation (x,y) and no rotation."""

import numpy as np


def montar(x, y):
    raise NotImplementedError  # TODO


for x, y in [(1.5, -2), (0, 0)]:
    T = montar(x, y)
    print(T)
    assert T.shape == (3, 3)
    assert np.allclose(T, [[1, 0, x], [0, 1, y], [0, 0, 1]])
print("TUDO CERTO")
