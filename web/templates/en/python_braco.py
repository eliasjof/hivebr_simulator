"""A.22 · Two-joint arm

Create independent joints j1 and j2 for each arm. Apply increments in degrees and return both accumulated angles."""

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
