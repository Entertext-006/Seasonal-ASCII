from math import tau

import numpy as np
from PIL import Image

from .ascii_engine import CELL, AsciiGrid
from .particles import Particles
from .scene import Scene
from .seasons import REFERENCE_DURATION, Season, season_at
from .swing import draw_swing, pendulum


class Renderer:
    def __init__(self, duration=REFERENCE_DURATION, seed=54, cell=CELL, season=None):
        self.duration = duration
        self.fixed_season = season
        self.scene = Scene(seed)
        self.grid = AsciiGrid(cell)
        self.weather = Particles(seed + 1)
        self.size = self.grid.size

    def frame(self, elapsed: float, *, season: Season | None = None) -> Image.Image:
        t = elapsed % self.duration
        phase = tau * t / self.duration
        if season is None:
            season = season_at(t, self.duration, self.fixed_season)
        seat = pendulum(t, self.duration)
        pixels = self.scene.sky(season, phase)
        self.scene.water.draw(pixels, season, phase)
        pixels = self.scene.meadow(pixels, season, phase, *seat.center)
        pixels = self.scene.tree.draw(pixels, season, phase)
        rgb = np.moveaxis(np.clip(pixels, 0, 255).astype(np.uint8), 0, -1)
        scene = Image.fromarray(rgb)
        draw_swing(scene, seat, season.snow)
        self.weather.draw(scene, season, t, self.duration)
        return self.grid.render(scene)
