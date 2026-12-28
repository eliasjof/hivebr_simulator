"""A.5 · Alerta de bateria

Devolva PARAR até 10% inclusive, VOLTAR até 25% inclusive e SEGUIR acima disso."""

def acao(carga):
    raise NotImplementedError  # TODO


for c, esperado in [(0,"PARAR"), (10,"PARAR"), (11,"VOLTAR"), (25,"VOLTAR"), (26,"SEGUIR")]:
    print(c, acao(c))
    assert acao(c) == esperado, (c, esperado)
print("TUDO CERTO")
