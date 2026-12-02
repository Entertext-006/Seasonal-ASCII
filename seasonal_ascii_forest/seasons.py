from dataclasses import dataclass
from typing import NamedTuple

import numpy as np

REFERENCE_DURATION = 21.0


def smoothstep(start, end, value):
    fraction = np.clip((value - start) / (end - start), 0.0, 1.0)
    return fraction * fraction * (3.0 - 2.0 * fraction)


class Palette(NamedTuple):
    sky: tuple[int, int, int]
    haze: tuple[int, int, int]
    woods: tuple[int, int, int]
    water: tuple[int, int, int]
    ripple: tuple[int, int, int]
    light: tuple[int, int, int]
    meadow: tuple[int, int, int]
    shade: tuple[int, int, int]
    foliage_dark: tuple[int, int, int]
    foliage_mid: tuple[int, int, int]
    foliage_lit: tuple[int, int, int]


SUMMER = Palette(
    (122, 167, 144), (79, 124, 115), (24, 56, 45), (29, 122, 124),
    (108, 200, 199), (244, 255, 228), (200, 233, 79), (22, 46, 17),
    (10, 29, 13), (58, 100, 27), (218, 246, 99),
)
GOLD = Palette(
    (160, 163, 127), (105, 121, 96), (36, 56, 42), (25, 106, 113),
    (99, 179, 160), (255, 241, 177), (230, 224, 78), (41, 47, 16),
    (34, 23, 12), (135, 87, 26), (255, 230, 88),
)
AUTUMN = Palette(
    (139, 157, 133), (97, 125, 105), (39, 57, 40), (29, 111, 120),
    (101, 184, 163), (255, 231, 166), (246, 208, 67), (47, 49, 18),
    (40, 13, 10), (157, 53, 16), (255, 166, 60),
)
WINTER = Palette(
    (220, 238, 252), (131, 154, 179), (57, 69, 91), (57, 71, 94),
    (147, 168, 194), (222, 239, 252), (226, 240, 249), (182, 206, 232),
    (44, 31, 21), (76, 63, 45), (142, 138, 107),
)
SPRING = Palette(
    (161, 192, 170), (91, 137, 124), (34, 67, 54), (24, 110, 120),
    (97, 187, 186), (240, 253, 216), (203, 236, 91), (32, 57, 22),
    (19, 41, 16), (72, 113, 30), (224, 246, 122),
)

PALETTES = (SUMMER, GOLD, AUTUMN, WINTER, SPRING)
PaletteWeights = tuple[float, ...]
COLORS = {
    field: np.asarray([getattr(palette, field) for palette in PALETTES], dtype=np.float32)
    for field in Palette._fields
}


@dataclass(frozen=True, slots=True)
class Season:
    name: str
    warmth: float
    foliage: float
    snow: float
    flakes: float
    leaves: float
    petals: float
    bloom: float
    weights: PaletteWeights
    foliage_weights: PaletteWeights | None = None
    ground_weights: PaletteWeights | None = None
    water_weights: PaletteWeights | None = None
    leaf_visibility: float = 1.0
    branch_visibility: float | None = None
    branch_snow: float | None = None
    snow_melt: float = 0.0
    leaf_litter: float | None = None

    def palette_weights(self, field: str) -> PaletteWeights:
        if field.startswith("foliage_"):
            return self.foliage_weights or self.weights
        if field in ("meadow", "shade"):
            return self.ground_weights or self.weights
        if field in ("water", "ripple"):
            return self.water_weights or self.weights
        return self.weights

    def color(self, field: str) -> np.ndarray:
        return np.asarray(self.palette_weights(field), dtype=np.float32) @ COLORS[field]

    @property
    def exposed_branches(self) -> float:
        return 1.0 - self.foliage if self.branch_visibility is None else self.branch_visibility

    @property
    def snow_on_branches(self) -> float:
        if self.branch_snow is None:
            return min(1.0, max(0.0, self.snow * 1.5 - .22))
        return self.branch_snow

    @property
    def litter_on_ground(self) -> float:
        return self.leaves if self.leaf_litter is None else self.leaf_litter


FIXED = {
    "summer": Season("summer", 1, 1, 0, 0, 0, 0, 0, (1, 0, 0, 0, 0)),
    "autumn": Season("autumn", 1, .86, 0, 0, 1, 0, 0, (0, .18, .82, 0, 0)),
    "winter": Season("winter", 0, 0, 1, 1, 0, 0, 0, (0, 0, 0, 1, 0), leaf_visibility=0.0),
    "spring": Season("spring", .91, .97, 0, 0, 0, .86, 1, (0, 0, 0, 0, 1)),
}


def season_at(elapsed: float, duration: float = REFERENCE_DURATION, fixed: str | None = None) -> Season:
    if fixed is not None:
        return FIXED[fixed]
    t = REFERENCE_DURATION * ((elapsed % duration) / duration)
    gold = float(smoothstep(5.32, 6.30, t))
    orange = float(smoothstep(6.05, 7.24, t))
    cold = float(smoothstep(12.30, 14.65, t))
    thaw = float(smoothstep(18.87, 20.45, t))
    summer = float(smoothstep(20.46, 21.00, t))
    fall = float(smoothstep(8.15, 13.60, t))
    foliage = 1.0 - fall * (1.0 - float(smoothstep(19.02, 20.59, t)))
    snow = float(smoothstep(13.43, 14.92, t) - smoothstep(19.36, 20.77, t))
    flakes = float(smoothstep(13.23, 15.27, t) - smoothstep(19.54, 20.45, t))
    leaves = float(smoothstep(5.48, 7.15, t) - smoothstep(12.32, 14.20, t))
    petals = float(smoothstep(19.38, 20.03, t) - smoothstep(20.45, 21.00, t))
    bloom = float(smoothstep(19.42, 20.19, t)) * (1 - summer)
    warm = (1.0 - cold) + cold * thaw
    weights = (
        (1.0 - gold) * (1.0 - cold) + cold * thaw * summer,
        gold * (1.0 - orange) * (1.0 - cold),
        gold * orange * (1.0 - cold),
        cold * (1.0 - thaw),
        cold * thaw * (1.0 - summer),
    )
    name = ("summer" if t < 5.58 else "autumn" if t < 13.65 else
            "winter" if t < 19.40 else "spring")
    return Season(name, warm, foliage, snow, flakes, leaves, petals, bloom, weights)
