"""A.5 · From track to encoder

Return the distance between two (x,y) points and convert degrees to radians, including negative angles."""

import math


def distancia(a, b):
    raise NotImplementedError  # TODO


def radianos(graus):
    raise NotImplementedError  # TODO


assert distancia((2, 1), (-1, 5)) == 5
assert distancia((2, 2), (2, 2)) == 0
assert math.isclose(radianos(-90), -math.pi / 2)
assert math.isclose(radianos(30), math.pi / 6)
print(distancia((0, 0), (1, 1)), radianos(45))
print("TUDO CERTO")
