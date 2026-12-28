"""A.21 · Two carts

Create two distinct Carrinho objects a and b. Use mover to move a by 4 m and b by −2 m."""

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
