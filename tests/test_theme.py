from unittest.mock import patch

import pytest
import wx

from utils import theme

_THEMED_COLOURS = [
    theme.ok_text_colour,
    theme.warning_text_colour,
    theme.error_text_colour,
    theme.link_text_colour,
    theme.error_background_colour,
    theme.success_background_colour,
    theme.attention_background_colour,
    theme.header_background_colour,
    theme.header_text_colour,
]


def _luminance(colour: wx.Colour) -> float:
    """Relative luminance as defined by WCAG 2."""

    def channel(value: int) -> float:
        c = value / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return (
        0.2126 * channel(colour.Red())
        + 0.7152 * channel(colour.Green())
        + 0.0722 * channel(colour.Blue())
    )


def _contrast(a: wx.Colour, b: wx.Colour) -> float:
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


_DARK_WINDOW = wx.Colour(20, 22, 24)
_DARK_TEXT = wx.Colour(252, 252, 252)
_LIGHT_WINDOW = wx.Colour(255, 255, 255)
_LIGHT_TEXT = wx.Colour(0, 0, 0)


@pytest.mark.parametrize("func", _THEMED_COLOURS)
def test_light_and_dark_variants_differ(wx_app, func):
    with patch("utils.theme.is_dark_mode", return_value=False):
        light = func()
    with patch("utils.theme.is_dark_mode", return_value=True):
        dark = func()
    assert light != dark


def test_light_variants_keep_existing_colours(wx_app):
    with patch("utils.theme.is_dark_mode", return_value=False):
        assert theme.ok_text_colour() == wx.Colour(0, 140, 0)
        assert theme.warning_text_colour() == wx.Colour(220, 160, 0)
        assert theme.error_text_colour() == wx.Colour(220, 0, 0)
        assert theme.error_background_colour() == wx.Colour("pink")
        assert theme.success_background_colour() == wx.Colour(wx.GREEN)
        assert theme.header_background_colour() == wx.Colour(wx.LIGHT_GREY)


@pytest.mark.parametrize(
    "func",
    [
        theme.ok_text_colour,
        theme.warning_text_colour,
        theme.error_text_colour,
        theme.link_text_colour,
    ],
)
def test_dark_text_colours_are_readable_on_dark_window(wx_app, func):
    with patch("utils.theme.is_dark_mode", return_value=True):
        assert _contrast(func(), _DARK_WINDOW) >= 4.5


@pytest.mark.parametrize(
    "func",
    [
        theme.error_background_colour,
        theme.success_background_colour,
        theme.attention_background_colour,
    ],
)
def test_dark_backgrounds_keep_theme_text_readable(wx_app, func):
    with patch("utils.theme.is_dark_mode", return_value=True):
        assert _contrast(func(), _DARK_TEXT) >= 4.5


@pytest.mark.parametrize(
    "func",
    [
        theme.error_background_colour,
        theme.success_background_colour,
        theme.attention_background_colour,
    ],
)
def test_light_backgrounds_keep_theme_text_readable(wx_app, func):
    with patch("utils.theme.is_dark_mode", return_value=False):
        assert _contrast(func(), _LIGHT_TEXT) >= 4.5


@pytest.mark.parametrize("dark", [False, True])
def test_header_text_is_readable_on_header(wx_app, dark):
    with patch("utils.theme.is_dark_mode", return_value=dark):
        assert (
            _contrast(theme.header_text_colour(), theme.header_background_colour())
            >= 4.5
        )


def test_returned_colours_are_copies(wx_app):
    with patch("utils.theme.is_dark_mode", return_value=False):
        first = theme.ok_text_colour()
        first.Set(1, 2, 3)
        assert theme.ok_text_colour() == wx.Colour(0, 140, 0)


def test_is_dark_mode_uses_system_appearance(wx_app):
    assert theme.is_dark_mode() == wx.SystemSettings.GetAppearance().IsDark()
