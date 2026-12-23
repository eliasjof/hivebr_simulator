from __future__ import annotations
import math
import numpy as np
import pygame


class Lidar:
    def __init__(self, config: dict):
        c = config["lidar"]
        self.enabled = bool(c.get("enabled", True))
        # ``visible`` controla APENAS o desenho dos raios. O sensor continua
        # ativo (``cast_rays`` é chamado pelo motor todo passo) mesmo quando a
        # visualização é desligada pelo botão toggle_lidar.
        self.visible = bool(c.get("visible", True))
        self.num_rays = int(c.get("num_rays", 41))
        self.range = float(c.get("range", 4.0))
        self.fov = math.radians(float(c.get("fov_deg", 180)))
        self.colors = config["colors"]

    def ray_circle_intersection(self, ray_origin, ray_dir, obs):
        circle_radius = obs[2]
        circle_center = np.array(obs[:2])
        oc = ray_origin - circle_center
        a = np.dot(ray_dir, ray_dir)
        b = 2.0 * np.dot(oc, ray_dir)
        c = np.dot(oc, oc) - circle_radius ** 2
        disc = b*b - 4*a*c
        if disc < 0:
            return None
        sq = math.sqrt(disc)
        valid = [t for t in [(-b - sq)/(2*a), (-b + sq)/(2*a)] if 0 <= t <= self.range]
        return min(valid) if valid else None

    @staticmethod
    def _circle_hits(origin, dirs, circles, max_range):
        """Distancia de interseccao raio-circulo vetorizada para todos os raios.

        Devolve um array (num_rays,) com a menor distancia valida em
        ``[0, max_range]`` para cada raio (``inf`` quando nao ha interseccao).
        Equivale a aplicar ``ray_circle_intersection`` a cada par raio/circulo.
        """
        n_rays = dirs.shape[0]
        if circles.shape[0] == 0 or n_rays == 0:
            return np.full(n_rays, np.inf)
        centers = circles[:, :2]
        radii = circles[:, 2]
        oc = origin[None, :] - centers                 # (N, 2)
        b = 2.0 * (oc @ dirs.T)                        # (N, R)
        c = np.einsum("ij,ij->i", oc, oc) - radii ** 2  # (N,)
        disc = b * b - 4.0 * c[:, None]                # a = 1 (raio unitario)
        valid_disc = disc >= 0.0
        sq = np.sqrt(np.maximum(disc, 0.0))
        t1 = 0.5 * (-b - sq)
        t2 = 0.5 * (-b + sq)
        in_range = lambda t: (t >= 0.0) & (t <= max_range)  # noqa: E731
        cand = np.where(valid_disc & in_range(t1), t1, np.inf)
        cand = np.where(valid_disc & in_range(t2),
                        np.minimum(cand, t2), cand)
        return cand.min(axis=0)

    def cast_rays(self, robot, world, other_robots=None):
        """Faz ray-casting a partir de ``robot``.

        ``other_robots`` permite tratar os demais B-bots como obstáculos
        móveis (círculos com o raio do robô). Passe ``None`` para ignorá-los.
        """
        angles = np.linspace(robot.theta - self.fov/2,
                             robot.theta + self.fov/2, self.num_rays)
        origin = np.asarray(robot.position, dtype=float)[:2]
        dirs = np.column_stack((np.cos(angles), np.sin(angles)))

        # Check if grid map exists for ray casting
        grid_map = getattr(world, 'grid_map', None)

        # Todos os circulos (obstaculos fixos + outros robos) de uma vez:
        # a versao anterior fazia um laco Python por raio x obstaculo, o que
        # dominava o custo do benchmark em cenarios com centenas de circulos.
        circles = []
        if world.obstacles:
            circles.extend(np.asarray(world.obstacles, dtype=float))
        if other_robots:
            for other in other_robots:
                if other is robot:
                    continue
                circles.append(np.array([other.x, other.y, float(other.radius)]))
        circle_arr = (np.asarray(circles, dtype=float).reshape(-1, 3)
                      if circles else np.empty((0, 3)))
        circle_d = self._circle_hits(origin, dirs, circle_arr, self.range)

        readings = []
        for index, angle in enumerate(angles):
            ray_dir = dirs[index]
            min_d = self.range
            hit = origin + ray_dir * self.range

            # 1. Cast against grid map if available
            if grid_map is not None:
                d, h = grid_map.cast_ray(robot.x, robot.y, angle, self.range)
                if d < min_d:
                    min_d = d
                    hit = h

            # 2. Cast against circular obstacles (e demais robos)
            d = float(circle_d[index])
            if d < min_d:
                min_d = d
                hit = origin + ray_dir * d

            readings.append((angle, min_d, hit))
        return readings

    def draw(self, screen, camera, robot, world, other_robots=None,
             readings=None):
        """Desenha os raios (apenas se ``visible``).

        ``readings`` deve ser a leitura já calculada pelo motor neste passo:
        refazer o ray-casting aqui era o que tornava a visualização cara.
        """
        if not self.visible:
            return
        if readings is None:
            readings = self.cast_rays(robot, world, other_robots)
        origin = camera.world_to_screen(robot.x, robot.y)
        color = tuple(self.colors["lidar"])
        far = (80, 120, 120)
        for _, dist, hit in readings:
            pygame.draw.line(screen, color if dist < self.range else far, origin, camera.world_to_screen(*hit), 1)
            if dist < self.range:
                pygame.draw.circle(screen, color, camera.world_to_screen(*hit), 3)
