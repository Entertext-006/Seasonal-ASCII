"""Season navigation positioned inside the native Windows caption."""

from ctypes import WINFUNCTYPE, WinDLL, byref, c_ssize_t, c_void_p, sizeof
from ctypes.wintypes import BOOL, DWORD, HANDLE, HWND, INT, LONG, RECT
from os import getpid
from tkinter import Canvas, Toplevel
from tkinter.font import Font

from .player_chrome import CAPTION, TEXT
from .transitions import ORDER

_EX_STYLE = -20
_OWNER = -8
_NO_ACTIVATE_TOOL_WINDOW = 0x08000080
_SHOW_WITHOUT_ACTIVATING = 0x0050
_KEEP_Z_ORDER = 0x0204
_CAPTION_BUTTON_BOUNDS = 5
_VISIBLE_FRAME_BOUNDS = 9
_MOVE_SIZE_START = 0x000A
_MOVE_SIZE_END = 0x000B

_MUTED = "#a2afa8"
_HOVER = "#26302a"
_SEASON_COLORS = {
    "summer": ("#284132", "#c9e4b0"),
    "autumn": ("#422f24", "#f5c39c"),
    "winter": ("#263948", "#c9e3f6"),
    "spring": ("#402d3a", "#f4cbe0"),
}

_MOVE_CALLBACK = WINFUNCTYPE(None, HANDLE, DWORD, HWND, LONG, LONG, DWORD, DWORD)


def _api(dll, name, result, *arguments):
    function = getattr(dll, name)
    function.argtypes = arguments
    function.restype = result
    return function


def _handle(widget):
    return int(str(widget.frame()), 0)


class TitleBarNavigation:
    def __init__(self, window, active, on_select):
        self.window = window
        self.active = active
        self.on_select = on_select
        self.scale = window.winfo_fpixels("1i") / 96
        self.normal_font = Font(window, family="Segoe UI", size=9)
        self.small_font = Font(window, family="Segoe UI", size=-10)
        self.compact_font = Font(window, family="Segoe UI", size=-9)
        self.bounds = []
        self.items = {}
        self.hover = None
        self.layout = None
        self.position = None
        self.mapped = False
        self.moving = False
        self.pending = False

        user = WinDLL("user32")
        dwm = WinDLL("dwmapi")
        ptr = "LongPtrW" if sizeof(c_void_p) == 8 else "LongW"
        self.get_style = _api(user, "GetWindow" + ptr, c_ssize_t, HWND, INT)
        self.set_style = _api(user, "SetWindow" + ptr, c_ssize_t, HWND, INT, c_ssize_t)
        self.get_rect = _api(user, "GetWindowRect", BOOL, HWND, c_void_p)
        self.set_pos = _api(user, "SetWindowPos", BOOL, HWND, HWND, INT, INT, INT, INT, DWORD)
        self.show_window = _api(user, "ShowWindow", BOOL, HWND, INT)
        self.get_attribute = _api(dwm, "DwmGetWindowAttribute", LONG, HWND, DWORD, c_void_p, DWORD)
        unhook_event = _api(user, "UnhookWinEvent", BOOL, HANDLE)
        watch_moves = _api(user, "SetWinEventHook", HANDLE, DWORD, DWORD, HANDLE, _MOVE_CALLBACK,
                           DWORD, DWORD, DWORD)

        self.owner = _handle(window)
        self.popup = Toplevel(window, background=CAPTION)
        self.popup.withdraw()
        self.popup.overrideredirect(True)
        self.canvas = Canvas(self.popup, background=CAPTION, borderwidth=0, highlightthickness=0, cursor="hand2")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Motion>", self._motion)
        self.canvas.bind("<Leave>", lambda _event: self._set_hover(None))
        self.canvas.bind("<ButtonRelease-1>", self._click)
        self.popup.update_idletasks()
        self.overlay = _handle(self.popup)
        self._attach()

        # Suppress the owned overlay during the native modal move/size loop.
        # Tk handles normal geometry and visibility notifications outside it.
        self.move_callback = _MOVE_CALLBACK(self._move_event)
        hook = watch_moves(_MOVE_SIZE_START, _MOVE_SIZE_END, None, self.move_callback, getpid(), 0, 0)
        if hook:
            def stop_watching(event):
                if event.widget is window:
                    unhook_event(hook)

            window.bind("<Destroy>", stop_watching, add="+")
        for event in ("<Configure>", "<Map>", "<Unmap>"):
            window.bind(event, self._window_changed, add="+")
        self._schedule()

    def _attach(self):
        self.set_style(self.overlay, _OWNER, self.owner)
        self.set_style(self.overlay, _EX_STYLE, self.get_style(self.overlay, _EX_STYLE) | _NO_ACTIVATE_TOOL_WINDOW)

    def _move_event(self, _hook, event, hwnd, _object, _child, _thread, _time):
        if hwnd != self.owner:
            return
        self.moving = event == _MOVE_SIZE_START
        if self.moving:
            self._hide()

    def _window_changed(self, event):
        if event.widget is self.window:
            self._schedule()

    def _schedule(self):
        if not self.pending:
            self.pending = True
            self.window.after_idle(self._sync)

    def _hide(self):
        self.show_window(self.overlay, 0)
        self.position = None

    def _sync(self):
        self.pending = False
        if self.moving or not self.window.winfo_viewable() or self.window.state() == "iconic":
            self._hide()
            return

        outer, visible, buttons = RECT(), RECT(), RECT()
        if (not self.get_rect(self.owner, byref(outer))
                or self.get_attribute(self.owner, _VISIBLE_FRAME_BOUNDS, byref(visible), sizeof(visible))
                or self.get_attribute(self.owner, _CAPTION_BUTTON_BOUNDS, byref(buttons), sizeof(buttons))
                or buttons.left <= 0):
            self._hide()
            return

        right = outer.left + buttons.left - round(8 * self.scale)
        client_left = self.window.winfo_rootx()
        left = client_left + self.normal_font.measure(self.window.title()) + round(49 * self.scale)
        font = self.normal_font
        widths = self._widths(font, 18)
        if left + sum(widths) > right:
            font = self.small_font
            widths = self._widths(font, 12)
        if left + sum(widths) > right:
            # At the smallest existing window size, use the caption text's
            # space while keeping the window icon and system buttons clear.
            left = client_left + round(20 * self.scale)
            widths = self._widths(font, 6)
            if left + sum(widths) > right:
                font = self.compact_font
                widths = self._widths(font, 4)

        top = max(visible.top, outer.top + buttons.top)
        bottom = min(self.window.winfo_rooty(), outer.top + buttons.bottom)
        height = min(round(24 * self.scale), bottom - top)
        width = sum(widths)
        if height < font.metrics("linespace") + 2 or left + width > right:
            self._hide()
            return
        top += (bottom - top - height) // 2
        geometry = (left, top, width, height)
        layout = (font, widths, height)
        if layout != self.layout:
            self._draw(font, widths, height)
            self.layout = layout
        if geometry != self.position:
            flags = _SHOW_WITHOUT_ACTIVATING | _KEEP_Z_ORDER
            if not self.mapped:
                self.popup.geometry(f"{width}x{height}")
                self.popup.deiconify()
                self.overlay = _handle(self.popup)
                self._attach()
                self.mapped = True
                flags = _SHOW_WITHOUT_ACTIVATING
            self.set_pos(self.overlay, None, *geometry, flags)
            self.position = geometry

    def _widths(self, font, padding):
        return tuple(font.measure(season.upper()) + round(padding * self.scale) for season in ORDER)

    def _draw(self, font, widths, height):
        self.canvas.delete("all")
        self.bounds.clear()
        self.items.clear()
        top = max(2, round(3 * self.scale))
        bottom = height - top
        radius = min(round(6 * self.scale), (bottom - top) / 2)
        left = 0
        for season, width in zip(ORDER, widths):
            right = left + width
            x0, x1 = left + 1, right - 1
            highlight = self.canvas.create_polygon(
                x0 + radius, top, x0 + radius, top, x1 - radius, top, x1 - radius, top,
                x1, top, x1, top + radius, x1, bottom - radius, x1, bottom,
                x1 - radius, bottom, x1 - radius, bottom, x0 + radius, bottom, x0 + radius, bottom,
                x0, bottom, x0, bottom - radius, x0, top + radius, x0, top,
                smooth=True,
            )
            label = self.canvas.create_text((left + right) / 2, height / 2 - 1, text=season.upper(), font=font)
            self.items[season] = (label, highlight)
            self.bounds.append((left, right, season))
            left = right
        self._paint()

    def _paint(self):
        for season, (label, highlight) in self.items.items():
            if season == self.active:
                background, foreground = _SEASON_COLORS[season]
            elif season == self.hover:
                background, foreground = _HOVER, TEXT
            else:
                background, foreground = "", _MUTED
            self.canvas.itemconfigure(highlight, fill=background)
            self.canvas.itemconfigure(label, fill=foreground)

    def set_active(self, season):
        if self.position is None and not self.moving:
            self._schedule()
        if season != self.active:
            self.active = season
            self._paint()

    def _hit(self, x):
        return next((season for left, right, season in self.bounds if left <= x < right), None)

    def _set_hover(self, season):
        if season != self.hover:
            self.hover = season
            self._paint()

    def _motion(self, event):
        self._set_hover(self._hit(event.x))

    def _click(self, event):
        season = self._hit(event.x)
        if season is not None and 0 <= event.y < self.canvas.winfo_height():
            self.set_active(season)
            self.on_select(season)
