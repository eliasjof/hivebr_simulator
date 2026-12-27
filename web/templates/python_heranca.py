"""Inspeção por herança

Herde de Robo. Inicialize a lista leituras, registre pares (posição, temperatura) e acrescente o total ao estado, como em Lua em 2 m | n=0.
Chame super().__init__(nome, x_m) antes de criar self.leituras. Use o método mover herdado.
Use append((self.x_m, temperatura)) e acrescente a contagem com len ao texto de super().estado().
"""

class Robo:
    def __init__(self, nome, x_m=0):
        self.nome = nome
        self.x_m = x_m

    def mover(self, delta_m):
        self.x_m += delta_m

    def estado(self):
        return f"{self.nome} em {self.x_m} m"


class Inspetor(Robo):
    def __init__(self, nome, x_m=0):
        # TODO
        raise NotImplementedError

    def medir(self, temperatura):
        # TODO
        raise NotImplementedError

    def estado(self):
        # TODO
        raise NotImplementedError


assert issubclass(Inspetor, Robo)
a, b = Inspetor("Lua", 2), Inspetor("Sol")
assert a.estado() == "Lua em 2 m | n=0", a.estado()
a.medir(21)
a.mover(3)
a.medir(24)
print(a.estado(), a.leituras)
assert a.leituras == [(2, 21), (5, 24)], "Lua → [(2, 21), (5, 24)]"
assert b.leituras == [], "Sol → []"
b.mover(-1)
b.medir(19)
assert b.leituras == [(-1, 19)]
assert b.estado() == "Sol em -1 m | n=1", b.estado()
assert a.estado() == "Lua em 5 m | n=2", a.estado()
print("TUDO CERTO")
