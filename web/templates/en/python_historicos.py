"""Two robots, two histories

Start each robot at zero with an empty history. Record its position after each move and set a shared limit of 3 m per command.
Define limite_m on the class. Create self.x_m and self.historico in __init__.
Add delta_m to self.x_m and append the new position.
"""

class Robo:
    limite_m = 0  # TODO

    def __init__(self, nome):
        self.nome = nome
        # TODO
        raise NotImplementedError

    def mover(self, delta_m):
        if abs(delta_m) > self.limite_m:
            return
        # TODO
        raise NotImplementedError


a, b = Robo("Alfa"), Robo("Beta")
assert Robo.limite_m == 3, "Robo.limite_m"
assert a.x_m == b.x_m == 0, "x_m"
assert a.historico == [] and b.historico == [], "historico"
assert a.historico is not b.historico, "a.historico is b.historico"
a.mover(3)
a.mover(-1)
print(a.nome, a.historico, b.nome, b.historico)
assert a.x_m == 2 and a.historico == [3, 2], "Alfa → [3, 2]"
assert b.x_m == 0 and b.historico == [], "Beta → []"
Robo.limite_m = 1
assert a.limite_m == b.limite_m == 1, "Robo.limite_m → 1"
b.mover(2)
b.mover(-1)
assert b.historico == [-1] and a.x_m == 2, "Beta → [-1]"
print("TUDO CERTO")
