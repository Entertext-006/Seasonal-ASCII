"""Local colors for the live player's window chrome."""

import sys

CAPTION = "#171b19"
SEASON_BACKGROUND = "#141c18"
BORDER = "#37463e"
TEXT = "#e3ece7"


def style_title_bar(window):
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
