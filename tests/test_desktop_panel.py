"""Run with SDL_VIDEODRIVER=dummy for headless desktop checks."""
import unittest
from unittest.mock import patch
import tempfile
from pathlib import Path
import yaml
from copy import deepcopy

import pygame
import pygame_gui

from hivebr.engine.simulator import DEFAULT_CONFIG, Simulator


class DesktopPanelTest(unittest.TestCase):
    def setUp(self):
        self.sim = Simulator()
        self.addCleanup(pygame.display.quit)

    def press(self, key):
        button = self.sim.gui.elements[key]
        self.assertTrue(button.visible and button.is_enabled, key)
        event = pygame.event.Event(pygame_gui.UI_BUTTON_PRESSED, ui_element=button)
        self.sim.handle_button_event(event)
        self.sim.step()

    @patch("webbrowser.open_new_tab")
    def test_documentation(self, open_tab):
        self.assertEqual(self.sim.gui.elements["help"].text, "Ajuda")
        self.press("lang_en")
        self.assertEqual(self.sim.gui.elements["help"].text, "Help")
        self.press("help")
        open_tab.assert_called_once_with("https://eliasjof.github.io/hivebr_simulator/")

    def test_step_and_pause(self):
        self.press("step")
        self.assertFalse(self.sim.running_simulation)
        self.assertAlmostEqual(self.sim.sim_time, self.sim.dt)
        self.assertEqual(len(self.sim.logger._logs[0].frames), 1)
        self.press("start")
        self.assertFalse(self.sim.gui.elements["step"].is_enabled)
        self.press("start")
        self.assertAlmostEqual(self.sim.sim_time, 2 * self.sim.dt)
        self.press("reset")
        self.assertEqual(self.sim.sim_time, 0)

    def test_layers_and_resize(self):
        self.sim.waypoints.add_waypoint([2, 3])
        self.press("tab_layers")
        for key in self.sim.gui.layers:
            self.press(key)
        self.sim.resize(1000, 650)
        self.sim.step()
        self.assertEqual(self.sim.gui.tab, "layers")
        self.assertFalse(any(self.sim.gui.layers.values()))
        self.assertEqual(len(self.sim.waypoints.waypoints), 1)
        self.press("tab_params")
        self.assertFalse(self.sim.gui.elements["grid"].visible)
        for key in self.sim.gui.pages["params"]:
            widget = self.sim.gui.elements[key]
            self.assertTrue(widget.visible)
            self.assertLess(widget.rect.bottom, self.sim.height - 28)

    def test_filtered_controls(self):
        config = deepcopy(DEFAULT_CONFIG)
        config["gui"] = {"buttons": ["reset"], "sliders": ["servo_max_speed"]}
        self.sim = Simulator(config=config)
        self.press("tab_params")
        self.assertNotIn("start", self.sim.gui.elements)
        self.assertNotIn("max_speed", self.sim.gui.elements)
        self.assertTrue(self.sim.gui.elements["servo_max_speed"].visible)

    def test_switch_language_and_reload_config(self):
        gui = self.sim.gui
        self.assertEqual(gui.elements["start"].text, "Iniciar")
        self.press("tab_params")
        self.press("step")
        self.press("lang_en")
        self.assertEqual(gui.elements["start"].text, "Start")
        self.assertEqual(gui.elements["max_speed_label"].text, "Max speed")
        self.assertEqual(gui.tab, "params")
        self.assertAlmostEqual(self.sim.sim_time, self.sim.dt)
        self.sim.resize(1000, 650)
        self.assertTrue(gui.elements["lang_en"].is_selected)
        self.assertLessEqual(gui.elements["servo_max_speed"].rect.bottom,
                             gui.elements["lang_en"].rect.top)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.yaml"
            self.sim.save_config(path)
            settings = yaml.safe_load(path.read_text(encoding="utf-8"))
        self.sim = Simulator(config=settings)
        self.assertEqual(self.sim.gui.elements["tab_layers"].text, "Layers")
        self.press("lang_pt")
        self.assertEqual(self.sim.gui.elements["tab_layers"].text, "Camadas")
