"""One fixed landscape framing in the reference scene's coordinates."""

import numpy as np

from .ascii_engine import HEIGHT, WIDTH

WORLD_HEIGHT = 162
LEFT, RIGHT = -66, 135

# Keep the swing's width and the trunk's edge, opening the clearing between
# them and extending the willow, water, and shoreline off to the left.
_WORLD = np.array([-98, LEFT, -33, 0, 17, 45, 70, 92, 103, 115, RIGHT, 155])
_SCREEN = np.array([-26, 0, 25, 51, 68, 91, 110, 132, 162, 201, WIDTH - 1, 277])
_SLOPES = np.diff(_SCREEN) / np.diff(_WORLD)
_TANGENTS = np.r_[_SLOPES[0], 2 / (1 / _SLOPES[:-1] + 1 / _SLOPES[1:]), _SLOPES[-1]]
_SAMPLES = np.linspace(_WORLD[0], _WORLD[-1], 2049)
_i = np.clip(np.searchsorted(_WORLD, _SAMPLES, side="right") - 1, 0, len(_WORLD) - 2)
_dx = _WORLD[_i + 1] - _WORLD[_i]
_u = (_SAMPLES - _WORLD[_i]) / _dx
_CURVE = (
    (2 * _u**3 - 3 * _u**2 + 1) * _SCREEN[_i]
    + (_u**3 - 2 * _u**2 + _u) * _TANGENTS[_i] * _dx
    + (-2 * _u**3 + 3 * _u**2) * _SCREEN[_i + 1]
    + (_u**3 - _u**2) * _TANGENTS[_i + 1] * _dx
)


def screen_x(world_x):
    return np.interp(world_x, _SAMPLES, _CURVE)


def screen_y(world_y):
    return world_y * HEIGHT / WORLD_HEIGHT


ROW, COLUMN = np.indices((HEIGHT, WIDTH))
Y = ROW.astype(np.float32) * (WORLD_HEIGHT / HEIGHT)
X = np.interp(COLUMN, _CURVE, _SAMPLES).astype(np.float32)
