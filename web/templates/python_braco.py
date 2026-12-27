"""A.22 · Braço de duas juntas

Crie duas juntas independentes por braço, j1 e j2. Aplique incrementos em graus e retorne os dois ângulos acumulados."""

class Junta:
    def __init__(self):
        self.angulo = 0

    def girar(self, delta):
        self.angulo += delta


class Braco:
    def __init__(self):
        raise NotImplementedError  # TODO

    def mover(self, d1, d2):
        raise NotImplementedError  # TODO


a, b = Braco(), Braco()
assert a.j1 is not a.j2
assert a.mover(40, -15) == (40, -15)
assert a.mover(-10, 5) == (30, -10)
assert b.mover(0, 0) == (0, 0)
print(a.j1.angulo, a.j2.angulo)
print("TUDO CERTO")
