import argparse
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from time import perf_counter

from .ascii_engine import CELL, PREVIEW_CELL, VIDEO_SIZE
from .player_chrome import BORDER, SEASON_BACKGROUND, TEXT, style_title_bar
from .renderer import Renderer
from .seasons import FIXED, REFERENCE_DURATION
from .transitions import DEFAULT_HOLD_SECONDS, DEFAULT_TRANSITION_SECONDS, SeasonalCycle


def ffmpeg_path() -> str:
    explicit = os.environ.get("IMAGEIO_FFMPEG_EXE")
    if explicit:
        return explicit
    system = shutil.which("ffmpeg")
    if system:
        return system
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except (ImportError, RuntimeError) as error:
        raise RuntimeError("Install imageio-ffmpeg or add FFmpeg to PATH for MP4 export.") from error


def export_video(renderer: Renderer, output: Path, fps: int) -> int:
    output.parent.mkdir(parents=True, exist_ok=True)
    count = round(renderer.duration * fps)
    width, height = renderer.size
    encoder_path = ffmpeg_path()
    fd, temporary_name = tempfile.mkstemp(prefix=f".{output.stem}-", suffix=".part.mp4", dir=output.parent)
    os.close(fd)
    temporary = Path(temporary_name)
    command = [
        encoder_path, "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{width}x{height}",
        "-framerate", str(fps), "-i", "-", "-an", "-vf", "scale=out_color_matrix=bt709",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "15", "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-movflags", "+faststart", str(temporary),
    ]
    try:
        with tempfile.TemporaryFile() as errors, subprocess.Popen(
            command, stdin=subprocess.PIPE, stderr=errors,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ) as encoder:
            try:
                assert encoder.stdin is not None
                for index in range(count):
                    encoder.stdin.write(renderer.frame(index / fps).tobytes())
                    if (index + 1) % fps == 0 or index + 1 == count:
                        print(f"Rendered {index + 1}/{count} frames", flush=True)
                encoder.stdin.close()
                status = encoder.wait()
            except BrokenPipeError:
                status = encoder.wait()
                if status == 0:
                    raise RuntimeError("FFmpeg closed the input before receiving all frames.") from None
            except BaseException:
                encoder.terminate()
                encoder.wait()
                raise
            if status:
                errors.seek(0)
                detail = errors.read().decode(errors="replace").strip()
                raise RuntimeError(f"FFmpeg exited with code {status}. {detail}")
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)
    return count


def preview(duration: float, fps: int, seed: int, season: str | None = None, half_size: bool = False,
            *, transition_seconds: float = DEFAULT_TRANSITION_SECONDS, hold_seconds: float = DEFAULT_HOLD_SECONDS):
    import tkinter as tk

    from PIL import Image, ImageOps, ImageTk

    try:
        window = tk.Tk()
    except tk.TclError as error:
        raise RuntimeError(f"Live playback could not open a Tk window. {error}") from error
    window.withdraw()
    window.title("Seasonal ASCII Forest")
    window.minsize(360, 240)
    window.bind("<Escape>", lambda _event: window.destroy())

    viewport = tk.Frame(window, background="#0b100e")
    viewport.pack(fill="both", expand=True)
    label = tk.Label(viewport, background="#0b100e", borderwidth=0, highlightthickness=0, padx=0, pady=0)
    label.place(relx=.5, rely=.5, anchor="center")
    season_label = None
    if sys.platform != "win32":
        season_label = tk.Label(viewport, text=(season or "summer").title(), background=SEASON_BACKGROUND,
                                foreground=TEXT, padx=9, pady=4, borderwidth=0, highlightthickness=1,
                                highlightbackground=BORDER)
        season_label.place(x=12, y=12)

    window.update_idletasks()
    screen_width, screen_height = window.winfo_screenwidth(), window.winfo_screenheight()
    work_width, work_height = int(screen_width * .90), int(screen_height * .88)
    # Reserve room for native window chrome when choosing the playback size.
    frame_allowance = 41
    limit = PREVIEW_CELL if half_size else CELL
    available = min(work_width / VIDEO_SIZE[0], (work_height - frame_allowance) / VIDEO_SIZE[1])
    cell = min(limit, max(2, int(CELL * available)))
    renderer = Renderer(duration, seed, cell)
    width, height = renderer.size
    x, y = (screen_width - width) // 2, (screen_height - height) // 2
    window.geometry(f"{width}x{height}+{x}+{y}")

    cycle = SeasonalCycle(season, transition_seconds=transition_seconds, hold_seconds=hold_seconds)
    started = perf_counter()
    selected = season
    navigation = None
    latest_frame = None
    displayed_frame = None
    displayed_size = None

    def choose_season(name):
        nonlocal selected
        selected = name
        cycle.select(name, perf_counter() - started)

    def present_frame(_event=None):
        nonlocal displayed_frame, displayed_size
        if latest_frame is None or not viewport.winfo_ismapped():
            return
        target = (viewport.winfo_width(), viewport.winfo_height())
        if min(target) <= 1:
            return
        if displayed_frame is not latest_frame or displayed_size != target:
            image = latest_frame
            if target != image.size:
                image = ImageOps.fit(image, target, method=Image.Resampling.BILINEAR)
            photo = ImageTk.PhotoImage(image, master=window)
            label.configure(image=photo)
            label.image = photo
            displayed_frame, displayed_size = latest_frame, target

    viewport.bind("<Configure>", present_frame)

    def redraw():
        nonlocal latest_frame
        if not viewport.winfo_ismapped():
            window.after(100, redraw)
            return
        elapsed = perf_counter() - started
        index = int(elapsed * fps)
        current = cycle.at(elapsed)
        latest_frame = renderer.frame(index / fps, season=current)
        present_frame()

        if navigation is not None:
            navigation.set_active(selected or current.name)
        elif season_label is not None:
            name = current.name.title()
            if season_label.cget("text") != name:
                season_label.configure(text=name)

        deadline = started + (index + 1) / fps
        window.after(max(1, math.ceil((deadline - perf_counter()) * 1000)), redraw)

    style_title_bar(window)
    window.deiconify()
    if sys.platform == "win32":
        from .title_navigation import TitleBarNavigation

        navigation = TitleBarNavigation(window, season or "summer", choose_season)
    window.after_idle(redraw)
    window.mainloop()


def _duration(value: str) -> float:
    result = float(value)
    if not math.isfinite(result) or result <= 0:
        raise argparse.ArgumentTypeError("duration must be a positive, finite number")
    return result


def _nonnegative(value: str) -> int:
    result = int(value)
    if result < 0:
        raise argparse.ArgumentTypeError("seed must be nonnegative")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A procedural seasonal forest in widescreen.")
    modes = parser.add_subparsers(dest="mode")
    live = modes.add_parser("live", help="play the forest in a desktop window")
    terminal = modes.add_parser("terminal", help="try the optional curses preview")
    export = modes.add_parser("export", help="render a 1920x1080 H.264 MP4")
    still = modes.add_parser("still", help="save a timestamped 1920x1080 PNG frame")
    for mode in (live, terminal, export, still):
        mode.add_argument("--duration", type=_duration, default=REFERENCE_DURATION, help="loop length in seconds")
        mode.add_argument("--seed", type=_nonnegative, default=54, help="procedural geometry and particle seed")
        mode.add_argument("--season", choices=tuple(FIXED), help="keep one season while the scene animates")
    for mode in (live, export, still):
        mode.add_argument("--preview", action="store_true", help="use 960x540 for quick iteration")
    for mode in (live, export):
        mode.add_argument("--fps", type=int, default=30, choices=range(30, 121), metavar="30-120")
    terminal.add_argument("--fps", type=int, default=24, choices=range(10, 61), metavar="10-60")
    for mode in (live, terminal):
        mode.add_argument("--transition-duration", type=_duration, default=DEFAULT_TRANSITION_SECONDS,
                          metavar="SECONDS", help="time to change seasons (default: 10)")
        mode.add_argument("--season-hold", type=_duration, default=DEFAULT_HOLD_SECONDS,
                          metavar="SECONDS", help="time at each season in Auto Cycle (default: 8)")
    export.add_argument("--output", type=Path)
    still.add_argument("--output", type=Path)
    still.add_argument("--time", type=float, default=2.0, help="capture time in seconds")
    options = parser.parse_args(argv)
    if options.mode == "export" and round(options.duration * options.fps) < 1:
        parser.error("the requested duration and frame rate produce less than one frame")
    if options.mode == "still" and (not math.isfinite(options.time) or options.time < 0):
        parser.error("the capture time must be finite and nonnegative")

    try:
        if options.mode is None:
            preview(REFERENCE_DURATION, 30, 54)
        elif options.mode == "live":
            preview(options.duration, options.fps, options.seed, options.season, options.preview,
                    transition_seconds=options.transition_duration, hold_seconds=options.season_hold)
        elif options.mode == "terminal":
            from .curses_preview import play

            play(options.duration, options.fps, options.seed, options.season,
                 transition_seconds=options.transition_duration, hold_seconds=options.season_hold)
        else:
            cell = PREVIEW_CELL if options.preview else CELL
            renderer = Renderer(options.duration, options.seed, cell, options.season)
            suffix = ".mp4" if options.mode == "export" else ".png"
            season = f"_{options.season}" if options.season else ""
            preview_suffix = "_preview" if options.preview else ""
            output = options.output or Path(f"outputs/seasonal_ascii_forest_landscape{season}{preview_suffix}{suffix}")
            if options.mode == "export":
                count = export_video(renderer, output, options.fps)
                print(f"Saved {count} frames to {output}")
            else:
                output.parent.mkdir(parents=True, exist_ok=True)
                renderer.frame(options.time).save(output)
                print(f"Saved {output}")
    except (ImportError, OSError, RuntimeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0
