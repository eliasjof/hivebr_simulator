
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
from matplotlib.patches import Circle, Polygon

# ============================================================
# 1. CONFIGURACOES GERAIS
# ============================================================

R0 = 0.72
R_MIN = 0.20

N = 500

START = np.array([-3.0, -3.0])
END   = np.array([ 3.0,  3.0])

MARGIN = 0.12

# Controle da deformacao
EXTRA_RADIUS = 0.16
SMOOTH_ANGLE = 0.07
SMOOTH_TIME = 0.10

# ============================================================
# 2. TRAJETORIA DIAGONAL
# ============================================================

direction = END - START
direction = direction / np.linalg.norm(direction)

normal = np.array([-direction[1], direction[0]])

# ============================================================
# 3. OBSTACULOS
# Posicionados alternadamente em torno da diagonal
# ============================================================

obstacles = []

positions = [0.20, 0.40, 0.60, 0.80]
offsets = [0.95, -0.95, 0.95, -0.95]
radii = [0.42, 0.42, 0.40, 0.42]

for s, offset, radius in zip(
    positions, offsets, radii
):

    center = START + s * (END - START)

    center = center + offset * normal

    obstacles.append(
        (center[0], center[1], radius)
    )

# ============================================================
# 4. PARAMETRIZACAO DA FORMA
# ============================================================

theta = np.linspace(
    0, 2*np.pi, N, endpoint=False
)

unit = np.column_stack([
    np.cos(theta),
    np.sin(theta)
])

# ============================================================
# 5. SUAVIZACAO PERIODICA
# ============================================================

def smooth_periodic(values):

    width = 15

    x = np.arange(-width, width+1)

    kernel = np.exp(
        -x**2 / (2 * (width/2.5)**2)
    )

    kernel /= kernel.sum()

    extended = np.pad(
        values,
        (width, width),
        mode='wrap'
    )

    return np.convolve(
        extended,
        kernel,
        mode='valid'
    )


# ============================================================
# 6. CALCULO DA ESCALA RADIAL LOCAL
# ============================================================

def calculate_shape(center, radius):

    radial_limit = np.full(
        N, np.inf
    )

    for ox, oy, obstacle_radius in obstacles:

        obstacle_center = np.array([ox, oy])

        # Vetor entre centro da forma e obstaculo
        d = obstacle_center - center

        safe_radius = obstacle_radius + MARGIN

        # Projecao do obstaculo em cada direcao radial
        projection = unit @ d

        # Distancia perpendicular ao raio
        perpendicular2 = (
            np.dot(d, d) - projection**2
        )

        # Intersecao do raio com o circulo de seguranca
        discriminant = (
            safe_radius**2 - perpendicular2
        )

        valid = (
            (discriminant >= 0)
            & (projection > 0)
        )

        first_intersection = np.full(
            N, np.inf
        )

        first_intersection[valid] = (
            projection[valid]
            - np.sqrt(discriminant[valid])
        )

        # Limite permitido para cada direcao
        radial_limit = np.minimum(
            radial_limit,
            first_intersection
        )

    # Limita a expansao ao tamanho global
    raw_scale = np.minimum(
        radial_limit,
        radius
    )

    # Suavizacao angular sem ultrapassar os limites
    smooth_scale = smooth_periodic(
        raw_scale
    )

    radial = np.minimum(
        raw_scale,
        smooth_scale
    )

    radial = np.maximum(radial, 0.02)

    # Parametrizacao final
    curve = center + radial[:, None] * unit

    return curve, radial


# ============================================================
# 7. CONTROLE DO TAMANHO GLOBAL
# ============================================================

def target_radius(center):

    clearances = []

    for ox, oy, obstacle_radius in obstacles:

        distance = np.linalg.norm(
            center - np.array([ox, oy])
        )

        clearance = (
            distance
            - obstacle_radius
            - MARGIN
        )

        clearances.append(clearance)

    nearest = min(clearances)

    desired = min(
        R0,
        nearest + EXTRA_RADIUS
    )

    return np.clip(
        desired,
        R_MIN,
        R0
    )


# ============================================================
# 8. VISUALIZACAO
# ============================================================

fig, ax = plt.subplots(figsize=(9, 9))

ax.set_aspect('equal')

ax.set_xlim(-4.1, 4.1)
ax.set_ylim(-4.1, 4.1)

ax.set_xlabel("X")
ax.set_ylabel("Y")

ax.set_title(
    "Deformacao parametrica para desvio de obstaculos"
)

ax.grid(alpha=0.25)

# Trajetoria do centro
ax.plot(
    [START[0], END[0]],
    [START[1], END[1]],
    '--',
    color='gray',
    alpha=0.5,
    label='Trajetoria do centro'
)

# Desenha os obstaculos
for ox, oy, radius in obstacles:

    ax.add_patch(
        Circle(
            (ox, oy),
            radius,
            color='tomato',
            alpha=0.6
        )
    )

    ax.add_patch(
        Circle(
            (ox, oy),
            radius + MARGIN,
            fill=False,
            linestyle=':',
            color='red'
        )
    )

# Forma original
initial = Circle(
    START,
    R0,
    fill=False,
    linestyle='--',
    color='gray',
    linewidth=1.5
)

ax.add_patch(initial)

# Forma deformada
body = Polygon(
    START + R0 * unit,
    closed=True,
    facecolor='cornflowerblue',
    edgecolor='blue',
    alpha=0.35,
    linewidth=2
)

ax.add_patch(body)

# Centro da estrutura
center_point, = ax.plot(
    [], [],
    'ko',
    markersize=5
)

# Indicador de tamanho
info = ax.text(
    0.02, 0.97,
    '',
    transform=ax.transAxes,
    verticalalignment='top',
    fontsize=10,
    bbox=dict(
        facecolor='white',
        alpha=0.8
    )
)

# ============================================================
# 9. ANIMACAO
# ============================================================

progress = 0.0
radius_current = R0

TOTAL_FRAMES = 300


def update(frame):

    global progress, radius_current

    # Avanco diagonal
    progress = frame / (TOTAL_FRAMES - 1)

    center = (
        START
        + progress * (END - START)
    )

    # Calcula o raio desejado
    radius_desired = target_radius(center)

    # Evolucao gradual do tamanho global
    radius_current += (
        SMOOTH_TIME
        * (radius_desired - radius_current)
    )

    # Calcula a geometria deformada
    curve, radial = calculate_shape(
        center,
        radius_current
    )

    # Atualiza o poligono
    body.set_xy(curve)

    # Atualiza centro
    center_point.set_data(
        [center[0]],
        [center[1]]
    )

    # Indicadores
    info.set_text(
        f'Progresso: {progress*100:.1f}%\n'
        f'Raio global: {radius_current:.3f}\n'
        f'Raio minimo local: {radial.min():.3f}\n'
        f'Raio maximo local: {radial.max():.3f}'
    )

    return body, center_point, info


animation = FuncAnimation(
    fig,
    update,
    frames=TOTAL_FRAMES,
    interval=35,
    repeat=False,
    blit=False,
    cache_frame_data=False
)

plt.legend(loc='lower right')

plt.tight_layout()
plt.show()

# Para salvar como GIF:
# animation.save(
#     'deformacao_cassini.gif',
#     writer='pillow',
#     fps=25
# )
