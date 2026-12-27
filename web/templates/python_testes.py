"""A.25 · Bancada de testes DH

Use assert para rejeitar T com dimensão diferente de 4×4, última linha inválida ou bloco de rotação impróprio."""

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
