import numpy as np
from PIL import Image

from .ascii_engine import HEIGHT, WIDTH
from .projection import X, Y


def noise(rng: np.random.Generator, columns: int, rows: int) -> np.ndarray:
    samples = rng.integers(0, 256, (rows, round(columns * 1.60)), dtype=np.uint8)
    image = Image.fromarray(samples).resize((WIDTH, HEIGHT), Image.Resampling.BICUBIC)
    return np.asarray(image, dtype=np.float32) / 255.0


def mix(first, second, amount):
    """Blend RGB planes with a scalar or a two-dimensional coverage mask."""
    first = np.asarray(first, dtype=np.float32)
    second = np.asarray(second, dtype=np.float32)
    amount = np.asarray(amount, dtype=np.float32)
    if amount.ndim:
        if first.ndim == 1:
            first = first[:, None, None]
        if second.ndim == 1:
            second = second[:, None, None]
    return first + (second - first) * amount


def gaussian(x, y, width, height):
    return np.exp(-0.5 * (((X - x) / width) ** 2 + ((Y - y) / height) ** 2))


def light_shafts():
    shafts, slopes, phases = [], [], []
    for start, tilt, spread, intensity in (
        (-38, .37, 2.3, .34), (13, .45, 1.7, .41),
        (61, 0.17, 0.8, 0.71), (65, 0.26, 1.8, 1.0),
        (68, 0.55, 2.4, 0.91), (77, 0.53, 1.5, 0.55),
    ):
        midline = start + (Y - 22.0) * tilt
        width = spread + Y * .011
        distance = X - midline
        shaft = intensity * np.exp(-.5 * (distance / width) ** 2 - ((Y - 26.0) / 45.0) ** 2)
        shafts.append(shaft)
        slopes.append(shaft * distance * (Y - 22.0) * .020 / width**2)
        phases.append(start)
    return np.sum(shafts, axis=0), np.stack(slopes), np.array(phases, dtype=np.float32)


def cast_shadow(texture: np.ndarray) -> np.ndarray:
    rows = (118, 121, 124, 127, 132, 139, 146, 153, 162)
    left = np.interp(Y, rows, (115, 86, 71, 47, 41, 27, 16, 13, -2))
    right = np.interp(Y, rows, (119, 124, 114, 119, 116, 110, 103, 97, 93))
    edge = (texture - .5) * 16
    shape = np.minimum(X - left, right - X) + edge
    shape = np.minimum(shape, (Y - 117.5) * 1.85 + edge * .65)
    for cx, cy, width, height in (
        (116, 151, 14, 4.9), (135, 137, 10, 6), (110, 161, 17, 4.4), (-36, 161, 30, 9),
    ):
        island = (1.0 - ((X - cx + np.sin(Y * .27) * 2.2) / width) ** 2
                  - ((Y - cy + np.sin(X * .16) * 1.1) / height) ** 2) * 8 + edge * .74
        shape = np.maximum(shape, island)
    return np.clip((shape + 2.3) * .145, 0.0, 0.97)
