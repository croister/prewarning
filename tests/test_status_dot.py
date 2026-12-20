import pytest
import wx

from utils.status_dot import StatusDot


@pytest.fixture
def frame(wx_app):
    frame = wx.Frame(None)
    yield frame
    frame.Destroy()


def test_size_follows_diameter(frame):
    dot = StatusDot(frame, diameter=24, colour=wx.Colour(0, 180, 0))
    assert dot.GetDiameter() == 24
    assert dot.GetBestSize() == wx.Size(24, 24)
    assert dot.GetMinSize() == wx.Size(24, 24)


def test_set_diameter_updates_size(frame):
    dot = StatusDot(frame, diameter=24, colour=wx.Colour(0, 180, 0))
    dot.SetDiameter(10)
    assert dot.GetDiameter() == 10
    assert dot.GetBestSize() == wx.Size(10, 10)
    assert dot.GetMinSize() == wx.Size(10, 10)


def test_diameter_is_at_least_one(frame):
    dot = StatusDot(frame, diameter=0, colour=wx.Colour(0, 180, 0))
    assert dot.GetDiameter() == 1


def test_set_colour(frame):
    dot = StatusDot(frame, diameter=24, colour=wx.Colour(0, 180, 0))
    dot.SetColour(wx.Colour(220, 0, 0))
    assert dot.GetColour() == wx.Colour(220, 0, 0)


def test_colour_is_copied(frame):
    colour = wx.Colour(0, 180, 0)
    dot = StatusDot(frame, diameter=24, colour=colour)
    colour.Set(1, 2, 3)
    assert dot.GetColour() == wx.Colour(0, 180, 0)
