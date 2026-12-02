from dataclasses import dataclass
from math import pi, sin, sqrt, cos

import numpy as np
from PIL import Image, ImageDraw

from .projection import screen_x, screen_y
from .tree import ROPE_ANCHORS

_LEFT_ANCHOR, _RIGHT_ANCHOR = (point[0] for point in ROPE_ANCHORS)
_LEFT_EDGE = screen_x(_LEFT_ANCHOR)
_SCALE_X = (screen_x(_RIGHT_ANCHOR) - _LEFT_EDGE) / (_RIGHT_ANCHOR - _LEFT_ANCHOR)


def project_swing_point(x, y):
    return _LEFT_EDGE + (x - _LEFT_ANCHOR) * _SCALE_X, screen_y(y)

@dataclass(frozen=True, slots=True)
class SwingPose:
    left: tuple[float, float]
    right: tuple[float, float]

    @property
    def center(self):
        return (self.left[0] + self.right[0]) / 2, (self.left[1] + self.right[1]) / 2


def pendulum(elapsed: float, duration: float) -> SwingPose:
    natural_period = 2 * pi * sqrt(1.95 / 9.81)
    cycles = max(1, round(duration / natural_period))
    phase = 2 * pi * elapsed / duration
    release = .076 + .008 * cos(phase * 2)
    angle = release * sin(cycles * phase + 2.24)
    displacement = 78 * sin(angle)
    ends = []
    for index, (x, y) in enumerate(ROPE_ANCHORS):
        length = 112.45 - y
        ends.append((x + displacement, y + sqrt(length**2 - displacement**2) + index * .18))
    return SwingPose(*ends)


def draw_swing(scene: Image.Image, pose: SwingPose, snow: float) -> None:
    scale = 5
    x0, y0 = int(screen_x(58)), int(screen_y(29))
    width = int(screen_x(105)) - x0
    height = int(screen_y(118)) - y0
    layer = Image.new("RGBA", (width * scale, height * scale))
    pen = ImageDraw.Draw(layer)
    def point(x, y):
        column, row = project_swing_point(x, y)
        return round((column - x0) * scale), round((row - y0) * scale)

    for (ax, ay), (x, y) in zip(ROPE_ANCHORS, (pose.left, pose.right)):
        pen.line([point(ax + .12, ay), point(x + .12, y)], fill=(58, 48, 25, 206), width=5)
        pen.line([point(ax, ay), point(x, y)], fill=(198, 172, 119, 239), width=3)
        pen.line([point(ax, ay), point(ax - .13, ay + 3.5)], fill=(218, 192, 139, 255), width=4)
        pen.ellipse([point(x - .37, y - 1.5), point(x + .48, y + .35)], fill=(215, 188, 127, 255))

    lx, ly = pose.left
    rx, ry = pose.right
    pen.polygon([point(lx - 2.6, ly), point(rx + 2.8, ry), point(rx + 3.5, ry + 1.8),
                 point(lx - 3.0, ly + 1.8)], fill=(111, 75, 40, 255))
    pen.line([point(lx - 2.7, ly + .55), point(rx + 3.0, ry + .55)],
             fill=(178, 136, 80, 255), width=5)
    pen.line([point(lx - 2.7, ly), point(rx + 2.8, ry)], fill=(224, 185, 119, 255), width=3)
    if snow > .02:
        pen.line([point(lx - 2.5, ly + .04), point(rx + 2.8, ry + .04)],
                 fill=(231, 243, 248, int(np.clip(snow * 255, 0, 255))), width=7)
    layer = layer.resize((width, height), Image.Resampling.BOX)
    scene.paste(layer, (x0, y0), layer)
