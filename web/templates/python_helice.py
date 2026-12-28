"""A.19 · Subida helicoidal

Trace em 3D x=2 cos(t), y=2 sin(t), z=t/π para duas voltas. Identifique os eixos em metros."""

import numpy as np
import matplotlib.pyplot as plt

t = np.linspace(0, 4 * np.pi, 121)
ax = plt.figure().add_subplot(projection="3d")
raise NotImplementedError  # TODO
assert ax.lines and ax.get_xlabel() and ax.get_ylabel() and ax.get_zlabel()
x, y, z = ax.lines[0].get_data_3d()
assert np.allclose(x, 2*np.cos(t)) and np.allclose(y, 2*np.sin(t))
assert np.allclose(z, t/np.pi)
plt.show()
print("TUDO CERTO")
