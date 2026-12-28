"""A.26 · Uma fórmula, várias rodas

Substitua os cálculos repetidos por percurso(raio_m, voltas). Use a função para as duas rodas e aceite voltas negativas."""

import math


# TODO: Defina percurso e use-a nas duas linhas.
esquerda = 2 * math.pi * 0.05 * 3
direita = 2 * math.pi * 0.06 * 2
print(esquerda, direita)
assert math.isclose(esquerda, 0.3 * math.pi)
assert math.isclose(direita, 0.24 * math.pi)
assert math.isclose(percurso(0.2, -2), -0.8 * math.pi)
assert percurso(0.12, 0) == 0
print("TUDO CERTO")
