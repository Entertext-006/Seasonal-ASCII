# Seasonal ASCII Forest

A procedural Python recreation of the forest scene in the uploaded Reel, framed as a 1920 × 1080 landscape. The canopy, swing, distant woods, turquoise lake, and shaded meadow share one fixed camera. A 240 × 135 grid of shaded dots gives the scene its fine, CRT-like texture.

## Live playback

Use Python 3.11 or newer. Open PowerShell in the project folder.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m seasonal_ascii_forest live
```

On Windows, click **Summer**, **Autumn**, **Winter**, or **Spring** in the title bar to transition to that season. Playback cycles until you choose a season. Launch with `--season winter` to start in a single season. On other platforms, the current season appears in the corner of the live animation.

Each live transition takes **10 seconds** by default. Auto Cycle holds each season for **8 seconds** before transitioning. You can set both at launch.

```powershell
.\.venv\Scripts\python.exe -m seasonal_ascii_forest live --transition-duration 12 --season-hold 15
```

The player supports the usual minimize, maximize, restore, and close controls. Press Escape to close it from the keyboard.

On macOS or Linux, replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`. Live playback uses Python’s Tk module.

## Optional curses preview

Run this from Windows Terminal or the VS Code integrated terminal.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-curses.txt
.\.venv\Scripts\python.exe -m seasonal_ascii_forest terminal
```

The preview uses Python's curses API. On Windows, `windows-curses` supplies the PDCurses backend. Python builds with ncurses can run the same command using their built-in curses module.

Use **1–4** to choose a season, **A** for Auto Cycle, **Space** to pause or resume, and **Q** or **Esc** to quit. The preview targets 24 fps by default and adapts to the terminal size and colour palette. The `live` command opens the desktop player.

## MP4 export

```powershell
.\.venv\Scripts\python.exe -m seasonal_ascii_forest export
.\.venv\Scripts\python.exe -m seasonal_ascii_forest export --season winter --duration 10
```

The default export writes a silent 21-second H.264 MP4 at 1920 × 1080 and 30 fps to `outputs/seasonal_ascii_forest_landscape.mp4`. FFmpeg comes from `PATH` or the binary supplied by `imageio-ffmpeg`. Set `IMAGEIO_FFMPEG_EXE` to choose a specific binary.

`--season` accepts `summer`, `autumn`, `winter`, or `spring` for live playback, video export, and stills. The weather, water, lighting, and swing keep moving in each season. `--duration` sets the animation loop length in seconds. Run the same seed, settings, and timestamps to reproduce frames in the same environment.

## Development preview

```powershell
.\.venv\Scripts\python.exe -m seasonal_ascii_forest live --season spring --preview
.\.venv\Scripts\python.exe -m seasonal_ascii_forest still --season spring --preview --time 2
.\.venv\Scripts\python.exe -m seasonal_ascii_forest export --preview --duration 8
```

`--preview` renders at 960 × 540. Omit it to export full resolution. The live scene fills the window and crops the edges proportionally at sizes other than 16:9.

## Seasonal timing in the reference export

| Time in the default loop | Changes in the scene |
| --- | --- |
| 0–5.3 s | Green canopy, turquoise water, and warm sun glints. |
| 5.3–13.6 s | The canopy turns gold, then burnt orange. Leaves detach and fall as the branches become bare. |
| 13.6–19.0 s | Snow collects across the meadow and on the branches. The lake and light cool. |
| 19.0–21 s | Snow recedes, leaves and blossoms emerge, and petals drift through the clearing. |

`projection.py` sets the landscape framing. `scene.py`, `tree.py`, and `lighting.py` generate the terrain, tree, and lighting. `seasons.py` sets each seasonal state and transition. `water.py`, `swing.py`, and `particles.py` animate the environment, and `ascii_engine.py` renders the shaded dots. The supplied video is used for visual comparison.
