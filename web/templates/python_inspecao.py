"""A.26 · Missão de inspeção

Parta de (0,0), visite (3,0), (3,2) e (0,2). Execute 98% de cada deslocamento restante. Desconte 2 pontos de carga por metro real, sinalize temperaturas ≥ 50 °C e calcule o erro final."""

import numpy as np
import matplotlib.pyplot as plt

# TODO: uma linha [x, y] por motor, em metros.
rota = np.array([], dtype=float)
assert rota.shape == (3, 2), "rota.shape -> (3, 2)"
sensores = [38, 54, 49]


def mover(pos, alvo):
    """Retorne (nova posição, distância percorrida em metros)."""
    raise NotImplementedError  # TODO


def inspecionar(rota, sensores):
    pos = np.zeros(2)
    carga = 100.0
    diario = []
    for alvo, temp in zip(rota, sensores):
        # Chame mover e atualize pos, metros, carga, alerta (0/1) e erro.
        raise NotImplementedError  # TODO
        diario.append([*pos, metros, carga, temp, alerta, erro])
    return np.array(diario)


dados = inspecionar(rota, sensores)
print(dados)
assert np.array_equal(rota, [[3,0],[3,2],[0,2]])
assert np.allclose(dados[:, :2], [[2.94,0],[2.9988,1.96],[0.059976,1.9992]])
passos = np.diff(np.vstack(([0,0], dados[:, :2])), axis=0)
assert np.allclose(dados[:,2], np.linalg.norm(passos, axis=1))
assert np.allclose(dados[:,3], 100 - 2*np.cumsum(dados[:,2]))
assert np.array_equal(dados[:,5], [0,1,0])
assert inspecionar([[0,0]], [50])[0,5] == 1
assert np.allclose(dados[:,6], np.linalg.norm(rota - dados[:,:2], axis=1))
print(f"Δ = {dados[-1,6]:.4f} m")
np.savetxt("inspecao.csv", dados, delimiter=",", fmt="%.6f",
           header="x_m,y_m,d_m,carga_pct,temp_C,alerta,erro_m", comments="")
plt.plot(*np.vstack(([0,0], rota)).T, "--", label="Ref")
plt.plot(*np.vstack(([0,0], dados[:,:2])).T, "o-", label="Sensor")
plt.xlabel("x (m)")
plt.ylabel("y (m)")
plt.axis("equal")
plt.legend()
plt.show()
print("TUDO CERTO")
