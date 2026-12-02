import numpy as np
from PIL import Image, ImageDraw

from .ascii_engine import HEIGHT, WIDTH
from .projection import WORLD_HEIGHT, screen_y
from .seasons import Season

SNOW_COLORS = ((215, 232, 248), (185, 211, 235), (240, 250, 255))
LEAF_COLORS = ((233, 144, 57), (255, 193, 76), (189, 76, 26))
PETAL_COLORS = ((255, 199, 210), (232, 158, 181), (250, 226, 226))


class Particles:
    def __init__(self, seed: int):
        rng = np.random.default_rng(seed)
        self.snow = rng.random((236, 8))
        self.leaves = rng.random((170, 8))
        self.petals = rng.random((76, 8))
        self.embers = rng.random((122, 6))
        self.distant_flakes = rng.random((96, 4))

    def _fall(self, pen, points, elapsed, duration, visibility, kind):
        if visibility < .006:
            return
        x0, y0, depth, wind, turn, color, drift, chance = points.T
        t = elapsed / duration
        snow = kind == "snow"
        leaf = kind == "leaf"
        lower = -11 if snow else 31 + 19 * drift
        upper = WORLD_HEIGHT + 8 if snow else 123 + 18 * depth
        distance = upper - lower
        speed = (5 + 20 * depth) if snow else (8 + 15 * depth) if leaf else (4 + 10 * depth)
        laps = np.maximum(1, np.round(speed * duration / distance))
        age = (y0 + laps * t) % 1.0
        # Leaves accelerate after release. Petals stay aloft in smaller eddies.
        descent = .52 * age + .48 * age**2 if leaf else age
        y = screen_y(lower + descent * distance)
        gust = np.sin(2 * np.pi * (t * (2 + np.floor(5 * drift)) + turn))
        flutter = np.sin(2 * np.pi * (t * (9 + np.floor(14 * turn)) + wind))
        x = (x0 * (WIDTH + 14) + gust * (1.0 + 7 * wind) + (1.5 - depth) * flutter) % (WIDTH + 14) - 7
        if not snow:
            y += .62 * flutter
        lifetime = np.clip(age * 16, 0, 1) * np.clip((1 - age) * 12, 0, 1)
        opacity = np.clip(visibility * 2.4 - chance, 0, 1) * lifetime
        color_map = SNOW_COLORS if snow else LEAF_COLORS if leaf else PETAL_COLORS
        for px, py, z, flip, index, visible in zip(x, y, depth, flutter, color, opacity):
            if visible <= .016 or not (-1 <= px < WIDTH and -1 <= py < HEIGHT):
                continue
            rgb = color_map[int(index * len(color_map))]
            alpha = min(1, visible * (.58 + .74 * z))
            if leaf:
                alpha *= .58 + .42 * abs(flip)
            self._point(pen, px, py, rgb, alpha)
            if z > .73:
                self._point(pen, px + (.55 if snow else flip * .88), py + .66, rgb, alpha * .41)

    @staticmethod
    def _point(pen, x, y, color, alpha):
        ix, iy = int(np.floor(x)), int(np.floor(y))
        fx, fy = x - ix, y - iy
        pen.point((ix, iy), fill=(*color, int(255 * alpha * (1 - fx) * (1 - fy))))
        pen.point((ix + 1, iy), fill=(*color, int(255 * alpha * fx * (1 - fy))))
        pen.point((ix, iy + 1), fill=(*color, int(255 * alpha * (1 - fx) * fy)))
        pen.point((ix + 1, iy + 1), fill=(*color, int(255 * alpha * fx * fy)))

    def draw(self, scene: Image.Image, season: Season, elapsed: float, duration: float) -> None:
        pen = ImageDraw.Draw(scene, "RGBA")
        cycle = elapsed / duration
        self._lights(pen, season, cycle)
        self._flurries(pen, season, cycle)
        self._fall(pen, self.leaves, elapsed, duration, season.leaves, "leaf")
        self._fall(pen, self.snow, elapsed, duration, season.flakes, "snow")
        self._fall(pen, self.petals, elapsed, duration, season.petals, "petal")

    def _flurries(self, pen, season, cycle):
        if season.flakes < .02:
            return
        for x, y, speed, gust in self.distant_flakes:
            age = (y + cycle * (2 + int(speed * 3))) % 1
            px = x * (WIDTH - 5) + np.sin(2 * np.pi * (3 * cycle + gust)) * (1 + 4 * gust)
            py = screen_y(66 + age * 28)
            opacity = int(146 * season.flakes * np.sin(np.pi * age) * (.36 + .64 * gust))
            pen.point((round(px), round(py)), fill=(196, 221, 243, opacity))

    def _lights(self, pen, season: Season, phase: float):
        if season.warmth < .02:
            return
        for x, y, birth, blink, depth, tint in self.embers:
            clock = (phase * (3 + int(blink * 4)) + birth) % 1
            glow = np.sin(np.pi * clock) ** 7 * season.warmth
            if glow > .16:
                px = x * (WIDTH - 5) + np.sin(2 * np.pi * clock) * (2 + depth * 4)
                py = screen_y(68 + y * 47 - clock * 7)
                color = (222, 252, 217) if tint > .3 else (230, 209, 126)
                pen.point((round(px), round(py)), fill=(*color, int(glow * (102 + depth * 104))))
