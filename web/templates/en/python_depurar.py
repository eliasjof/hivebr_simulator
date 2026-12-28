"""A.11 · Debugging workshop

Fix the reversed division and return None for zero or negative intervals. Use metres and seconds."""

# TODO: Fix the speed calculation.
def velocidade(metros, segundos):
    return segundos / metros


for d, t, v in [(6, 2, 3), (0, 2, 0), (5, 0, None), (5, -1, None)]:
    print(d, t, velocidade(d, t))
    assert velocidade(d, t) == v, (d, t, v)
print("TUDO CERTO")
