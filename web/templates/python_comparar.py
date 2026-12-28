"""A.20 · Duas trajetórias

Calcule o erro em metros de cada par de pontos. Desenhe no mesmo eixo a referência e depois a medição com legendas distintas."""

import numpy as np
import matplotlib.pyplot as plt

ref = np.array([[0,0], [1,0], [1,1], [2,1]])
med = np.array([[0,0], [1,0.1], [1.3,1.4], [2,1.2]])
fig, ax = plt.subplots()
raise NotImplementedError  # TODO
ax.set(xlabel="x (m)", ylabel="y (m)", aspect="equal")
print(erros)
assert np.allclose(erros, [0, 0.1, 0.5, 0.2])
assert len(ax.lines) == 2 and ax.get_legend() is not None
assert len(set(ax.get_legend_handles_labels()[1])) == 2
for linha, pontos in zip(ax.lines, [ref, med]):
    assert np.allclose(linha.get_xydata(), pontos)
plt.show()
print("TUDO CERTO")
