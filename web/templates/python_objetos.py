"""A.21 · Dois carrinhos

Crie dois objetos Carrinho distintos, a e b. Mova a por 4 m e b por −2 m com o método mover."""

class Carrinho:
    def __init__(self):
        self.x = 0
        self.passos = []

    def mover(self, d):
        self.x += d
        self.passos.append(d)


raise NotImplementedError  # TODO
assert a is not b
print(a.x, b.x)
assert a.x == 4 and b.x == -2
assert a.passos == [4] and b.passos == [-2]
print("TUDO CERTO")
