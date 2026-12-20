"""Theme-aware colours for light and dark system appearance.

The functions pick a colour variant at call time because the system
appearance can only be queried once a ``wx.App`` exists.
"""

import wx


def is_dark_mode() -> bool:
    """Return True when the system uses a dark appearance."""
    return wx.SystemSettings.GetAppearance().IsDark()


def _pick(light: wx.Colour, dark: wx.Colour) -> wx.Colour:
    return wx.Colour(dark) if is_dark_mode() else wx.Colour(light)


# -- Status text ---------------------------------------------------------------
# Text drawn on the normal window background. The dark variants are lighter so
# they stay readable on a dark background.


def ok_text_colour() -> wx.Colour:
    return _pick(wx.Colour(0, 140, 0), wx.Colour(90, 210, 90))


def warning_text_colour() -> wx.Colour:
    return _pick(wx.Colour(220, 160, 0), wx.Colour(240, 180, 40))


def error_text_colour() -> wx.Colour:
    return _pick(wx.Colour(220, 0, 0), wx.Colour(255, 100, 100))


def dim_text_colour() -> wx.Colour:
    """Secondary text such as notes and hints."""
    return wx.SystemSettings.GetColour(wx.SYS_COLOUR_GRAYTEXT)


def link_text_colour() -> wx.Colour:
    return _pick(wx.Colour(0, 0, 238), wx.Colour(120, 170, 255))


# -- Highlight backgrounds -----------------------------------------------------
# Backgrounds used to flag a control. The dark variants are dark so that the
# theme's light text stays readable on top of them.


def error_background_colour() -> wx.Colour:
    return _pick(wx.Colour("pink"), wx.Colour(110, 35, 40))


def success_background_colour() -> wx.Colour:
    return _pick(wx.Colour(wx.GREEN), wx.Colour(35, 100, 45))


def attention_background_colour() -> wx.Colour:
    """Background for rows that need attention, such as incomplete entries."""
    return _pick(wx.Colour(255, 220, 100), wx.Colour(95, 75, 20))


# -- Main window header --------------------------------------------------------


def header_background_colour() -> wx.Colour:
    return _pick(wx.Colour(wx.LIGHT_GREY), wx.Colour(55, 58, 63))


def header_text_colour() -> wx.Colour:
    return _pick(wx.Colour(wx.BLACK), wx.Colour(235, 235, 235))
