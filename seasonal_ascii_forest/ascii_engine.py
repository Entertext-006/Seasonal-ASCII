import numpy as np
from PIL import Image, ImageChops

WIDTH, HEIGHT = 240, 135
CELL = 8
VIDEO_SIZE = (WIDTH * CELL, HEIGHT * CELL)
PREVIEW_CELL = CELL // 2


class AsciiGrid:
    def __init__(self, cell: int = CELL):
        self.size = (WIDTH * cell, HEIGHT * cell)
        # A softly edged ink dot in each cell, with a darker CRT-like scan line.
        dot = np.array([
            [114, 145, 186, 220, 220, 186, 145, 114],
            [135, 174, 216, 236, 236, 216, 174, 135],
            [177, 220, 248, 252, 252, 248, 220, 177],
            [217, 243, 255, 255, 255, 255, 243, 217],
            [223, 246, 254, 253, 253, 254, 246, 223],
            [209, 241, 253, 255, 255, 253, 241, 209],
            [165, 211, 240, 248, 248, 240, 211, 165],
            [130, 165, 205, 232, 232, 205, 165, 130],
        ], dtype=np.uint8)
        glyph = Image.fromarray(dot).resize((cell, cell), Image.Resampling.BOX)
        self.ink = Image.fromarray(np.tile(np.asarray(glyph), (HEIGHT, WIDTH))).convert("RGB")

    def render(self, scene: Image.Image) -> Image.Image:
        pixels = scene.resize(self.size, Image.Resampling.NEAREST)
        return ImageChops.multiply(pixels, self.ink)
