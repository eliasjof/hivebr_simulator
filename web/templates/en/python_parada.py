"""A.4 · Proximity brake

Count readings up to and including the first distance at or below 0.4 m. Ignore later readings."""

def contar(distancias):
    n = 0
    raise NotImplementedError  # TODO
    return n


for dados, total in [([1, 0.4, 0.2], 2), ([0.3, 1], 1), ([], 0), ([1, 2], 2)]:
    print(dados, contar(dados))
    assert contar(dados) == total, dados
print("TUDO CERTO")
