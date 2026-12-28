"""A.22 · Who owns the limit?

Keep global limite at 8. Set class default to 5, override only a to 3 and return twice each motor limit in teste."""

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
