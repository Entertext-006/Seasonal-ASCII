import numpy as np

from .ascii_engine import HEIGHT, WIDTH
from .lighting import cast_shadow, gaussian, light_shafts, mix, noise
from .projection import X, Y
from .seasons import AUTUMN, SPRING, WINTER, Season, smoothstep
from .tree import Tree
from .water import Water


class Scene:
    def __init__(self, seed: int):
        sky_seed, field_seed, water_seed, tree_seed = np.random.SeedSequence(seed).spawn(4)
        sky = np.random.default_rng(sky_seed)
        field = np.random.default_rng(field_seed)
        fine = field.random((HEIGHT, WIDTH), dtype=np.float32)
        coarse = noise(field, 22, 27)
        self.grain = fine - 0.5
        self.fog = np.exp(-0.5 * ((Y - 83.3) / 5.4) ** 2)
        self.woodland = self._woods(sky)
        self.treetop_shade = (np.exp(-.5 * ((Y - 73) / 5.5) ** 2) * self.woodland * .35)
        clouds = noise(sky, 12, 25) * .46 + noise(sky, 29, 25) * .14
        self.distance = np.clip((Y - 4) / 70 + clouds * .35 - .13, 0, 1)
        self.shafts, self.shaft_slopes, self.shaft_phases = light_shafts()
        self.hill = np.clip((Y - (34 + 7 * np.cos((X - 51) * .044)
                            + 7 * np.sin(X * .035) + 7 * noise(sky, 15, 4))) / 21, 0, 1)
        self.ridges = np.clip((Y - (34 + 12 * np.cos((X - 75) * .038)
                             + 14 * noise(sky, 21, 7))) / 25, 0, 1)

        shoreline = (119.8 - 0.031 * X + 1.2 * np.sin(X * .061) + .63 * np.sin(X * .182)
                     + (fine - 0.5) * 1.65 + (coarse - 0.5) * 1.7)
        self.ground = np.clip((Y - shoreline + .27) * 1.29, 0, 1)
        self.shore_lip = np.exp(-0.5 * ((Y - shoreline - 2.0) / 2.65) ** 2)
        self.shadow = cast_shadow(coarse * .75 + fine * .25)
        grass = noise(field, 88, 26)
        tuft = noise(field, 53, 72)
        terrain = noise(field, 13, 17)
        self.grass = .42 * grass + .22 * fine + .27 * tuft + .09 * terrain
        self.dapple = noise(field, 31, 37) * .61 + tuft * .39
        melt = gaussian(81, 133, 16, 9) * .12 + self.shore_lip * .045
        self.snowpack = .46 * noise(field, 17, 19) + .26 * terrain + .19 * coarse + .09 * fine + melt
        self.blade = np.sin(X * 2.4 + Y * .89 + grass * 3.3)
        self.dapple_phase = X * .11 + Y * .137 + coarse * 2.5
        self.litter = (fine > .965) * (Y > 120) * (tuft > .45)
        self.flowers = (fine > .976) * (tuft > .50) * (Y > 125) * (self.shadow < .26)
        self.aperture = (gaussian(0, 25, 14, 9.5) + .83 * gaussian(27, 20, 8, 6)
                         + .6 * gaussian(68, 31, 5.0, 2.8) + .57 * gaussian(-34, 24, 10, 8))
        self.snow_light = gaussian(-4, 120, 116, 30)
        self.thaw_exposure = (.04 + .13 * self.snow_light) * (1 - .72 * self.shadow)
        self.water = Water(np.random.default_rng(water_seed), self.ground)
        self.tree = Tree(np.random.default_rng(tree_seed))

    @staticmethod
    def _woods(rng):
        broad = noise(rng, 13, 3)
        brush = noise(rng, 71, 27)
        stalks = noise(rng, 119, 10)
        ridge = 67.7 + 2.7 * np.sin(X * .038) + (broad - .5) * 6.3 + (stalks - .5) * 5.6
        crowns = np.clip((Y - ridge) * .88, 0, 1)
        canopies = .76 + .20 * brush + .04 * stalks
        return crowns * canopies

    def sky(self, season: Season, phase: float):
        sky = season.color("sky")
        haze = season.color("haze")
        woods = season.color("woods")
        light = season.color("light")
        scene = mix(sky, haze, self.distance)
        hill = (self.hill * .64 + self.ridges * .33) * (.71 + .22 * (1 - season.warmth))
        scene = mix(scene, woods, hill)
        scene = mix(scene, woods, self.woodland)
        scene = mix(scene, woods * .67, self.treetop_shade)
        scene = mix(scene, haze, self.fog * .58)
        shine = (0.35 + 0.025 * np.sin(5 * phase)) * season.warmth + .012
        sway = .38 * np.sin(2 * phase + self.shaft_phases) + .16 * np.sin(5 * phase + self.shaft_phases)
        shafts = self.shafts + np.einsum("i,ijk->jk", sway, self.shaft_slopes)
        scene = mix(scene, light, np.clip(shine * shafts, 0, .47))
        aperture_light = mix(np.array([208, 248, 228]), light, .54)
        scene = mix(scene, aperture_light, np.clip(self.aperture * season.warmth * .89, 0, .95))
        scene += self.grain * 6
        return scene

    def meadow(self, scene, season: Season, phase: float, seat_x: float, seat_y: float):
        meadow = self.under_snow(season, "meadow")
        shade = self.under_snow(season, "shade")
        snowpack = self.snowpack + self.thaw_exposure * season.snow_melt
        snow = smoothstep(snowpack - .095, snowpack + .12, season.snow)
        wind = self.blade * (np.sin(7 * phase - X * .072 + Y * .14) * .035)
        highlights = .68 + self.grass * .52 + self.dapple * .09 + self.shore_lip * .09 + wind
        grass = meadow[:, None, None] * highlights
        dust = self.litter * season.litter_on_ground * .71
        grass = mix(grass, np.array([249, 153, 60]), dust)
        dapple = self.dapple + .11 * np.sin(3 * phase + self.dapple_phase)
        shape = self.shadow * (1.0 - snow * .74) * (1.0 - np.maximum(dapple - .53, 0) * .62)
        grass = mix(grass, shade[:, None, None] * (.67 + self.grass * .71), shape)
        grass = mix(grass, np.array([245, 184, 195]), self.flowers * season.bloom * .62)

        snow_base = mix(np.array([146, 171, 210]), np.array([255, 255, 255]),
                        np.clip(self.snow_light * 1.10 + self.snowpack * .18 - shape * .12, 0, 1))
        surface = mix(grass, snow_base, snow)
        seat_shadow = gaussian(seat_x + 3, seat_y + 13.6, 7.5, 1.03)
        shadow_color = mix(np.array([18, 33, 14]), np.array([102, 133, 167]), season.snow)
        surface = mix(surface, shadow_color, seat_shadow * (.34 + .14 * season.snow))
        return mix(scene, surface, self.ground)

    @staticmethod
    def under_snow(season: Season, name: str):
        dormant = np.asarray(getattr(AUTUMN, name))
        growing = np.asarray(getattr(SPRING, name))
        winter = np.asarray(getattr(WINTER, name))
        weights = season.palette_weights(name)
        growth = season.petals * 1.6
        if season.ground_weights is not None:
            growth = (weights[0] + weights[4]) * 2.8
        exposed = mix(dormant, growing, np.clip(growth, 0, 1))
        return season.color(name) + weights[3] * (exposed - winter)
