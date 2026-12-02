import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .ascii_engine import HEIGHT, WIDTH
from .lighting import gaussian, mix, noise
from .projection import COLUMN, LEFT, RIGHT, ROW, X, Y, screen_x, screen_y
from .seasons import Season

# The two main boughs and the rope anchors share the same world coordinates.
ROPE_ANCHORS = ((70.0, 32.7), (92.0, 35.7))
UPPER = [(125, 29), (112, 19), (97, 11), (84, 7), (70, 4.1), (55, 3.0),
         (39, 4.0), (24, 4.1), (10, 4.7), (-3, 5.5)]
ARCH = [(123, 59), (113, 49), (102, 41), (92, 36), (81, 33), (70, 32.3),
        (56, 32.8), (43, 33.6), (31, 35.2), (19, 39.5), (8, 44.5), (-3, 52.3)]
LEFT_ARCH = [(12, 43), (0, 49), (-15, 51), (-31, 54), (-44, 58), (-61, 63), (-77, 64)]
LEFT_UPPER = [(20, 4.1), (6, 4.3), (-15, 5.5), (-32, 5.9), (-51, 7.4), (-73, 7)]


def _curve(points):
    """Interpolate branch joints with a Catmull–Rom spline."""
    path = np.asarray([points[0], *points, points[-1]], dtype=np.float32)
    u = np.linspace(0, 1, 9, endpoint=False, dtype=np.float32)[:, None]
    parts = []
    for a, b, c, d in zip(path, path[1:], path[2:], path[3:]):
        parts.append(0.5 * ((2 * b) + (-a + c) * u + (2*a - 5*b + 4*c - d) * u**2
                            + (-a + 3*b - 3*c + d) * u**3))
    return np.concatenate([*parts, path[-1:]])


def _branch(pen, points, start, end, scale):
    center = _curve(points)
    tangent = np.gradient(center, axis=0)
    normal = tangent[:, ::-1] * (-1, 1)
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 0.001)
    taper = np.linspace(1.0, 0.0, len(center))[:, None]
    radius = (end + (start - end) * taper ** 1.65) * 0.5
    contour = np.concatenate((center + normal * radius, (center - normal * radius)[::-1]))
    _polygon(pen, contour, scale)


def _polygon(pen, points, scale):
    x, y = points.T
    projected = np.column_stack((screen_x(x), screen_y(y))) * scale
    pen.polygon([tuple(point) for point in projected], fill=255)


def _wood_mask(rng):
    scale = 4
    canvas = Image.new("L", (WIDTH * scale, HEIGHT * scale))
    pen = ImageDraw.Draw(canvas)
    silhouette = _curve([
        (123, -15), (121, -2), (119, 12), (118, 27), (116.5, 40), (116.2, 54),
        (115.4, 69), (115.7, 86), (114.9, 104), (114.0, 114), (112.6, 119),
        (109.1, 126), (111.0, 128.3), (114, 126.8), (116.9, 129.0), (120.2, 126.8),
        (126.0, 126.5), (129, 128.8), (132, 127.4), (141, 129.5), (149, 127), (149, -16),
    ])
    _polygon(pen, silhouette, scale)
    _branch(pen, UPPER, 10, 1.15, scale)
    _branch(pen, ARCH, 9.1, 1.05, scale)
    _branch(pen, LEFT_UPPER, 1.56, .58, scale)
    _branch(pen, LEFT_ARCH, 2.12, .46, scale)

    smaller = [
        ([(-21, 52), (-27, 58), (-35, 63), (-37, 76)], 1.7),
        ([(-41, 57), (-45, 62), (-48, 67), (-52, 70)], 1.4),
        ([(-7, 51), (-13, 46), (-24, 45), (-31, 39)], 1.5),
        ([(-31, 6), (-34, 13), (-37, 18), (-44, 21)], 1.5),
        ([(106, 44), (106, 33), (109, 25), (114, 20)], 1.6),
        ([(11, 43), (6, 50), (2, 53), (-1, 63)], 1.7),
        ([(19, 39), (13, 44), (9, 54), (8, 63)], 1.6),
        ([(38, 34), (32, 40), (27, 46), (24, 54), (22, 58)], 2.0),
        ([(48, 33), (46, 41), (43, 46), (45, 56)], 1.8),
        ([(62, 32), (61, 37), (62, 43), (61, 47)], 1.2),
        ([(82, 33), (79, 26), (74, 21), (74, 16), (72, 11)], 1.9),
        ([(88, 34), (85, 27), (85, 21), (91, 15), (95, 11)], 2.0),
        ([(91, 35), (91, 27), (95, 23), (98, 18)], 2.1),
        ([(100, 41), (102, 33), (104, 25), (104, 18)], 1.7),
        ([(14, 5), (9, 9), (4, 13), (2, 17)], 1.2),
        ([(32, 4), (27, 8), (24, 14), (24, 19)], 1.5),
        ([(46, 4), (45, 10), (46, 16), (44, 20)], 1.5),
        ([(64, 4), (62, 10), (59, 17), (60, 23), (56, 28)], 1.2),
    ]
    for points, width in smaller:
        _branch(pen, points, width, 0.22, scale)
        for x, y in points[1:-1]:
            dx = rng.uniform(-7, 6)
            dy = rng.uniform(-7, 8)
            _branch(pen, [(x, y), (x + dx * 0.65, y + dy * 0.34), (x + dx, y + dy)],
                    width * 0.52, 0.14, scale)

    for offset in range(64):
        x = float(rng.uniform(LEFT - 4, 51) if offset % 4 else rng.uniform(84, 114))
        if x < 0:
            group = LEFT_ARCH if offset % 6 else LEFT_UPPER
        else:
            group = ARCH if offset % 6 else UPPER
        y = float(np.interp(x, [p[0] for p in group[::-1]], [p[1] for p in group[::-1]]))
        long_vine = x < 53 and (group is ARCH or group is LEFT_ARCH)
        length = rng.uniform(12, 49) if long_vine else rng.uniform(4, 20)
        sway = rng.uniform(-3.8, 2.7)
        _branch(pen, [(x, y), (x + sway * .5, y + length * .26), (x + sway, y + length * .7),
                      (x + sway * .65, y + length)], rng.uniform(.37, .83), .12, scale)
    return canvas.resize((WIDTH, HEIGHT), Image.Resampling.BOX)


class Tree:
    def __init__(self, rng):
        shape = _wood_mask(rng)
        self.wood = np.asarray(shape, dtype=np.float32) / 255.0
        inner = np.asarray(shape.filter(ImageFilter.MinFilter(5)), dtype=np.float32) / 255
        bent = X + .46 * np.sin(Y * .16) + 1.8 * noise(rng, 9, 12)
        ridge = np.sin(bent * 3.4 + 0.045 * Y)
        grain = noise(rng, 84, 30) * .42 + noise(rng, 39, 15) * .39 + noise(rng, 29, 77) * .19
        edge = np.clip(self.wood - inner, 0, 1)
        bark = .034 + .23 * grain + .082 * ridge + .45 * edge
        bark += .19 * gaussian(117, 44, 4, 53) + .26 * gaussian(114, 119, 2.6, 14)
        bark += .14 * gaussian(128, 75, 4, 22) + .19 * gaussian(122, 15, 3, 24)
        self.bark = mix(np.array([8, 6, 4]), np.array([66, 48, 33]), bark)
        dust = noise(rng, 69, 43)
        below = np.roll(self.wood, -1, axis=0)
        above = np.roll(self.wood, 1, axis=0)
        self.frost = np.clip(.89 * below + .71 * self.wood - 1.62 * above, 0.0, 1.0)
        self.frost *= (Y < 76) * (X < 122) * (.32 + .66 * dust)

        coarse = noise(rng, 11, 15)
        clusters = noise(rng, 25, 29)
        detail = noise(rng, 81, 94)
        grain = rng.random((HEIGHT, WIDTH), dtype=np.float32)
        outline = np.interp(
            X, [-71, -59, -47, -35, -23, -12, 0, 8, 19, 29, 40, 50, 59, 66, 73, 86, 96, 105, 114, 123, 134],
            [46, 46, 49, 54, 56, 50, 48, 54, 57, 55, 50, 43, 36, 34, 36, 37, 42, 48, 43, 35, 33],
        )
        leafiness = (coarse - .5) * 19 + (clusters - .5) * 9 + (detail - .5) * 4
        edge = outline - Y + leafiness
        crown = np.clip(edge * 0.36 + 0.42 + (detail - 0.5) * 0.8, 0.0, 1.0)
        rim = np.exp(-0.5 * ((edge - 2.1) / 3.4) ** 2) * (0.28 + 0.39 * coarse + 0.29 * detail)

        curtain, curtain_lit = self._willow(rng, outline)
        self.density = np.maximum(crown, curtain)
        self.rank = np.clip(0.42 * clusters + 0.36 * grain + 0.22 * coarse, 0.01, 0.99)
        value = -.012 + 0.43 * coarse + 0.27 * clusters + 0.28 * detail
        value += rim * .44 + .26 * curtain_lit
        for cx, cy, rx, ry, power in (
            (-56, 37, 11, 11, .25), (-34, 25, 10, 6, .54), (-24, 50, 11, 5, .26),
            (-53, 16, 17, 8, -.39), (-20, 40, 10, 7, -.23), (-13, 14, 13, 9, -.28),
            (3, 27, 10, 5, .67), (28, 20, 7, 6, .59), (17, 52, 9, 8, .48),
            (41, 50, 13, 5, .46), (58, 28, 8, 6, .22), (79, 17, 7, 6, .21),
            (105, 0, 9, 4, .34), (111, 34, 17, 6, .16), (34, 0, 8, 6, .18),
            (22, 33, 15, 7, -.44), (57, 11, 10, 10, -.37), (107, 16, 13, 7, -.40),
            (118, 23, 7, 6, -.20),
        ):
            value += gaussian(cx, cy, rx, ry) * power
        value += (grain - 0.5) * 0.28
        self.leaf_value = np.clip(value, 0.03, .79) + .21 * (
            1 - np.exp(-4.1 * np.maximum(value - .79, 0))
        )
        gaps = 1.15 * gaussian(0, 27, 9.3, 4.9) + .97 * gaussian(27, 21, 5.0, 5.4)
        gaps += .88 * gaussian(-34, 24, 8.0, 5.5) + .63 * gaussian(-65, 7, 9, 4.5)
        gaps += .62 * gaussian(104, -1, 7.8, 3.2)
        gaps = np.clip((gaps + (clusters - .55) * .64 - .36) * 1.38, 0, .97)
        self.clearings = np.maximum(gaps, np.clip((value - 0.83) * .94, 0, .18)) * crown
        self.front_trunk = self.wood * np.clip((X - 120.2 + (clusters - .5) * 6) / 8, 0, 1)
        self.branch_cover = self.wood * (Y < 76) * (X < 116)
        bud_groves = (.39 * gaussian(-29, 43, 18, 9) + .71 * gaussian(19, 49, 21, 10)
                      + .53 * gaussian(106, 33, 12, 8) + .14 * rim)
        self.buds = np.clip((clusters * .41 + detail * .35 + grain * .24
                             + bud_groves * .33 - .68) * 4.1, 0, 1)
        self.pink = mix(np.array([230, 137, 175]), np.array([255, 247, 235]), detail**1.3)
        self.autumn_gold = np.clip((clusters * .7 + coarse * .3 - .46) * 2.8, 0, 1)
        self.wind = (0.04 + Y / 145) * (np.maximum(curtain, 0.12) + 0.18)

    @staticmethod
    def _willow(rng, outline):
        curtain = np.zeros_like(X)
        light = np.zeros_like(X)
        for mid, spread, strands, tip in ((-57, 8, 14, 97), (-35, 6, 14, 90), (-15, 7, 17, 90),
                                          (4, 7, 12, 95), (15, 6, 18, 103), (30, 7, 19, 96),
                                          (43, 5, 13, 88), (51, 4, 7, 77), (105, 5, 13, 64)):
            for _ in range(strands):
                x = float(np.clip(rng.normal(mid, spread), LEFT, RIGHT))
                index = round(screen_x(x))
                start = outline[0, index] - rng.uniform(4, 13)
                end = tip + rng.uniform(-24, 5)
                depth = np.clip((Y - start) / (end - start), 0, 1)
                center = x + depth * rng.uniform(-4, 2) + np.sin(Y * .25 + x) * .58
                width = rng.uniform(.61, 1.51) * (1.0 - .54 * depth)
                stem = np.clip(1.2 - np.abs(X - center) / width, 0, 1)
                stem *= (Y >= start) & (Y <= end)
                flutter = rng.random((HEIGHT, 1), dtype=np.float32) * .51 + .49
                curtain = np.maximum(curtain, stem * flutter)
                light = np.maximum(light, stem * rng.uniform(.36, .99))
        return curtain, light

    def draw(self, scene, season: Season, phase: float):
        scene = mix(scene, self.bark, self.wood)
        scene = mix(scene, np.array([220, 234, 242]), self.frost * season.snow_on_branches * .90)
        if season.foliage <= 0.001:
            return scene

        offset = self.wind * (np.sin(phase + Y * .16) + .56 * np.sin(2 * phase + X * .14))
        sample_x = np.clip(COLUMN + offset, 0, WIDTH - 1)
        low = sample_x.astype(np.intp)
        high = np.minimum(low + 1, WIDTH - 1)
        blend = (sample_x - low).astype(np.float32)

        coverage = np.clip((season.foliage * 1.17 - self.rank) * 8.0, 0, 1)
        opacity = coverage * self.density * (1.0 - self.clearings)
        alpha = opacity[ROW, low] * (1 - blend) + opacity[ROW, high] * blend
        alpha *= (1 - self.front_trunk) * season.leaf_visibility
        reveal = max(0.0, season.exposed_branches - (1.0 - season.foliage))
        if reveal > 0:
            alpha *= 1 - self.branch_cover * reveal * .65
        v = self.leaf_value[ROW, low] * (1 - blend) + self.leaf_value[ROW, high] * blend
        dark, mid, lit = (season.color(slot) for slot in ("foliage_dark", "foliage_mid", "foliage_lit"))
        color = mix(dark, mid, np.clip(v * 2.2, 0, 1))
        color = mix(color, lit, np.clip((v - .42) * 1.74, 0, 1) ** 1.12)
        gold = self.autumn_gold * np.clip((v - .49) * 1.8, 0, 1)
        foliage_weights = season.palette_weights("foliage_lit")
        color = mix(color, np.array([255, 208, 77]), gold * (foliage_weights[1] + foliage_weights[2]) * .44)
        bud = self.buds[ROW, low] * (1 - blend) + self.buds[ROW, high] * blend
        color = mix(color, self.pink, bud * season.bloom * .84)
        return mix(scene, color, alpha)
