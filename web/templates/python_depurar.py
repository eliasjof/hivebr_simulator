"""A.11 · Oficina de depuração

Corrija a divisão invertida e retorne None para intervalos nulos ou negativos. Distância em m, tempo em s."""

# TODO: Corrija o cálculo de velocidade.
def velocidade(metros, segundos):
    return segundos / metros


for d, t, v in [(6, 2, 3), (0, 2, 0), (5, 0, None), (5, -1, None)]:
    print(d, t, velocidade(d, t))
    assert velocidade(d, t) == v, (d, t, v)
print("TUDO CERTO")
