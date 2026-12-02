import numpy as np

from .lighting import mix, noise
from .projection import X, Y, screen_y
from .seasons import REFERENCE_DURATION, Season

SURFACE = slice(int(np.ceil(screen_y(80))), int(np.ceil(screen_y(125))))


class Water:
    def __init__(self, rng, shore):
        x, y = X[SURFACE], Y[SURFACE]
        self.x, self.y = x, y
        self.mask = np.clip((y - 80) * .167, 0, 1) * (1.0 - shore[SURFACE])
        self.rows = noise(rng, 8, 141)[SURFACE] - 0.5
        self.broken = noise(rng, 56, 135)[SURFACE] - 0.5
        self.dapple = noise(rng, 29, 113)[SURFACE]
        self.seeds = rng.uniform(0, 2 * np.pi, x.shape).astype(np.float32)
        self.shallow = np.exp(-0.5 * ((y - 84.0) / 3.9) ** 2)
        self.pitch = 0.86 * (y - 80) + 2.8 * np.log1p(y - 80)
        self.silver = np.array([183, 211, 222], dtype=np.float32)
        self.halo = np.exp(-0.5 * (((x - 45) / 22) ** 2 + ((y - 105.7) / 12.0) ** 2))
        self.side = np.exp(-0.5 * (((x - 101) / 18) ** 2 + ((y - 103) / 10) ** 2))
        self.left = np.exp(-0.5 * (((x + 40) / 24) ** 2 + ((y - 101) / 14) ** 2))
        self.dark_pool = np.exp(-0.5 * (((x + 11) / 20) ** 2 + ((y - 111) / 10) ** 2))

    def draw(self, scene, season: Season, phase: float) -> None:
        x, y = self.x, self.y
        first = np.sin(self.pitch + 0.073 * x - 8 * phase + .41 * np.sin(x * .061 + 3 * phase))
        second = np.sin(self.pitch * 1.95 - .068 * x + 13 * phase)
        ridges = .24 * first + .08 * second + .37 * self.rows + .23 * self.broken
        shore_haze = self.shallow * (.36 + .15 * np.cos((x - 47) * .031))
        light = season.color("light")
        water = season.color("water")
        rippled = season.color("ripple")
        far_blend = .08 + .18 * (1.0 - np.clip((y - 94) / 23, 0, 1))
        color = mix(water, rippled, np.clip(far_blend + ridges * .36, 0, .65))
        color = mix(color, rippled, (.86 * self.side + .34 * self.left) * (.09 + season.warmth * .34))
        color = mix(color, water * .64, self.dark_pool * .40)
        color = mix(color, self.silver, shore_haze * (.67 + .33 * (1.0 - season.warmth)))

        center = 45.0 + .95 * np.sin(3 * phase + y * 0.49) + 1.2 * np.sin(4 * phase)
        core = np.exp(-0.5 * (((x - center) / (5.9 + (y - 80) * .12)) ** 2
                              + ((y - 104.7) / 6.8) ** 2))
        slivers = np.clip((first * .33 + second * .18 + self.dapple * .61 + .22), 0, 1)
        reflection = (core * (.28 + 1.03 * slivers) + self.halo * .18) * season.warmth
        twinkle = np.clip((np.sin(self.seeds + 21 * phase) + 1) * .5 - .89, 0.0, .11) * 9
        sparks = twinkle * (self.dapple > .62) * (.17 + self.halo * .56) * (.18 + season.warmth * .82)
        color = mix(color, light, np.clip(reflection + sparks, 0, .97))
        scene[:, SURFACE] = mix(scene[:, SURFACE], color, self.mask)
        self._fish(scene, season, phase)

    def _fish(self, scene, season: Season, phase: float):
        t = phase * REFERENCE_DURATION / (2 * np.pi)
        for start, entry, surface, direction in ((1.61, 52, 93, 1), (4.09, 82, 105, -1),
                                                  (8.52, 51, 96, 1), (19.42, 43, 99, 1)):
            age = t - start
            if age < 0 or age > 1.6:
                continue
            u = min(age / .73, 1)
            x = entry + direction * u * 8.7
            y = surface - 4.0 * u * (1.0 - u) * 4.7
            if u < 1:
                local_y = self.y - y - (self.x - x) * direction * (2 * u - 1) * .62
                body = np.exp(-.5 * (((self.x - x) / 1.23) ** 2 + (local_y / .43) ** 2))
                scene[:, SURFACE] = mix(scene[:, SURFACE], np.array([11, 43, 42]), body * season.warmth * .84)
            for splash_age, landing in ((age, entry), (age - .73, entry + direction * 8.7)):
                if 0.0 <= splash_age < .80:
                    radius = np.hypot(self.x - landing, (self.y - surface) * 3.0)
                    ring = np.exp(-.5 * ((radius - 1.0 - splash_age * 7.4) / .53) ** 2)
                    strength = .42 * (1.0 - splash_age / .80) * season.warmth
                    scene[:, SURFACE] = mix(scene[:, SURFACE], np.array([197, 227, 217]), ring * strength)
