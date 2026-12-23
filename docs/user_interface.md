# User Interface

The engine opens a resizable Pygame window split into a **world view** (left)
and a **control panel** (right).

## Mouse and keyboard

| Input | Action |
| ----- | ------ |
| **Left click** (world) | Add a waypoint for the selected B-bot. If `waypoints.define_orientation` is on, a dialog asks for the final heading. |
| **Left drag** (draw mode) | Draw the line-follower track (while **Desenhar** is active). |
| **Right click** (world) | Add a circular obstacle; a dialog asks for its radius. |
| **Middle drag** | Pan the camera. |
| **`Shift` + right drag** | Pan the camera (alternative). |
| **Mouse wheel** | Zoom in/out around the cursor. |
| **`1` … `9`** | Select B-bot 0 … 8. The selected B-bot is highlighted in the HUD. |

## Control panel buttons

![Desktop tabs for scene controls, layers and parameters](assets/desktop-panel.png)

**Cena** groups map, track and logging actions. **Camadas** controls visibility.
Use **Grade**, **Trajetórias**, **Destinos** and **Telemetria** to hide or show
the grid, paths, waypoints and HUD without changing the simulation data.
Blue indicates an active layer. **Parâmetros** contains the sliders and noise toggle.
The header displays elapsed simulation time and stays visible across tabs.

Choose **Português** or **English** at the bottom of the desktop panel.
The switch preserves the current tab and simulation state. Use **Cena → Salvar ajustes**
or **Scene → Save settings** to store the choice with the rest of your configuration.
Set `gui.language` to `pt` (default) or `en` to choose the startup language.


| Button | Effect |
| ------ | ------ |
| **Iniciar / Pausar** | Toggle the simulation loop. |
| **Passo** | Advance one physics tick and log it while paused, outside track editing mode. |
| **Reiniciar** | Restore every B-bot to its initial pose and clear collisions. |
| **Limpar trajetos** | Erase the traced path of every B-bot. |
| **Limpar destinos** | Remove the routes of all B-bots. |
| **Limpar obstáculos** | Remove all circular obstacles. |
| **Abrir mapa** | Load an occupancy-grid image; a dialog asks for the resolution in `m/pixel`. |
| **Desenhar** | Toggle the line-follower track editor. While on, the simulation pauses and left-drag paints the black line on a white canvas. |
| **Aplicar** | Convert the drawing into a `LineTrackMap`, install it in the world, save it to `world.drawn_line_map_image`, and place the B-bot at the start of the stroke (aligned with its tangent). |
| **Limpar pista** | Erase the drawing canvas. |
| **LiDAR** | Enable/disable LiDAR rendering. |
| **Ruído** | Enable/disable the Gaussian velocity noise (`noise` config section). |
| **Tempos** | Show/hide the per-B-bot timing in the HUD (line followers). Toggles `config["show_times"]`. |
| **Alternar tema** | Switch between the `dark` and `light` palettes. |
| **Salvar ajustes** | Write the current world, obstacles and waypoints to `config/default.yaml`. |
| **Centralizar** | Recenter the view on the world origin. |
| **Gráficos** | Open the interactive plot window (Tk + Matplotlib) to inspect every B-bot: pick robots, signals (trajectory, position/orientation error, linear/angular velocity **command** vs **actual**, ...), the subplot grid, and save the figure. |
| **Exportar** | Save the recorded log of the whole fleet to `.pkl` (pickle) or `.csv`; collisions go to a companion `*_collisions.csv`. See [Data Logging & Analysis](logging.md). |
| **Limpar registros** | Discard the recorded log. |

## Sliders

The control panel shows parameter sliders that modify the running configuration. Which sliders appear is controlled by `config["gui"]["sliders"]` (see [Configuration](configuration.md#gui-sliders-optional)).

| Slider | Config Key | Range | Applies To |
| ------ | ---------- | ----- | ---------- |
| **Velocidade máxima** | `max_speed` | 0.2 – 8.0 | All except line_follower |
| **Vel. angular máxima** | `max_omega` | 0.1 – 6.0 | All except line_follower |
| **Esterço máximo** | `max_steer` | 0.1 – 1.2 | Ackermann |
| **Passo da grade** | `world.grid_size` | 0.1 – 5.0 | All |
| **Ruído (sigma)** | `noise.sigma_v`, `noise.sigma_omega` | 0.0 – 1.0 | All (enables noise when > 0) |
| **Vel. máxima do servo** | `robot.servo_max_speed` | 0.5 – 30.0 | **Hexagonal Holonomic** |

The sliders update the config dictionary and the robot objects in real time.

## HUD

The heads-up display shows:

- A **header** with run state, fleet size, selected B-bot, FPS, obstacle count
  and zoom.
- A **detail line** for the selected B-bot: type, pose, motion command, waypoint
  progress, distance to the goal and a `[COLLISION]` marker. For line followers
  it also shows laps and timing when `show_times` is on.
- One **compact line per B-bot**, color-coded with its fleet color. A leading
  `*` marks a B-bot in collision. For line followers, each line also shows the
  elapsed time and lap count when **Tempos** is active.
- A **line follower detail row** for the selected B-bot: lap count, last lap,
  average and current lap (or the finish time).

## Collision indicator

When a B-bot is in collision, an explosion sprite is drawn at its position and
its HUD line is flagged. With the `stop` interaction policy the B-bot freezes
until **Reiniciar**. See [Multi-Robot Fleets](multi_robot.md) for pairing policies.
