"""Dois robôs, dois históricos

Inicialize cada robô em zero com histórico vazio. Registre a posição após cada movimento e defina o limite comum de 3 m por comando.
Defina limite_m na classe. Crie self.x_m e self.historico dentro de __init__.
Some delta_m a self.x_m e use append para registrar a nova posição.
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
