"""Colors and icon for the live player's window chrome."""

import sys

CAPTION = "#171b19"
SEASON_BACKGROUND = "#141c18"
BORDER = "#37463e"
TEXT = "#e3ece7"


def _set_forest_icon(window):
    from PIL import Image, ImageDraw, ImageTk

    icon = Image.new("RGBA", (64, 64))
    draw = ImageDraw.Draw(icon)
    draw.rounded_rectangle((2, 2, 61, 61), radius=14, fill="#172820", outline="#426353", width=3)
    draw.rectangle((29, 38, 34, 47), fill="#a7886c")
    draw.polygon(((32, 10), (44, 25), (38, 25), (49, 39), (15, 39), (26, 25), (20, 25)),
                 fill="#b7d8ab")
    draw.rounded_rectangle((12, 48, 52, 52), radius=2, fill="#73c2b6")

    photos = [
        ImageTk.PhotoImage(icon.resize((size, size), Image.Resampling.LANCZOS), master=window)
        for size in (64, 32, 16)
    ]
    window.iconphoto(True, *photos)


def style_title_bar(window):
    _set_forest_icon(window)
    if sys.platform != "win32":
        return

    from ctypes import WinDLL, byref, c_void_p, sizeof
    from ctypes.wintypes import DWORD, HWND, LONG

    try:
        set_attribute = WinDLL("dwmapi").DwmSetWindowAttribute
    except (AttributeError, OSError):
        return
    set_attribute.argtypes = (HWND, DWORD, c_void_p, DWORD)
    set_attribute.restype = LONG
    handle = int(str(window.frame()), 0)

    def apply(attribute, value):
        data = DWORD(value)
        set_attribute(handle, attribute, byref(data), sizeof(data))

    apply(20, 1)  # DWMWA_USE_IMMERSIVE_DARK_MODE
    for attribute, color in ((34, BORDER), (35, CAPTION), (36, TEXT)):
        red, green, blue = bytes.fromhex(color[1:])
        apply(attribute, red | (green << 8) | (blue << 16))
