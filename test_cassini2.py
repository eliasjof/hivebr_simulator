from dataclasses import dataclass
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import numpy as np


@dataclass
class OrientedCassiniOval:
    a: float
    k: float
    psi: float = 0.0
    center: tuple[float, float] = (0.0, 0.0)
    n_points: int = 360

    def __post_init__(self) -> None:
        self._validate_params()
        self._theta = np.linspace(0.0, 2.0 * np.pi, self.n_points, endpoint=False)
        self._cos_t = np.cos(self._theta)
        self._sin_t = np.sin(self._theta)
        two_theta = 2.0 * self._theta
        self._cos_2t = np.cos(two_theta)
        self._sin2_2t = np.sin(two_theta) ** 2
        self._update_constants()

    def _validate_params(self) -> None:
        if self.a <= 0.0:
            raise ValueError("O parâmetro 'a' deve ser maior que zero.")
        if self.k <= 0.0:
            raise ValueError("A razão 'k = b/a' deve ser maior que zero.")
        if self.n_points < 16:
            raise ValueError("O parâmetro 'n_points' deve ser no mínimo 16.")

    @property
    def b(self) -> float:
        return self.a * self.k

    def _update_constants(self) -> None:
        b_val = self.a * self.k
        self._a2 = self.a * self.a
        self._a4 = self._a2 * self._a2
        self._b2 = b_val * b_val
        self._b4 = self._b2 * self._b2
        self._cos_p = float(np.cos(self.psi))
        self._sin_p = float(np.sin(self.psi))
        self._cx = float(self.center[0])
        self._cy = float(self.center[1])

    def set_params(
        self,
        a: float | None = None,
        k: float | None = None,
        psi: float | None = None,
        center: tuple[float, float] | None = None,
    ) -> None:
        if a is not None:
            self.a = float(a)
        if k is not None:
            self.k = float(k)
        if psi is not None:
            self.psi = float(psi)
        if center is not None:
            self.center = (float(center[0]), float(center[1]))
        self._validate_params()
        self._update_constants()

    def to_local(self, world_points: np.ndarray) -> np.ndarray:
        pts = np.asarray(world_points, dtype=np.float64).reshape(-1, 2)
        dx = pts[:, 0] - self._cx
        dy = pts[:, 1] - self._cy
        lx = self._cos_p * dx + self._sin_p * dy
        ly = -self._sin_p * dx + self._cos_p * dy
        return np.column_stack((lx, ly))

    def to_world(self, local_points: np.ndarray) -> np.ndarray:
        pts = np.asarray(local_points, dtype=np.float64).reshape(-1, 2)
        if len(pts) == 0:
            return pts
        lx = pts[:, 0]
        ly = pts[:, 1]
        gx = self._cx + self._cos_p * lx - self._sin_p * ly
        gy = self._cy + self._sin_p * lx + self._cos_p * ly
        return np.column_stack((gx, gy))

    def _local_boundary_points(self) -> np.ndarray:
        disc = self._b4 - self._a4 * self._sin2_2t
        mask = disc >= 0.0

        cos_2t_v = self._cos_2t[mask]
        cos_t_v = self._cos_t[mask]
        sin_t_v = self._sin_t[mask]
        sqrt_disc = np.sqrt(np.maximum(disc[mask], 0.0))

        r2_plus = self._a2 * cos_2t_v + sqrt_disc
        v_plus = r2_plus >= 0.0
        r_plus = np.sqrt(np.maximum(r2_plus[v_plus], 0.0))
        pts = np.column_stack((r_plus * cos_t_v[v_plus], r_plus * sin_t_v[v_plus]))

        if self.k < 1.0:
            r2_minus = self._a2 * cos_2t_v - sqrt_disc
            v_minus = r2_minus >= 0.0
            r_minus = np.sqrt(np.maximum(r2_minus[v_minus], 0.0))
            pts_minus = np.column_stack((r_minus * cos_t_v[v_minus], r_minus * sin_t_v[v_minus]))
            pts = np.vstack((pts, pts_minus))

        return pts

    def continuous_loops_world(self) -> list[np.ndarray]:
        """
        Retorna uma lista de arrays (P, 2) fechados no sistema global para desenhar
        a oval com linha contínua (1 laço para k >= 1, 2 laços para k < 1).
        """
        local_pts = self._local_boundary_points()
        if len(local_pts) == 0:
            return []

        loops_local: list[np.ndarray] = []

        if self.k >= 1.0:
            ang = np.arctan2(local_pts[:, 1], local_pts[:, 0])
            order = np.argsort(ang)
            ordered = local_pts[order]
            closed = np.vstack((ordered, ordered[:1]))
            loops_local.append(closed)
        else:
            # Separa laço esquerdo (x_loc < 0, em torno de (-a, 0)) e direito (x_loc > 0, em torno de (+a, 0))
            left = local_pts[local_pts[:, 0] < 0.0]
            right = local_pts[local_pts[:, 0] > 0.0]

            for lobe, fx in ((left, -self.a), (right, self.a)):
                if len(lobe) >= 3:
                    ang = np.arctan2(lobe[:, 1], lobe[:, 0] - fx)
                    order = np.argsort(ang)
                    ordered = lobe[order]
                    closed = np.vstack((ordered, ordered[:1]))
                    loops_local.append(closed)

        return [self.to_world(lp) for lp in loops_local]

    def fast_collision_mask(self, points: np.ndarray, margin: float = 0.0) -> np.ndarray:
        """
        Teste rápido de colisão para pontos (K, 2) sem inflar os obstáculos.
        `margin` aplica uma folga focal conservadora opcional (m >= 0); com margin=0.0,
        testa diretamente a condição focal d1 * d2 <= b^2.
        """
        pts = np.asarray(points, dtype=np.float64).reshape(-1, 2)
        if len(pts) == 0:
            return np.empty(0, dtype=bool)

        loc = self.to_local(pts)
        lx = loc[:, 0]
        ly2 = loc[:, 1] * loc[:, 1]

        d1 = np.sqrt((lx + self.a) ** 2 + ly2)
        d2 = np.sqrt((lx - self.a) ** 2 + ly2)

        if margin <= 0.0:
            return (d1 * d2) <= self._b2

        # Condição conservadora: não é garantidamente livre se (d1 - m)*(d2 - m) <= b^2
        safe_d1 = np.maximum(d1 - margin, 0.0)
        safe_d2 = np.maximum(d2 - margin, 0.0)
        certain_free = (d1 >= margin) & (d2 >= margin) & ((safe_d1 * safe_d2) > self._b2)
        return ~certain_free


def plot_fast_collision_zones() -> None:
    scenarios = [
        {"title": "1 laço (a=1.2, k=1.25, margin=0.0)", "a": 1.2, "k": 1.25, "psi": np.deg2rad(15.0), "margin": 0.0},
        {"title": "2 laços (a=1.2, k=0.75, margin=0.0)", "a": 1.2, "k": 0.75, "psi": np.deg2rad(15.0), "margin": 0.0},
        {"title": "1 laço + folga focal (k=1.25, margin=0.25)", "a": 1.2, "k": 1.25, "psi": np.deg2rad(15.0), "margin": 0.25},
        {"title": "2 laços + folga focal (k=0.75, margin=0.25)", "a": 1.2, "k": 0.75, "psi": np.deg2rad(15.0), "margin": 0.25},
    ]

    grid_1d = np.linspace(-2.5, 2.5, 140)
    gx, gy = np.meshgrid(grid_1d, grid_1d)
    grid_pts = np.column_stack((gx.ravel(), gy.ravel()))

    fig, axes = plt.subplots(2, 2, figsize=(12, 11))
    axes = axes.ravel()

    for ax, sc in zip(axes, scenarios):
        oval = OrientedCassiniOval(a=sc["a"], k=sc["k"], psi=sc["psi"], n_points=400)
        hit_mask = oval.fast_collision_mask(grid_pts, margin=sc["margin"])
        zone_grid = hit_mask.astype(int).reshape(gx.shape)

        # 0 = Zona livre (fast collision = False) | 1 = Zona de colisão (fast collision = True)
        ax.contourf(
            gx,
            gy,
            zone_grid,
            levels=[-0.5, 0.5, 1.5],
            colors=["#e3f2fd", "#ffcdd2"],
            alpha=0.9,
        )

        # Desenha a oval em linha contínua
        for idx, loop in enumerate(oval.continuous_loops_world()):
            ax.plot(
                loop[:, 0],
                loop[:, 1],
                color="#0d47a1",
                linewidth=2.2,
                zorder=4,
                label="Oval de Cassini" if idx == 0 else None,
            )

        # Focos no sistema global
        foci_world = oval.to_world(np.array([[-oval.a, 0.0], [oval.a, 0.0]]))
        ax.scatter(foci_world[:, 0], foci_world[:, 1], color="#ef6c00", s=35, zorder=5, label="Focos")

        pct_col = 100.0 * np.mean(hit_mask)
        ax.set_title(f"{sc['title']}\nZona colisão: {pct_col:.1f}% | Zona livre: {100.0 - pct_col:.1f}%", fontsize=9.5)
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlabel("x")
        ax.set_ylabel("y")
        ax.grid(True, linestyle=":", alpha=0.4)

    legend_handles = [
        Patch(facecolor="#e3f2fd", edgecolor="#90caf9", label="Zona livre (sem colisão)"),
        Patch(facecolor="#ffcdd2", edgecolor="#ef9a9a", label="Zona de colisão (fast collision)"),
    ]
    axes[0].legend(handles=legend_handles, loc="upper right", fontsize=8)

    plt.tight_layout()
    plt.show()


if __name__ == "__main__":
    plot_fast_collision_zones()