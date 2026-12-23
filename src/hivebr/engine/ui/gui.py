from __future__ import annotations
import math
import textwrap
from .i18n import translate
import pygame
import pygame_gui
from hivebr.engine.geometry import distance_between
from hivebr.engine.data_logger import DataLogger
from tkinter import Tk, filedialog
from pathlib import Path

class GUI:
    def __init__(self, screen, manager, layout):
        self.manager = manager
        self.screen = screen
        self.layout = layout
        self.elements = {}
        language = str(layout["config"].get("gui", {}).get("language", "pt")).lower()
        self.language = "en" if language.split("-")[0].split("_")[0] == "en" else "pt"
        self.manager.set_locale(self.language)
        self.tab = "scene"
        self.layers = {"grid": True, "paths": True, "waypoints": True, "hud": True}
        self.heading = pygame.font.SysFont("segoeui", 17, bold=True)
        self.small = pygame.font.SysFont("segoeui", 14)
        self.manager.get_theme().load_theme({
            "#control": {
                "colours": {
                    "normal_bg": "#1f2937", "hovered_bg": "#334155",
                    "active_bg": "#1d4ed8", "selected_bg": "#2563eb",
                    "normal_border": "#374151", "hovered_border": "#60a5fa",
                    "selected_border": "#3b82f6", "normal_text": "#f1f5f9",
                    "selected_text": "#ffffff", "hovered_text": "#ffffff",
                },
                "misc": {"shape": "rounded_rectangle", "shape_corner_radius": "6",
                         "border_width": "1", "shadow_width": "0"},
            },
        })
        self.create_buttons()
        self.create_sliders()
        self.select_tab(self.tab)
        self.orientation_window = None
        self.orientation_entry = None
        # self.create_info_labels()
        self.export_dialog = None
        self.obstacle_radius_window = None
        self.obstacle_radius_entry = None
        self.obstacle_radius_ok = None
        self.obstacle_radius_cancel = None
        self.font = pygame.font.SysFont(
            "consolas",
            18
        )

    @property
    def panel_x(self):
        return self.layout["panel_x"]

    @property
    def height(self):
        return self.layout["height"]

    def rebuild(self, layout):
        self.layout = layout
        for element in self.elements.values():
            element.kill()
        self.elements.clear()
        self.create_buttons()
        self.create_sliders()
        self.select_tab(self.tab)
        self.create_info_labels()

    def tr(self, text):
        return translate(self.language, text)

    def set_language(self, language):
        if language not in ("pt", "en"):
            raise ValueError("Expected pt or en")
        self.language = language
        self.layout["config"].setdefault("gui", {})["language"] = language
        self.manager.set_locale(language)
        for key, text in self.labels.items():
            self.elements[key].set_text(self.tr(text))
        self.select_tab(self.tab)
        for code in ("pt", "en"):
            button = self.elements["lang_" + code]
            button.select() if code == language else button.unselect()
        if self.orientation_window:
            self.orientation_window.set_display_title(self.tr("Waypoint Orientation"))
        if self.obstacle_radius_window:
            self.obstacle_radius_window.set_display_title(self.tr("New obstacle"))
            self.radius_label.set_text(self.tr("Obstacle radius:"))
            self.obstacle_radius_cancel.set_text(self.tr("Cancel"))

    def create_buttons(self):
        self.labels = {}
        cfg = self.layout["config"].get("gui", {})
        enabled = cfg.get("buttons")
        self.pages = {"scene": [], "layers": [], "params": []}
        self.sections = []
        x = self.panel_x + 12
        width = self.layout["panel_width"] - 24

        def row(items, y, page=None, weights=None):
            weights = weights or [1] * len(items)
            left = x
            for i, (key, text) in enumerate(items):
                right = x + round((width + 6) * sum(weights[:i+1]) / sum(weights)) - 6
                self.labels[key] = text
                self.elements[key] = pygame_gui.elements.UIButton(
                    pygame.Rect(left, y, right - left, 34), self.tr(text), self.manager,
                    object_id="#control")
                if page:
                    self.pages[page].append(key)
                left = right + 6

        def group(page, heading, items, y):
            items = [(k, v) for k, v in items if enabled is None or k in enabled or k in self.layers]
            if not items:
                return y
            self.sections.append((page, heading, y))
            y += 25
            for i in range(0, len(items), 2):
                row(items[i:i+2], y, page)
                y += 40
            return y + 10

        row([("lang_pt", "Português"), ("lang_en", "English"), ("help", "Help")],
            self.height - 70, weights=[5, 4, 4])
        self.elements["lang_" + self.language].select()
        controls = [("start", "Start"), ("step", "Step"), ("reset", "Reset")]
        if enabled is not None and "start" in enabled:
            enabled = set(enabled) | {"step"}
        row([(k, v) for k, v in controls if enabled is None or k in enabled], 50)
        row([("tab_scene", "Scene"), ("tab_layers", "Layers"),
             ("tab_params", "Parameters")], 98, weights=[3, 4, 5])
        y = group("scene", "ENVIRONMENT", [
            ("load_map", "Load map"), ("center_camera", "Center camera"),
            ("clear_path", "Clear paths"), ("clear_waypoints", "Clear waypoints"),
            ("clear_obstacles", "Clear obstacles")], 148)
        y = group("scene", "TRACK", [
            ("draw_track", "Draw"), ("apply_track", "Apply"),
            ("clear_track", "Clear track"), ("save_track", "Save track")], y)
        group("scene", "DATA", [
            ("plot_log", "Plots"), ("export_log", "Export"),
            ("reset_logger", "Clear log"), ("save_config", "Save settings")], y)
        y = group("layers", "DISPLAY", [
            ("grid", "Grid"), ("paths", "Paths"), ("waypoints", "Waypoints"),
            ("toggle_lidar", "LiDAR"), ("toggle_times", "Times"),
            ("hud", "Telemetry")], 148)
        group("layers", "APPEARANCE", [("toggle_theme", "Toggle theme")], y)
        self.slider_y = group("params", "SIMULATION", [("toggle_noise", "Noise")], 148)

    def select_tab(self, page):
        self.tab = page
        for name, keys in self.pages.items():
            tab = self.elements["tab_" + name]
            tab.select() if name == page else tab.unselect()
            for key in keys:
                widget = self.elements[key]
                widget.show() if name == page else widget.hide()

    def handle_panel_button(self, button):
        if button is self.elements["help"]:
            import webbrowser
            webbrowser.open_new_tab("https://eliasjof.github.io/hivebr_simulator/")
            return True
        for code in ("pt", "en"):
            if button is self.elements["lang_" + code]:
                self.set_language(code)
                return True
        for page in self.pages:
            if button is self.elements["tab_" + page]:
                self.select_tab(page)
                return True
        for key in self.layers:
            if button is self.elements[key]:
                self.layers[key] = not self.layers[key]
                return True
        return False

    def draw_panel(self, running, sim_time, lidar, editing):
        x = self.panel_x
        cfg = self.layout["config"]
        pygame.draw.rect(self.screen, cfg["colors"]["panel"], (x, 0, self.layout["panel_width"], self.height))
        pygame.draw.line(self.screen, "#374151", (x, 0), (x, self.height))
        self.screen.blit(self.heading.render("HiveBR", True, "#f8fafc"), (x + 12, 12))
        status = self.tr("Running" if running else "Paused")
        color = "#6ee7b7" if running else "#fcd34d"
        text = self.small.render(f"{status}   {sim_time:.1f} s", True, color)
        self.screen.blit(text, (x + self.layout["panel_width"] - text.get_width() - 12, 15))
        for page, heading, y in self.sections:
            if page == self.tab:
                self.screen.blit(self.small.render(self.tr(heading), True, "#94a3b8"), (x + 12, y))
        start = self.elements.get("start")
        label = self.tr("Pause" if running else "Start")
        if start and start.text != label:
            start.set_text(label)
        step = self.elements.get("step")
        if step and step.is_enabled == (running or editing):
            step.disable() if running or editing else step.enable()
        credit = self.small.render(self.tr("Developed by Elias J R Freitas"), True, "#94a3b8")
        self.screen.blit(credit, (x + 12, self.height - 28))
        states = dict(self.layers, toggle_lidar=lidar.visible, draw_track=editing,
                      toggle_times=cfg.get("show_times", True),
                      toggle_noise=cfg.get("noise", {}).get("enabled", False))
        for key, active in states.items():
            button = self.elements.get(key)
            if button and button.is_selected != active:
                button.select() if active else button.unselect()

    def draw_hud(self,        running,        robot,        rtype,        motion,        waypoints,        dist,        fps,        world,        camera    ):
        text = (
            f"{'RUN' if running else 'PAUSE'}"
            f" | {rtype}"
            f" | x={robot.x:.2f}"
            f", y={robot.y:.2f}"
            f" | θ={math.degrees(robot.theta):.1f}°"
            f" | {motion}"
            f" | WP={self.tr(waypoints.status_text())}"
            f" | d={dist}"
            f" | FPS={fps:.0f}"
            f" | Obs={len(world.obstacles)}"
            f" | Zoom={camera.zoom:.2f}"
        )

        padding = 8

        info_surface = self.font.render(
            text,
            True,
            (255,255,255)
        )

        bg_rect = pygame.Rect(
            5,
            5,
            info_surface.get_width() + 2*padding,
            info_surface.get_height() + 2*padding
        )

        overlay = pygame.Surface(
            (bg_rect.width, bg_rect.height),
            pygame.SRCALPHA
        )

        overlay.fill((0,0,0,180))

        self.screen.blit(
            overlay,
            (bg_rect.x, bg_rect.y)
        )

        self.screen.blit(
            info_surface,
            (10, 10)
        )

    def add_slider(self, key, label, y, start, value_range):
        x = self.panel_x + 12
        w = self.layout["panel_width"] - 24
        self.labels[f"{key}_label"] = label
        self.elements[f"{key}_label"] = pygame_gui.elements.UILabel(pygame.Rect(x, y, w-65, 22), self.tr(label), self.manager)
        self.elements[f"{key}_value"] = pygame_gui.elements.UILabel(pygame.Rect(x+w-65, y, 65, 22), f"{start:.2f}", self.manager)
        self.elements[key] = pygame_gui.elements.UIHorizontalSlider(pygame.Rect(x, y+24, w, 20), start, value_range, self.manager)
        self.pages["params"].extend([key, f"{key}_label", f"{key}_value"])

    def create_sliders(self):
        cfg = self.layout["config"]
        gui_config = cfg.get("gui", {})
        enabled_sliders = set(gui_config.get("sliders", ["max_speed", "max_omega", "max_steer", "grid_size", "noise_sigma"]))
        
        start_y = self.slider_y
        spacing = 57
        
        slider_defs = [
            ("max_speed", "Max speed", cfg["robot"].get("max_speed", 2.0), (0.2, 8.0)),
            ("max_omega", "Max angular speed", cfg["robot"].get("max_omega", 2.0), (0.1, 6.0)),
            ("max_steer", "Max steering", cfg["robot"].get("max_steer", 0.6), (0.1, 1.2)),
            ("grid_size", "Grid size", cfg["world"].get("grid_size", 1.0), (0.1, 5.0)),
            ("noise_sigma", "Noise (sigma)", cfg.get("noise", {}).get("sigma_v", 0.0), (0.0, 1.0)),
            ("servo_max_speed", "Max servo speed", cfg["robot"].get("servo_max_speed", 6.28), (0.5, 30.0)),
        ]
        
        for key, label, start, value_range in slider_defs:
            if key in enabled_sliders:
                self.add_slider(key, label, start_y, start, value_range)
                start_y += spacing

    def create_info_labels(self):
        x = self.panel_x + 20
        w, h = 260, 30
        y = self.height - 45
        # self.elements["info"] = pygame_gui.elements.UILabel(pygame.Rect(x, y, w, h), "Ready", self.manager)

    def process_slider_event(self, event, robots, world, lidar, config):
        if event.type != pygame_gui.UI_HORIZONTAL_SLIDER_MOVED:
            return
        e = self.elements
        
        if "max_speed" in e and event.ui_element == e["max_speed"]:
            value = e["max_speed"].get_current_value(); config["robot"]["max_speed"] = value; e["max_speed_value"].set_text(f"{value:.2f}")
            for robot in robots:
                if hasattr(robot, "max_speed"):
                    robot.max_speed = value
        elif "max_omega" in e and event.ui_element == e["max_omega"]:
            value = e["max_omega"].get_current_value(); config["robot"]["max_omega"] = value; e["max_omega_value"].set_text(f"{value:.2f}")
            for robot in robots:
                if hasattr(robot, "max_omega"):
                    robot.max_omega = value
        elif "max_steer" in e and event.ui_element == e["max_steer"]:
            value = e["max_steer"].get_current_value(); config["robot"]["max_steer"] = value; e["max_steer_value"].set_text(f"{value:.2f}")
            for robot in robots:
                if hasattr(robot, "max_steer"):
                    robot.max_steer = value
        elif "grid_size" in e and event.ui_element == e["grid_size"]:
            world.grid_size = e["grid_size"].get_current_value(); config["world"]["grid_size"] = world.grid_size; e["grid_size_value"].set_text(f"{world.grid_size:.2f}")
        elif "noise_sigma" in e and event.ui_element == e["noise_sigma"]:
            value = e["noise_sigma"].get_current_value()
            noise = config.setdefault("noise", {})
            noise["sigma_v"] = value
            noise["sigma_omega"] = value
            noise.setdefault("limit", 1.0)
            # Moving the slider enables the noise; setting it to 0 disables it.
            noise["enabled"] = value > 0.0
            e["noise_sigma_value"].set_text(f"{value:.3f}")
        elif "servo_max_speed" in e and event.ui_element == e["servo_max_speed"]:
            value = e["servo_max_speed"].get_current_value()
            config["robot"]["servo_max_speed"] = value
            e["servo_max_speed_value"].set_text(f"{value:.2f}")
            for robot in robots:
                if hasattr(robot, "servo_max_speed"):
                    robot.servo_max_speed = value

    def close_obstacle_radius_window(self):
        if self.obstacle_radius_window is not None:
            self.obstacle_radius_window.kill()

        self.obstacle_radius_window = None
        self.obstacle_radius_entry = None
        self.obstacle_radius_ok = None
        self.obstacle_radius_cancel = None
    
    def open_waypoint_orientation_window(self,default_angle=0.0):

        if self.orientation_window:
            self.orientation_window.kill()

        self.orientation_window = pygame_gui.elements.UIWindow(
            rect=pygame.Rect((200, 200), (260, 120)),
            manager=self.manager,
            window_display_title=self.tr("Waypoint Orientation")
        )

        self.orientation_entry = pygame_gui.elements.UITextEntryLine(
            relative_rect=pygame.Rect((20, 20), (200, 30)),
            manager=self.manager,
            container=self.orientation_window
        )

        self.orientation_entry.set_text(str(default_angle))
        
    def open_obstacle_radius_window(self, default_radius=0.4):
        # Se já existir uma janela aberta, fecha antes
        if self.obstacle_radius_window is not None:
            self.obstacle_radius_window.kill()

        window_rect = pygame.Rect(
            self.panel_x - 360,
            120,
            320,
            180
        )

        self.obstacle_radius_window = pygame_gui.elements.UIWindow(
            rect=window_rect,
            manager=self.manager,
            window_display_title=self.tr("New obstacle")
        )

        self.radius_label = pygame_gui.elements.UILabel(
            relative_rect=pygame.Rect(20, 35, 260, 30),
            text=self.tr("Obstacle radius:"),
            manager=self.manager,
            container=self.obstacle_radius_window
        )

        self.obstacle_radius_entry = pygame_gui.elements.UITextEntryLine(
            relative_rect=pygame.Rect(20, 70, 260, 32),
            manager=self.manager,
            container=self.obstacle_radius_window
        )

        self.obstacle_radius_entry.set_text(f"{default_radius:.2f}")

        self.obstacle_radius_ok = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(35, 115, 100, 35),
            text="OK",
            manager=self.manager,
            container=self.obstacle_radius_window
        )

        self.obstacle_radius_cancel = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(165, 115, 100, 35),
            text=self.tr("Cancel"),
            manager=self.manager,
            container=self.obstacle_radius_window
        )

    def reset_logger(self, logger: DataLogger):
        logger.reset()

    def plot_log(self, logger: DataLogger):
        logger.plot(language=self.language)
    
    

    def export_log(self, logger: DataLogger):

        logs_dir = Path("./logs").resolve()
        logs_dir.mkdir(exist_ok=True)

        root = Tk()
        root.withdraw()

        filename = filedialog.asksaveasfilename(
            title=self.tr("Save log"),
            initialdir=str(logs_dir),
            initialfile="run.pkl",
            defaultextension=".pkl",
            filetypes=[
                (self.tr("Pickle files"), "*.pkl"),
                (self.tr("CSV files"), "*.csv"),
                (self.tr("All files"), "*.*")
            ]
        )

        root.destroy()

        if filename:
            logger.export(filename)
    
    # def export_log(self, logger: DataLogger):
    #     if self.export_dialog is not None:
    #         self.export_dialog.kill()

    #     self.export_dialog = pygame_gui.windows.UIFileDialog(
    #         rect=pygame.Rect(160, 50, 600, 500),
    #         manager=self.manager,
    #         window_title="Export Log",
    #         initial_file_path="./logs/",
    #         allow_existing_files_only=False
    #     )
    # def process_file_dialog_event(self, event, logger: DataLogger):
    #     if (
    #         event.type == pygame_gui.UI_FILE_DIALOG_PATH_PICKED
    #         and event.ui_element == self.export_dialog
    #     ):
    #         filename = event.text

    #         if not filename.endswith(".pkl"):
    #             filename += ".pkl"

    #         logger.save(filename)

    #         self.export_dialog = None
    @staticmethod
    def _robot_color(robot):
        return tuple(getattr(robot, "colors", {}).get("robot", (255, 255, 255)))

    def _time_suffix(self, robot, show_times):
        """Coluna de tempo por robô (line follower), opcional via flag."""
        if not show_times:
            return ""
        state = robot.state()
        if not state.get("line_follower"):
            return ""
        if state.get("finished"):
            return f" | t={state.get('finish_time', 0.0):6.2f}s {self.tr('LAP')}={state.get('lap_count', 0)} ({self.tr('END')})"
        return f" | t={state.get('time', 0.0):6.2f}s {self.tr('LAP')}={state.get('lap_count', 0)}"

    def update_info(self, robots, waypoint_managers, world, fps, running, lidar, camera, selected=0, collisions=None, config=None):
        collisions = collisions if collisions is not None else [False] * len(robots)
        selected = selected % max(len(robots), 1)
        robot = robots[selected]
        waypoints = waypoint_managers[selected]

        goal = waypoints.get_current_waypoint()
        dist = self.tr("None") if goal is None else f"{distance_between(robot.position, goal[:2]):6.2f}"
        state = robot.state()
        rtype = state.get("type", "robot")
        if rtype == "holonomic":
            motion = f"vx={state.get('vx', 0.0):6.2f} | vy={state.get('vy', 0.0):6.2f}"
        elif rtype == "differential" or rtype == "differential_firstorder":
            motion = f"v={state.get('v', 0.0):6.2f} | ω={state.get('omega', 0.0):6.2f}"
        elif rtype == "ackermann":
            motion = f"v={state.get('speed', 0.0):6.2f} | δ={math.degrees(state.get('steer', 0.0)):6.1f}°"
        else:
            motion = "motion=None"

        if config is None:
            config = getattr(robot, "config", {})
        show_times = bool(config.get("show_times", True))
        noise = config.get("noise", {})
        noise_on = bool(noise.get("enabled", False))
        noise_text = (
            f"  [{self.tr('NOISE ON')}  sigma={noise.get('sigma_v', 0.0):6.3f}]"
            if noise_on else ""
        )

        rows = [(
            f"{self.tr('RUN' if running else 'PAUSE')} | {self.tr('fleet')}={len(robots)} | {self.tr('selected')}=B-Bot{selected} "
            f"| FPS={fps:.0f} | Obs={len(world.obstacles)} | Zoom={camera.zoom:6.2f}"
            f"{noise_text}",
            (255, 165, 0) if noise_on else (255, 255, 255),
        )]
        rows.append((
            f"B-Bot{selected} ({rtype}) x={robot.x:.2f}, y={robot.y:.2f} θ={math.degrees(robot.theta):.1f}° "
            f"| {motion} | WP={self.tr(waypoints.status_text())} | d={dist}"
            + (f"  [{self.tr('COLLISION')}]" if collisions[selected] else "")
            + self._time_suffix(robot, show_times),
            self._robot_color(robot),
        ))

        if state.get("line_follower") and show_times:
            last = state.get("last_lap")
            avg = state.get("lap_avg")
            last_txt = f"{last:.2f}s" if last is not None else "--"
            avg_txt = f"{avg:.2f}s" if avg is not None else "--"
            if state.get("finished"):
                timing = f"{self.tr('Finished in')} {state['finish_time']:.2f}s"
            else:
                timing = f"{self.tr('current lap')} {state.get('current_lap', 0.0):.2f}s"
            rows.append((
                f"  {self.tr('Laps')}={state.get('lap_count', 0)} | {self.tr('last')}={last_txt} "
                f"| {self.tr('average')}={avg_txt} | {timing}",
                (255, 220, 120),
            ))

        for index, other in enumerate(robots):
            if index == selected:
                continue
            rows.append((
                f"{'*' if collisions[index] else ' '} B-Bot{index} x={other.x:6.2f}, y={other.y:6.2f} "
                f"θ={math.degrees(other.theta):6.1f}° WP={self.tr(waypoint_managers[index].status_text())}"
                + self._time_suffix(other, show_times),
                self._robot_color(other),
            ))

        padding = 8
        line_height = self.font.get_linesize()
        columns = max(1, (self.panel_x - 2 * padding - 10) // self.font.size("M")[0])
        rows = [(line, color) for text, color in rows for line in textwrap.wrap(text, columns)]
        max_width = max(self.font.size(row[0])[0] for row in rows)
        bg_rect = pygame.Rect(5, 5, max_width + 2 * padding, line_height * len(rows) + 2 * padding)

        overlay = pygame.Surface((bg_rect.width, bg_rect.height), pygame.SRCALPHA)
        pygame.draw.rect(overlay, (15, 23, 42, 220), overlay.get_rect(), border_radius=8)
        self.screen.blit(overlay, (bg_rect.x, bg_rect.y))

        for row, (text, color) in enumerate(rows):
            surface = self.font.render(text, True, color)
            self.screen.blit(surface, (5 + padding, 5 + padding + row * line_height))
