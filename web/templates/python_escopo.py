"""A.22 · Quem guarda o limite?

Mantenha o global limite em 8. Defina o padrão da classe como 5, ajuste apenas a para 3 e retorne o dobro do limite de cada motor em teste."""

limite = 8


class Motor:
    limite = 0  # TODO

    def teste(self):
        raise NotImplementedError  # TODO


a, b = Motor(), Motor()
raise NotImplementedError  # TODO
assert limite == 8 and Motor.limite == 5
assert a.teste() == 6 and b.teste() == 10
Motor.limite = 7
print(a.teste(), b.teste())
assert a.teste() == 6 and b.teste() == 14 and limite == 8
print("TUDO CERTO")
