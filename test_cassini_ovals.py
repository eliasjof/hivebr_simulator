from dataclasses import dataclass
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle
import numpy as np
from scipy.optimize import differential_evolution


@dataclass
class OrientedCassiniOval:
    """
    Oval de Cassini parametrizada por:
      - a: meia distância focal (focos locais em (-a, 0) e (+a, 0)), a > 0
      - k: razão b / a, com b = k * a, k > 0 (k > 1: 1 laço; k == 1: lemniscata; k < 1: 2 laços)
      - psi: orientação em radianos no plano global
      - center: centro (cx, cy) no plano global
    """

    a: float
    k: float
    psi: float = 0.0
    center: tuple[float, float] = (0.0, 0.0)
    n_points: int = 200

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
        if self.n_points < 8:
            raise ValueError("O parâmetro 'n_points' deve ser no mínimo 8.")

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

    def boundary_points(self) -> np.ndarray:
        local_pts = self._local_boundary_points()
        if len(local_pts) == 0:
            return local_pts

        lx = local_pts[:, 0]
        ly = local_pts[:, 1]
        gx = self._cx + self._cos_p * lx - self._sin_p * ly
        gy = self._cy + self._sin_p * lx + self._cos_p * ly
        return np.column_stack((gx, gy))

    def to_local(self, world_points: np.ndarray) -> np.ndarray:
        pts = np.asarray(world_points, dtype=np.float64).reshape(-1, 2)
        dx = pts[:, 0] - self._cx
        dy = pts[:, 1] - self._cy
        lx = self._cos_p * dx + self._sin_p * dy
        ly = -self._sin_p * dx + self._cos_p * dy
        return np.column_stack((lx, ly))

    def _local_bounding_box(self) -> tuple[float, float, float, float]:
        x_max = float(np.sqrt(self._a2 + self._b2))
        x_min = -x_max
        if self.k > 1.0:
            y_max = float(np.sqrt(max(self._b2 - self._a2, 0.0)))
        elif np.isclose(self.k, 1.0):
            y_max = float(0.5 * self.a)
        else:
            local_pts = self._local_boundary_points()
            y_max = float(np.max(np.abs(local_pts[:, 1]))) if len(local_pts) > 0 else 0.0
        return (x_min, x_max, -y_max, y_max)

    def bounding_box(self) -> tuple[float, float, float, float]:
        lx_min, lx_max, ly_min, ly_max = self._local_bounding_box()
        mx = 0.5 * (lx_min + lx_max)
        my = 0.5 * (ly_min + ly_max)
        hx = 0.5 * (lx_max - lx_min)
        hy = 0.5 * (ly_max - ly_min)

        ac = abs(self._cos_p)
        as_ = abs(self._sin_p)

        wx_c = self._cx + self._cos_p * mx - self._sin_p * my
        wy_c = self._cy + self._sin_p * mx + self._cos_p * my
        whx = ac * hx + as_ * hy
        why = as_ * hx + ac * hy
        return (wx_c - whx, wx_c + whx, wy_c - why, wy_c + why)

    def implicit_residual(self, world_points: np.ndarray) -> np.ndarray:
        pts = np.asarray(world_points, dtype=np.float64)
        if pts.size == 0:
            return np.empty(0, dtype=np.float64)
        loc = self.to_local(pts)
        lx = loc[:, 0]
        ly2 = loc[:, 1] * loc[:, 1]
        d1 = np.sqrt((lx + self.a) ** 2 + ly2)
        d2 = np.sqrt((lx - self.a) ** 2 + ly2)
        return d1 * d2 - self._b2

    def collides_with_points(self, points: np.ndarray, tol: float = 0.0) -> bool:
        pts = np.asarray(points, dtype=np.float64)
        if pts.size == 0:
            return False
        pts = pts.reshape(-1, 2)

        x_min, x_max, y_min, y_max = self.bounding_box()
        in_box = (
            (pts[:, 0] >= x_min - tol)
            & (pts[:, 0] <= x_max + tol)
            & (pts[:, 1] >= y_min - tol)
            & (pts[:, 1] <= y_max + tol)
        )
        if not np.any(in_box):
            return False

        return bool(np.any(self.implicit_residual(pts[in_box]) <= tol))

    def collides_with_circles(self, circles: np.ndarray) -> bool:
        circ = np.asarray(circles, dtype=np.float64)
        if circ.size == 0:
            return False
        circ = circ.reshape(-1, 3)

        cx = circ[:, 0]
        cy = circ[:, 1]
        rad = circ[:, 2]

        x_min, x_max, y_min, y_max = self.bounding_box()
        active = (
            (cx + rad >= x_min)
            & (cx - rad <= x_max)
            & (cy + rad >= y_min)
            & (cy - rad <= y_max)
        )
        if not np.any(active):
            return False

        cx_a = cx[active]
        cy_a = cy[active]
        rad2_a = rad[active] ** 2

        centers = np.column_stack((cx_a, cy_a))
        if np.any(self.implicit_residual(centers) <= 0.0):
            return True

        pts = self.boundary_points()
        if len(pts) == 0:
            return False

        dx = pts[:, 0:1] - cx_a[None, :]
        dy = pts[:, 1:2] - cy_a[None, :]
        return bool(np.any(dx * dx + dy * dy <= rad2_a[None, :]))

    def plot(
        self,
        points: np.ndarray | None = None,
        circles: np.ndarray | None = None,
        show_foci: bool = True,
        show_bbox: bool = False,
        ax: plt.Axes | None = None,
        title: str | None = None,
    ) -> plt.Axes:
        if ax is None:
            _, ax = plt.subplots(figsize=(6.5, 6.5))

        pts = self.boundary_points()
        if len(pts) > 0:
            ax.scatter(
                pts[:, 0],
                pts[:, 1],
                s=10,
                color="#1f77b4",
                label=f"Oval (a={self.a:.2f}, k={self.k:.2f}, b={self.b:.2f}, psi={np.rad2deg(self.psi):.1f}°)",
            )

        ax.scatter([self._cx], [self._cy], color="#111111", marker="+", s=70, zorder=4, label="Centro")

        if show_foci:
            local_foci = np.array([[-self.a, 0.0], [self.a, 0.0]])
            fx = self._cx + self._cos_p * local_foci[:, 0] - self._sin_p * local_foci[:, 1]
            fy = self._cy + self._sin_p * local_foci[:, 0] + self._cos_p * local_foci[:, 1]
            ax.scatter(fx, fy, color="#ff7f0e", marker="o", s=36, zorder=4, label="Focos")

        if show_bbox:
            x_min, x_max, y_min, y_max = self.bounding_box()
            rect = Rectangle(
                (x_min, y_min),
                x_max - x_min,
                y_max - y_min,
                fill=False,
                linestyle="--",
                linewidth=1.0,
                edgecolor="#7f7f7f",
                label="Bounding Box",
            )
            ax.add_patch(rect)

        if points is not None and len(points) > 0:
            pts_obs = np.asarray(points, dtype=np.float64).reshape(-1, 2)
            ax.scatter(
                pts_obs[:, 0],
                pts_obs[:, 1],
                color="#d62728",
                marker="x",
                s=40,
                zorder=5,
                label="Pontos (obstáculo)",
            )

        if circles is not None and len(circles) > 0:
            circ_obs = np.asarray(circles, dtype=np.float64).reshape(-1, 3)
            for idx, (cx_o, cy_o, rad_o) in enumerate(circ_obs):
                patch = Circle(
                    (cx_o, cy_o),
                    radius=rad_o,
                    facecolor="#d62728",
                    alpha=0.25,
                    edgecolor="#d62728",
                    linewidth=1.5,
                    label="Círculos (obstáculo)" if idx == 0 else None,
                )
                ax.add_patch(patch)

        ax.set_aspect("equal", adjustable="box")
        ax.grid(True, linestyle=":", alpha=0.5)
        ax.set_xlabel("x")
        ax.set_ylabel("y")
        ax.set_title(title or "Oval de Cassini Otimizada")
        ax.legend(loc="best", fontsize=8)
        return ax
    
    def fast_focal_collision(
        self,
        points: np.ndarray,
        margins: float | np.ndarray = 0.0,
        conservative: bool = True,
    ) -> np.ndarray:
        """
        Teste rápido baseado apenas nas distâncias aos focos d1 e d2 no referencial local.
        `margins` pode ser um escalar ou array (K,) — por exemplo, o raio de cada círculo
        ou uma margem de segurança.

        Retorna um array booleano (K,) indicando colisão (ou possível colisão se `conservative=True`).
        """
        pts = np.asarray(points, dtype=np.float64)
        if pts.size == 0:
            return np.empty(0, dtype=bool)
        pts = pts.reshape(-1, 2)

        m = np.asarray(margins, dtype=np.float64)
        if m.ndim == 0:
            m = np.full(len(pts), float(m), dtype=np.float64)
        else:
            m = m.reshape(-1)

        loc = self.to_local(pts)
        lx = loc[:, 0]
        ly2 = loc[:, 1] * loc[:, 1]

        d1 = np.sqrt((lx + self.a) ** 2 + ly2)
        d2 = np.sqrt((lx - self.a) ** 2 + ly2)

        # Condição suficiente de colisão: (d1 + m)*(d2 + m) <= b^2
        certain_collision = (d1 + m) * (d2 + m) <= self._b2

        if not conservative:
            return certain_collision

        # Condição suficiente de não colisão: d1 >= m, d2 >= m e (d1 - m)*(d2 - m) > b^2
        safe_d1 = np.maximum(d1 - m, 0.0)
        safe_d2 = np.maximum(d2 - m, 0.0)
        both_outside_margin = (d1 >= m) & (d2 >= m)
        certain_free = both_outside_margin & ((safe_d1 * safe_d2) > self._b2)

        # Em modo conservador, tudo que não é garantidamente livre é tratado como colisão
        return ~certain_free


def approx_area(oval: OrientedCassiniOval) -> float:
    """Estima a área coberta pelos pontos da fronteira via fórmula de shoelace na ramificação principal."""
    pts = oval._local_boundary_points()
    if len(pts) < 3:
        return 0.0
    # Usa a primeira metade (ramificação r_plus) para estimar área fechada simples
    n_half = len(pts) // 2 if oval.k < 1.0 else len(pts)
    branch = pts[:n_half]
    if len(branch) < 3:
        return 0.0
    angles = np.arctan2(branch[:, 1], branch[:, 0])
    order = np.argsort(angles)
    bx = branch[order, 0]
    by = branch[order, 1]
    area = 0.5 * np.abs(np.dot(bx, np.roll(by, -1)) - np.dot(by, np.roll(bx, -1)))
    return float(2.0 * area if oval.k < 1.0 else area)


def run_optimization_demo() -> None:
    obs_points = np.array([
        [0.0, 0.35],
        [0.0, -0.35],
        [1.8, 1.2],
        [-1.7, -1.1],
    ])

    obs_circles = np.array([
        [0.0, 0.0, 0.30],     # obstáculo no centro que incentiva divisão (k < 1) ou desvio
        [1.4, -0.6, 0.45],
        [-1.3, 0.7, 0.40],
    ])

    oval = OrientedCassiniOval(a=1.0, k=1.2, psi=0.0, center=(0.0, 0.0), n_points=180)

    def objective(params: np.ndarray) -> float:
        a_val, k_val, psi_val = float(params[0]), float(params[1]), float(params[2])
        oval.set_params(a=a_val, k=k_val, psi=psi_val)

        # 1) Colisão dura
        if oval.collides_with_points(obs_points) or oval.collides_with_circles(obs_circles):
            # Penalidade graduada pelo quanto os pontos de obstáculo violam g <= 0
            res_pts = oval.implicit_residual(obs_points)
            viol_pts = np.sum(np.maximum(0.0, -res_pts))

            res_circ = oval.implicit_residual(obs_circles[:, :2])
            viol_circ = np.sum(np.maximum(0.0, -res_circ))
            return float(1e5 + 1e4 * (viol_pts + viol_circ))

        # 2) Recompensa área coberta evitando crescimento excessivo sem propósito
        area = approx_area(oval)
        return float(-area + 0.15 * a_val)

    # Limites: a em [0.3, 2.5], k em [0.4, 2.0], psi em [-pi, pi]
    bounds = [(0.3, 2.5), (0.4, 2.0), (-np.pi, np.pi)]

    result = differential_evolution(
        objective,
        bounds=bounds,
        seed=42,
        maxiter=120,
        popsize=15,
        tol=1e-4,
        polish=True,
    )

    best_a, best_k, best_psi = result.x
    oval.set_params(a=best_a, k=best_k, psi=best_psi)

    print(f"Sucesso: {result.success} | Custo final: {result.fun:.4f}")
    print(f"Melhores parâmetros -> a = {best_a:.4f}, k = {best_k:.4f} (b = {oval.b:.4f}), psi = {np.rad2deg(best_psi):.2f}°")
    print(f"Colide com pontos? {oval.collides_with_points(obs_points)}")
    print(f"Colide com círculos? {oval.collides_with_circles(obs_circles)}")

    oval.plot(points=obs_points, circles=obs_circles, show_bbox=True)
    plt.tight_layout()
    plt.show()


if __name__ == "__main__":
    run_optimization_demo()