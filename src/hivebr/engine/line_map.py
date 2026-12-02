from __future__ import annotations

import os

import numpy as np
import pygame
from PIL import Image


class LineTrackMap:
    """Mapa de pista de linha (line following).

    Carrega uma imagem em tons de cinza onde a **linha preta** é a trajetória a
    ser seguida. Diferente do :class:`OccupancyGridMap`, os pixels escuros são a
    pista (livre) e os claros são o fundo (fora da linha). A imagem é usada para
    amostrar sensores analógicos (ex.: TCRT5000), retornando um valor em
    ``[0, 1]`` proporcional à "escuridão" da superfície (``1`` = linha preta,
    ``0`` = fundo branco).
    """

    def __init__(self, image_path: str, resolution: float, colors: dict = None):
        self.resolution = float(resolution)
        self.colors = colors if colors is not None else {}

        resolved_path = self._resolve_path(image_path)

        gray = np.array(Image.open(resolved_path).convert("L"), dtype=np.float32)
        self.height, self.width = gray.shape
        self.width_m = self.width * self.resolution
        self.height_m = self.height * self.resolution

        # Inverte verticalmente para alinhar a origem da imagem (topo) com a
        # origem do mundo (canto inferior esquerdo), como no occupancy grid.
        self.darkness = np.flipud(1.0 - gray / 255.0)

        try:
            # A imagem original tem o topo no maior y do mundo (a origem do
            # mundo fica na linha de baixo da imagem), que já coincide com a
            # projeção da câmera (screen_to_world/world_to_screen). Por isso
            # NÃO invertemos aqui — o array `darkness` é que é invertido para a
            # amostragem analógica.
            self.pygame_image = pygame.image.load(resolved_path).convert()
        except Exception as exc:  # pragma: no cover - depends on pygame setup
            print(f"Warning: could not load line map image in Pygame: {exc}")
            self.pygame_image = None

    @staticmethod
    def _resolve_path(image_path: str) -> str:
        if os.path.isabs(image_path) and os.path.exists(image_path):
            return image_path

        cwd_path = os.path.join(os.getcwd(), image_path)
        if os.path.exists(cwd_path):
            return cwd_path

        pkg_parent = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        pkg_path = os.path.join(pkg_parent, image_path)
        if os.path.exists(pkg_path):
            return pkg_path

        raise FileNotFoundError(
            f"Line map image not found at {image_path} (resolved to {cwd_path})"
        )

    def world_to_pixel(self, x: float, y: float) -> tuple[int, int]:
        """Converte coordenadas de mundo (m) para pixel ``(col, row)``."""
        col = int(x / self.resolution)
        row = self.height - 1 - int(y / self.resolution)
        return col, row

    def sample(self, x: float, y: float, aperture: float = 0.0) -> float:
        """Amostra analógica em ``(x, y)``.

        ``aperture`` é o raio (em metros) da área média em torno do ponto,
        representando o "campo de visão" do sensor. Fora do mapa retorna ``0``
        (fundo claro / fora da linha).
        """
        ix = int(x / self.resolution)
        iy = int(y / self.resolution)

        if ix < 0 or ix >= self.width or iy < 0 or iy >= self.height:
            return 0.0

        radius = int(round(aperture / self.resolution))
        if radius <= 0:
            return float(self.darkness[iy, ix])

        x0 = max(0, ix - radius)
        x1 = min(self.width, ix + radius + 1)
        y0 = max(0, iy - radius)
        y1 = min(self.height, iy + radius + 1)
        return float(self.darkness[y0:y1, x0:x1].mean())

    def is_on_line(self, x: float, y: float, threshold: float = 0.5) -> bool:
        return self.sample(x, y) >= threshold

    def tangent(self, x: float, y: float, threshold: float = 0.5,
                radius_m: float = 0.08, points=None):
        """Ângulo local da linha no ponto mais escuro próximo de ``(x, y)``.

        Usa PCA sobre os pixels escuros dentro de uma pequena janela para
        estimar a tangente mesmo quando o traço tem ruído. Retorna ``None`` se
        não houver pixels suficientes para uma estimativa confiável.
        """
        if points is None:
            points = np.argwhere(self.darkness >= float(threshold))
        if points.size == 0:
            return None

        cols = (points[:, 1] + 0.5) * self.resolution
        rows = (points[:, 0] + 0.5) * self.resolution
        nearest = int(np.argmin((cols - float(x)) ** 2 + (rows - float(y)) ** 2))
        row, col = int(points[nearest, 0]), int(points[nearest, 1])
        cx = (col + 0.5) * self.resolution
        cy = (row + 0.5) * self.resolution

        radius = max(4, min(40, int(round(radius_m / self.resolution))))
        y0, y1 = max(0, row - radius), min(self.height, row + radius + 1)
        x0, x1 = max(0, col - radius), min(self.width, col + radius + 1)
        window = self.darkness[y0:y1, x0:x1] >= float(threshold)
        wy, wx = np.nonzero(window)
        if wx.size < 3:
            return None

        dx = (x0 + wx + 0.5) * self.resolution - cx
        dy = (y0 + wy + 0.5) * self.resolution - cy
        cov = np.cov(np.vstack([dx, dy]))
        try:
            _, vectors = np.linalg.eigh(cov)
        except np.linalg.LinAlgError:  # pragma: no cover - degenerate window
            return None
        vx, vy = vectors[:, -1]

        # PCA gives an axis, not a direction. Point it toward the longer side
        # of the local window: at an open track end this drives into the track.
        proj = dx * vx + dy * vy
        if abs(float(proj.min())) > abs(float(proj.max())):
            vx, vy = -vx, -vy
        return float(np.arctan2(vy, vx))

    def start_pose(self, near=None, threshold: float = 0.5,
                   radius_m: float = 0.08):
        """Pose ``(x, y, theta)`` sobre a linha, com o robô tangente a ela.

        ``near`` escolhe o pixel escuro mais próximo (normalmente a pose atual
        do robô); sem ele, usa o primeiro pixel escuro na ordem da imagem.
        """
        points = np.argwhere(self.darkness >= float(threshold))
        if points.size == 0:
            return None

        if near is not None:
            cols = (points[:, 1] + 0.5) * self.resolution
            rows = (points[:, 0] + 0.5) * self.resolution
            index = int(np.argmin(
                (cols - float(near[0])) ** 2 + (rows - float(near[1])) ** 2
            ))
        else:
            index = 0

        row, col = int(points[index, 0]), int(points[index, 1])
        x = (col + 0.5) * self.resolution
        y = (row + 0.5) * self.resolution
        theta = self.tangent(x, y, threshold=threshold, radius_m=radius_m,
                             points=points)
        return (float(x), float(y), float(theta if theta is not None else 0.0))

    def draw(self, screen: pygame.Surface, camera):
        """Desenha a imagem da pista no mundo (fundo da arena)."""
        width_px = int(self.width_m * camera.scale)
        height_px = int(self.height_m * camera.scale)
        if width_px <= 0 or height_px <= 0:
            return

        sx, sy = camera.world_to_screen(0.0, self.height_m)
        if self.pygame_image is not None:
            scaled = pygame.transform.scale(self.pygame_image, (width_px, height_px))
            screen.blit(scaled, (sx, sy))

        border = self.colors.get("line_border", [0, 0, 0])
        pygame.draw.rect(screen, tuple(border), (sx, sy, width_px, height_px), 2)

    def to_gray(self) -> np.ndarray:
        """Retorna a imagem em tons de cinza (``uint8``, linha 0 no topo)."""
        return np.flipud((1.0 - self.darkness) * 255.0).astype(np.uint8)

    @classmethod
    def from_gray(cls, gray: np.ndarray, resolution: float, colors: dict = None):
        """Cria um mapa de linha a partir de um array ``uint8`` (H, W).

        A linha 0 do array corresponde ao topo da imagem (maior ``y`` do
        mundo), como em uma imagem lida do disco.
        """
        instance = cls.__new__(cls)
        instance.resolution = float(resolution)
        instance.colors = colors if colors is not None else {}

        gray = np.asarray(gray, dtype=np.uint8)
        if gray.ndim == 3:
            gray = gray[:, :, 0]
        instance.height, instance.width = gray.shape
        instance.width_m = instance.width * instance.resolution
        instance.height_m = instance.height * instance.resolution
        instance.darkness = np.flipud(1.0 - gray.astype(np.float32) / 255.0)

        try:
            rgb = np.ascontiguousarray(np.repeat(gray[:, :, None], 3, axis=2))
            instance.pygame_image = pygame.image.frombuffer(
                rgb.tobytes(), (instance.width, instance.height), "RGB"
            ).copy()
        except Exception:  # pragma: no cover - depends on pygame setup
            instance.pygame_image = None

        return instance
