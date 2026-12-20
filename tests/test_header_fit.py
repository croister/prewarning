import pytest
import wx
import wx.lib.stattext

import prewarning
from prewarning import PreWarning
from utils.constants import COLOUR_OK
from utils.status_dot import StatusDot


@pytest.fixture
def header(wx_app):
    """A PreWarning with only the header widgets, laid out as in the app.

    __init__ is skipped so no sources, threads or config are started.
    """
    pw = PreWarning.__new__(PreWarning)
    # __del__ calls stop(), which needs state that __init__ never created here.
    pw.stop = lambda: None  # type: ignore[method-assign]
    frame = wx.Frame(None)
    panel = wx.Panel(frame, style=wx.BORDER_SIMPLE)
    sizer = wx.BoxSizer(wx.HORIZONTAL)
    pw.header_panel = panel
    pw.header_panel_sizer = sizer
    pw.header_label = wx.StaticText(panel, label="Pre-Warning")
    pw.health_indicator = StatusDot(panel, diameter=16, colour=COLOUR_OK)
    pw.time_label = wx.lib.stattext.GenStaticText(panel, label="00:00:00")
    sizer.Add(pw.header_label, 0, wx.ALIGN_CENTER_VERTICAL)
    sizer.Add(pw.health_indicator, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT | wx.RIGHT)
    sizer.AddStretchSpacer()
    sizer.Add(pw.time_label, 0, wx.RIGHT, 5)
    panel.SetSizer(sizer)
    yield pw
    frame.Destroy()


def _available(window_width: int) -> int:
    return (
        window_width
        - 2 * prewarning._HEADER_SIDE_MARGIN
        - 2 * prewarning._HEADER_BORDER
    )


def _set_size(pw: PreWarning, point_size: int) -> None:
    font = pw.header_label.GetFont()
    font.SetPointSize(point_size)
    pw._set_header_font(font.Bold())


@pytest.mark.parametrize("width", [300, 400, 580, 800, 1200, 1920])
@pytest.mark.parametrize("factor", [13, 16, 19, 24, 27, 30])
def test_header_fits_window_width(header, width, factor):
    _set_size(header, int(width / factor))
    header._fit_header_to_width(width)
    assert header._header_required_width() <= _available(width)


def test_unfitted_header_can_overflow(header):
    """Guards the test above: the plain font formula does overflow."""
    width = 580
    _set_size(header, int(width / 13))
    assert header._header_required_width() > _available(width)


def test_fit_keeps_font_when_it_already_fits(header):
    _set_size(header, 20)
    header._fit_header_to_width(1920)
    assert header.header_label.GetFont().GetPointSize() == 20


def test_fit_uses_same_font_for_title_and_clock(header):
    _set_size(header, 60)
    header._fit_header_to_width(400)
    assert header.header_label.GetFont().GetPointSize() < 60
    assert (
        header.time_label.GetFont().GetPointSize()
        == header.header_label.GetFont().GetPointSize()
    )


def test_dot_is_larger_than_capital_letters(header):
    _set_size(header, 40)
    cap_height = prewarning._cap_height(header.header_label.GetFont())
    assert header.health_indicator.GetDiameter() == round(
        cap_height * prewarning._HEADER_DOT_CAP_HEIGHT_RATIO
    )


def test_cap_height_is_smaller_than_line_height(header):
    _set_size(header, 40)
    font = header.header_label.GetFont()
    cap_height = prewarning._cap_height(font)
    assert 0 < cap_height < header.header_label.GetCharHeight()


def test_cap_height_scales_with_font_size(header):
    _set_size(header, 20)
    small = prewarning._cap_height(header.header_label.GetFont())
    _set_size(header, 60)
    large = prewarning._cap_height(header.header_label.GetFont())
    assert large == pytest.approx(3 * small, rel=0.1)


def test_cap_height_falls_back_when_the_bitmap_cannot_be_drawn(header, monkeypatch):
    """Without configured fonts, GTK can fail to create the measuring bitmap."""
    _set_size(header, 37)
    font = header.header_label.GetFont()
    prewarning._cap_height_cache.clear()
    real_bitmap = wx.Bitmap

    def bitmap(width, height, *args):
        if (width, height) == (1, 1):
            return real_bitmap(width, height, *args)
        raise wx.wxAssertionError('C++ assertion "cr && cairo_status(cr) == 0"')

    monkeypatch.setattr(prewarning.wx, "Bitmap", bitmap)
    cap_height = prewarning._cap_height(font)
    monkeypatch.undo()
    assert 0 < cap_height < header.header_label.GetCharHeight()
    # The fallback is not cached, so a later successful measurement is used.
    assert font.GetNativeFontInfoDesc() not in prewarning._cap_height_cache
