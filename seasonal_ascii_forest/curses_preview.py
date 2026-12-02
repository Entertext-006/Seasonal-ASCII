"""Optional curses playback using the desktop player's procedural scene."""

from contextlib import suppress
import sys
from time import perf_counter

import numpy as np
from PIL import Image

from .renderer import Renderer
from .swing import ROPE_ANCHORS, pendulum, project_swing_point
from .transitions import ORDER, SeasonalCycle

try:
    import curses
except ImportError as error:
    message = (
        "Install requirements-curses.txt in the project environment for the terminal preview."
        if sys.platform == "win32"
        else "This Python installation needs its curses module for the terminal preview."
    )
    raise RuntimeError(message) from error

_MARKS = (" ", ".", "·", ",", "'", ":", "─", "~", "╱", "╲", "│", "━", "+")
_TEXTURE = np.array((0, 0, 1, 1, 2, 3, 4, 5), dtype=np.uint8)
_LINE, _RIPPLE, _UP, _DOWN, _ROPE, _SEAT, _GLINT = range(6, 13)
_LUMA = np.array((54, 183, 19), dtype=np.uint16)
_CUBE = np.array((0, 95, 135, 175, 215, 255), dtype=np.int32)
_GRAY = np.arange(8, 239, 10, dtype=np.int32)


def _luminance(rgb):
    return (rgb @ _LUMA) >> 8


def _xterm_index(rgb):
    rgb = np.asarray(rgb, dtype=np.int32)
    red, green, blue = np.moveaxis(np.searchsorted((48, 115, 155, 195, 235), rgb), -1, 0)
    cube_error = (rgb[..., 0] - _CUBE[red]) ** 2 + (rgb[..., 1] - _CUBE[green]) ** 2
    cube_error += (rgb[..., 2] - _CUBE[blue]) ** 2
    gray = np.clip((rgb.sum(axis=-1) - 9) // 30, 0, len(_GRAY) - 1)
    gray_error = np.sum((rgb - _GRAY[gray, None]) ** 2, axis=-1)
    return np.where(gray_error < cube_error, 216 + gray, 36 * red + 6 * green + blue)


class Palette:
    def __init__(self):
        self.attributes = np.zeros(1, dtype=np.int64)
        self.paper = None
        self.matte = False
        if not curses.has_colors():
            return

        budget = min(curses.COLOR_PAIRS - 1, 255)
        if curses.COLORS >= 256 and budget >= 240:
            palette = np.array([(r, g, b) for r in _CUBE for g in _CUBE for b in _CUBE]
                               + [(value,) * 3 for value in _GRAY])
            bright = _luminance(palette.astype(np.uint16)) > 188
            ink = np.where(bright[:, None], palette * .72, palette * 1.24 + 32).clip(0, 255)
            foreground = _xterm_index(ink)
            codes = np.arange(len(palette)) + 16
            if curses.COLORS >= 1 << 24 and curses.has_extended_color_support():
                codes = palette @ np.array((65536, 256, 1))
            attrs = []
            for index, color in enumerate(foreground):
                curses.init_pair(index + 1, int(codes[color]), int(codes[index]))
                attrs.append(curses.color_pair(index + 1))
            self.attributes = np.asarray(attrs, dtype=np.int64)
            self.matte = True
            return

        count = max(0, min(16, curses.COLORS, budget))
        if count:
            colors = [curses.color_content(index) for index in range(count)]
            self.paper = np.rint(np.asarray(colors) * .255).astype(np.int32)
            attrs = []
            for index in range(count):
                curses.init_pair(index + 1, index, curses.COLOR_BLACK)
                attrs.append(curses.color_pair(index + 1))
            self.attributes = np.asarray(attrs, dtype=np.int64)

    def paint(self, rgb):
        if self.matte:
            return self.attributes[_xterm_index(rgb)]
        if self.paper is not None:
            distance = rgb.astype(np.int32)[..., None, :] - self.paper
            return self.attributes[np.argmin(np.sum(distance ** 2, axis=-1), axis=-1)]
        return np.zeros(rgb.shape[:2], dtype=np.int64)


class ForestCells:
    def __init__(self, rows, cols, palette, seed):
        self.rows, self.cols = rows, cols
        self.palette = palette
        self.scatter = np.random.default_rng(seed).integers(0, 256, (rows, cols), dtype=np.uint8)
        self.previous = None

    def draw(self, window, image, swing):
        height = min(image.height, max(.80 * image.height, image.width * 2 * self.rows / self.cols))
        top = (image.height - height) / 2
        scaled = image.resize((self.cols * 2, self.rows * 4), Image.Resampling.BILINEAR,
                             box=(0, top, image.width, top + height))
        samples = np.asarray(scaled, dtype=np.uint16).reshape(self.rows, 4, self.cols, 2, 3)
        rgb = samples.sum(axis=(1, 3), dtype=np.uint16) >> 3
        light = _luminance(samples)
        variation = light.max(axis=(1, 3)) - light.min(axis=(1, 3))
        glyphs = _TEXTURE[self.scatter >> 5].copy()
        glyphs[(_luminance(rgb) < 30) & (self.scatter < 170)] = 0
        if self.palette.paper is None and not self.palette.matte:
            glyphs = np.minimum(5, _luminance(rgb) // 36).astype(np.uint8)
        y = (top + (np.arange(self.rows) + .5) * height / self.rows)[:, None] / image.height
        water = (y > .49) & (y < .74) & (rgb[..., 2] + 6 >= rgb[..., 0])
        glyphs[water & (self.scatter > 151)] = _LINE
        glyphs[water & (variation > 15) & (self.scatter > 211)] = _RIPPLE
        glyphs[water & (y < .72) & (light.max(axis=(1, 3)) > 165) & (variation > 57)] = _GLINT
        across = light[..., 0].sum(axis=1, dtype=np.int16) - light[..., 1].sum(axis=1, dtype=np.int16)
        down = light[:, :2].sum(axis=(1, 3), dtype=np.int16) - light[:, 2:].sum(axis=(1, 3), dtype=np.int16)
        diagonal = ~water & (np.abs(across) > 78) & (np.abs(down) > 108)
        glyphs[diagonal & ((across < 0) == (down < 0))] = _DOWN
        glyphs[diagonal & ((across < 0) != (down < 0))] = _UP
        attributes = self.palette.paint(rgb)
        self._swing(glyphs, attributes, image.width, top, height, swing)
        changed = range(self.rows)
        if self.previous is not None:
            previous_glyphs, previous_attributes = self.previous
            changed = np.flatnonzero(((glyphs != previous_glyphs) | (attributes != previous_attributes)).any(axis=1))
        for row in changed:
            attrs, marks = attributes[row], glyphs[row].tolist()
            start = 0
            for stop in (*np.flatnonzero(attrs[1:] != attrs[:-1]) + 1, self.cols):
                text = "".join(_MARKS[mark] for mark in marks[start:stop])
                window.addstr(int(row) + 1, start, text, int(attrs[start]))
                start = int(stop)
        self.previous = (glyphs, attributes)

    def _swing(self, glyphs, attrs, width, top, height, swing):
        def cell_point(x, y):
            px, py = project_swing_point(x, y)
            return px * self.cols / width, (py - top) * self.rows / height

        for anchor, end in zip(ROPE_ANCHORS, (swing.left, swing.right)):
            x0, y0 = cell_point(*anchor)
            x1, y1 = cell_point(*end)
            lean = (x1 - x0) / (y1 - y0)
            for row in range(max(0, int(y0)), min(self.rows, int(y1) + 1)):
                col = int(x0 + (row + .5 - y0) * lean)
                if 0 <= col < self.cols:
                    glyphs[row, col] = _DOWN if lean > .3 else _UP if lean < -.3 else _ROPE
                    attrs[row, col] |= curses.A_BOLD

        lx, ly = swing.left
        rx, ry = swing.right
        left, y0 = cell_point(lx - 2.7, ly + .55)
        right, y1 = cell_point(rx + 3.0, ry + .55)
        row = int((y0 + y1) / 2)
        if 0 <= row < self.rows:
            span = slice(max(0, int(left)), min(self.cols, int(right) + 1))
            glyphs[row, span] = _SEAT
            attrs[row, span] |= curses.A_BOLD


def _bars(window, height, width, active, automatic, paused):
    names = (*ORDER, "auto")
    full = tuple(name.upper() for name in names)
    labels = full if width >= 40 else ("SUM", "AUT", "WIN", "SPR", "AUTO")
    x = 0
    window.move(0, 0)
    window.clrtoeol()
    for name, text in zip(names, labels):
        style = curses.A_REVERSE | curses.A_BOLD if name == active else curses.A_DIM
        if name == "auto" and automatic:
            style = curses.A_BOLD
        window.addnstr(0, x, text, width - x, style)
        x += len(text)
        if x >= width:
            break
        separator = " | "[:width - x]
        if name != "auto":
            window.addstr(0, x, separator, curses.A_DIM)
            x += len(separator)
        if x >= width:
            break
    if height > 1:
        action = "Resume" if paused else "Pause"
        window.move(height - 1, 0)
        window.clrtoeol()
        window.addnstr(height - 1, 0, f"1-4 Seasons   A Auto   Space {action}   Q/Esc Quit", width, curses.A_DIM)


def _run(window, duration, fps, seed, season, transition_seconds, hold_seconds):
    cursor = None
    with suppress(curses.error):
        cursor = curses.curs_set(0)
    try:
        _play(window, duration, fps, seed, season, transition_seconds, hold_seconds)
    finally:
        if cursor is not None:
            with suppress(curses.error):
                curses.curs_set(cursor)


def _play(window, duration, fps, seed, season, transition_seconds, hold_seconds):
    window.timeout(8)
    if hasattr(curses, "set_escdelay"):
        with suppress(curses.error):
            curses.set_escdelay(30)
    palette = Palette()
    renderer = Renderer(duration, seed, cell=1)
    cycle = SeasonalCycle(season, transition_seconds=transition_seconds, hold_seconds=hold_seconds)
    selection = season
    active = season or ORDER[0]
    started = next_frame = perf_counter()
    paused_at = None
    shape = bars = None
    artwork = image = swing = None

    while True:
        key = window.getch()
        now = perf_counter()
        if key in (27, ord("q"), ord("Q")):
            return
        if key == ord(" "):
            if paused_at is None:
                paused_at = now
            else:
                started += now - paused_at
                paused_at = None
                next_frame = now
        elapsed = (now if paused_at is None else paused_at) - started
        if key in (ord("a"), ord("A")):
            selection = None
            cycle.select(None, elapsed)
        elif ord("1") <= key <= ord("4"):
            selection = ORDER[key - ord("1")]
            cycle.select(selection, elapsed)

        height, cols = window.getmaxyx()
        width = cols - 1
        if width < 1:
            continue
        resized = (height, width) != shape
        if resized:
            shape = (height, width)
            artwork = ForestCells(height - 2, width, palette, seed) if height >= 3 else None
            window.erase()
            bars = None

        advance = artwork is not None and (image is None or (paused_at is None and now >= next_frame))
        if advance:
            state = cycle.at(elapsed)
            active = state.name
            image = renderer.frame(elapsed, season=state)
            swing = pendulum(elapsed % duration, duration)
            next_frame = now + 1 / fps
        if artwork is not None and (advance or resized):
            artwork.draw(window, image, swing)
        status = (selection or active, selection is None, paused_at is not None)
        bar_changed = status != bars
        if bar_changed:
            _bars(window, height, width, *status)
            bars = status
        if advance or resized or bar_changed:
            window.noutrefresh()
            curses.doupdate()


def play(duration, fps, seed, season, *, transition_seconds, hold_seconds):
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise RuntimeError("Run the curses preview in an interactive terminal.")
    try:
        curses.wrapper(_run, duration, fps, seed, season, transition_seconds, hold_seconds)
    except KeyboardInterrupt:
        return
    except curses.error as error:
        raise RuntimeError(f"Curses preview failed. {error}") from error
