"""A.3 · Battery alert

Return PARAR up to 10% inclusive, VOLTAR up to 25% inclusive and SEGUIR above that."""

def acao(carga):
    raise NotImplementedError  # TODO


for c, esperado in [(0,"PARAR"), (10,"PARAR"), (11,"VOLTAR"), (25,"VOLTAR"), (26,"SEGUIR")]:
    print(c, acao(c))
    assert acao(c) == esperado, (c, esperado)
print("TUDO CERTO")
