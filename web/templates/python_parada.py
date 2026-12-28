"""A.6 · Freio por proximidade

Conte as leituras até encontrar distância menor ou igual a 0,4 m. Inclua a leitura de parada e ignore as seguintes."""

def contar(distancias):
    n = 0
    raise NotImplementedError  # TODO
    return n


for dados, total in [([1, 0.4, 0.2], 2), ([0.3, 1], 1), ([], 0), ([1, 2], 2)]:
    print(dados, contar(dados))
    assert contar(dados) == total, dados
print("TUDO CERTO")
