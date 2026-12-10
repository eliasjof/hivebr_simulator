import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
from scipy.optimize import minimize
from pathlib import Path

# Simulation: a deformable ring formation with CBF safety filters.
N = 12
R0 = 0.55
robot_radius = 0.055
obstacle_radius = 0.28
safety = 0.06
obs_safe = obstacle_radius + robot_radius + safety
robot_safe = 2 * robot_radius + 0.045

dt = 0.04
steps = 260
Kp = 2.2
alpha_obs = 3.0
alpha_pair = 3.0
vmax = 1.15

start = np.array([-3.0, -3.0])
goal = np.array([3.0, 3.0])
direction = (goal - start) / np.linalg.norm(goal - start)
normal = np.array([-direction[1], direction[0]])

# Obstacles lie near the perimeter of the moving formation, alternating sides.
fractions = np.array([0.20, 0.40, 0.60, 0.80, 0.2])
sides = np.array([1.0, -1.0, 1.0, -1.0, 0.8])
obstacles = np.array([
    start + f * (goal - start) + side * 0.55 * normal
    for f, side in zip(fractions, sides)
])

theta = 2 * np.pi * np.arange(N) / N
# Start robots on a circle around (-3,-3).
p = start + R0 * np.column_stack([np.cos(theta), np.sin(theta)])
trajectory = [p.copy()]
centers = []
min_obs_dist = []
min_pair_dist = []

def smooth_bump(angle_diff, width=0.42):
    return np.exp(-0.5 * (angle_diff / width) ** 2)

def desired_shape(center, t):
    """Circular reference plus smooth local deformation away from nearby obstacles."""
    base = center + R0 * np.column_stack([np.cos(theta), np.sin(theta)])
    deformed = base.copy()

    for obs in obstacles:
        rel = obs - center
        dist_center = np.linalg.norm(rel)
        if dist_center < 1e-9:
            continue
        obs_angle = np.arctan2(rel[1], rel[0])
        # Deformation is activated smoothly as the group approaches the obstacle.
        activation = np.exp(-0.5 * ((dist_center - R0) / 0.42) ** 2)
        # Push the affected arc away from the obstacle, with a smooth angular profile.
        delta = (theta - obs_angle + np.pi) % (2*np.pi) - np.pi
        bump = smooth_bump(delta, 0.38) * activation
        away = -rel / dist_center
        deformed += (0.52 * bump)[:, None] * away[None, :]

    return deformed

def make_constraints(pos):
    """Linear CBF inequalities A u <= b for obstacle and robot-robot distances."""
    rows, bounds = [], []
    # Obstacle barriers: h = ||p-o||^2 - obs_safe^2.
    for i in range(N):
        for obs in obstacles:
            d = pos[i] - obs
            h = np.dot(d, d) - obs_safe**2
            row = np.zeros(2*N)
            row[2*i:2*i+2] = -2*d
            rows.append(row)
            bounds.append(alpha_obs * h)

    # Pairwise barriers: h = ||pi-pj||^2 - robot_safe^2.
    for i in range(N):
        for j in range(i+1, N):
            d = pos[i] - pos[j]
            h = np.dot(d, d) - robot_safe**2
            row = np.zeros(2*N)
            row[2*i:2*i+2] = -2*d
            row[2*j:2*j+2] =  2*d
            rows.append(row)
            bounds.append(alpha_pair * h)

    return np.asarray(rows), np.asarray(bounds)

def safety_filter(pos, u_ref):
    A, b = make_constraints(pos)
    x0 = u_ref.reshape(-1).copy()

    def objective(x):
        e = x - x0
        return 0.5 * np.dot(e, e)

    def jacobian(x):
        return x - x0

    cons = {"type": "ineq", "fun": lambda x: b - A @ x,
            "jac": lambda x: -A}
    bounds = [(-vmax, vmax)] * (2*N)
    result = minimize(objective, x0, jac=jacobian, constraints=cons,
                      bounds=bounds, method="SLSQP",
                      options={"maxiter": 70, "ftol": 1e-8, "disp": False})
    if result.success:
        return result.x.reshape(N, 2), True
    # Fallback is deliberately conservative; feasibility should be checked in real use.
    return np.zeros_like(u_ref), False

success_flags = []
for k in range(steps):
    t = k * dt
    s = min(1.0, t / (steps * dt))
    center = start + s * (goal - start)
    centers.append(center.copy())

    # Desired curve changes shape continuously as the group approaches obstacles.
    pd = desired_shape(center, t)
    if k == 0:
        pd_prev = pd.copy()
    pd_dot = (pd - pd_prev) / dt
    pd_prev = pd.copy()

    u_ref = pd_dot + Kp * (pd - p)
    # Limit the nominal velocity before applying the safety filter.
    norms = np.linalg.norm(u_ref, axis=1)
    u_ref *= np.minimum(1.0, vmax / np.maximum(norms, 1e-9))[:, None]

    u, ok = safety_filter(p, u_ref)
    success_flags.append(ok)
    p = p + dt * u

    trajectory.append(p.copy())
    od = np.linalg.norm(p[:, None, :] - obstacles[None, :, :], axis=2) - obs_safe
    pdist = np.linalg.norm(p[:, None, :] - p[None, :, :], axis=2)
    pdist += np.eye(N) * 1e6
    min_obs_dist.append(float(np.min(od)))
    min_pair_dist.append(float(np.min(pdist) - robot_safe))

trajectory = np.asarray(trajectory)
centers = np.asarray(centers)
min_obs_dist = np.asarray(min_obs_dist)
min_pair_dist = np.asarray(min_pair_dist)

# Create animation.
fig, ax = plt.subplots(figsize=(7.5, 7.5))
ax.set_xlim(-4.1, 4.1)
ax.set_ylim(-4.1, 4.1)
ax.set_aspect("equal")
ax.set_xlabel("x")
ax.set_ylabel("y")
ax.set_title("Deformable multi-robot formation with CBF safety filter")
ax.grid(True, alpha=0.25)

for obs in obstacles:
    ax.add_patch(plt.Circle(obs, obstacle_radius, fill=True, alpha=0.35))
    ax.add_patch(plt.Circle(obs, obs_safe, fill=False, linestyle="--", alpha=0.6))

path_line, = ax.plot([], [], linestyle=":", linewidth=1.4, alpha=0.6)
shape_line, = ax.plot([], [], linewidth=2.0)
robot_scatter = ax.scatter([], [], s=48)
center_dot, = ax.plot([], [], marker="+", markersize=10, linestyle="None")
time_text = ax.text(0.02, 0.98, "", transform=ax.transAxes, va="top")

def update(frame):
    pts = trajectory[frame]
    closed = np.vstack([pts, pts[0]])
    shape_line.set_data(closed[:, 0], closed[:, 1])
    robot_scatter.set_offsets(pts)
    center = centers[min(frame, len(centers)-1)]
    center_dot.set_data([center[0]], [center[1]])
    path_line.set_data(centers[:min(frame+1, len(centers)), 0],
                       centers[:min(frame+1, len(centers)), 1])
    time_text.set_text(f"t = {frame*dt:.1f} s")
    return shape_line, robot_scatter, center_dot, path_line, time_text

anim = FuncAnimation(fig, update, frames=len(trajectory), interval=40, blit=True)
gif_path = "./deformacao_multirrobos_CBF.gif"
anim.save(gif_path, writer=PillowWriter(fps=20))
plt.close(fig)

# Save reproducible source code from the executed notebook cell.
source_path = "./simulacao_deformacao_multirrobos_CBF.py"
source = In[1] if "In" in globals() and len(In) > 1 else ""
Path(source_path).write_text(source if source else "# Código da simulação disponível na conversa.", encoding="utf-8")

print("GIF:", gif_path)
print("Código:", source_path)
print("Robôs:", N, "| obstáculos:", len(obstacles))
print("CBF QP resolvido em", sum(success_flags), "de", len(success_flags), "passos")
print("Menor folga em relação à distância segura dos obstáculos:", round(float(np.min(min_obs_dist)), 4))
print("Menor folga em relação à distância segura entre robôs:", round(float(np.min(min_pair_dist)), 4))