"""A filled circle used as a health status indicator."""

import wx


class StatusDot(wx.Control):
    """Draws a filled circle of a fixed diameter.

    Drawing the circle avoids the text glyph "\u2b24", whose size depends on
    the font that happens to provide it and differs between platforms.
    """

    def __init__(self, parent: wx.Window, diameter: int, colour: wx.Colour):
        """Create the dot.

        Args:
            parent: The parent window.
            diameter: The circle diameter in pixels.
            colour: The fill colour.
        """
        super().__init__(parent, style=wx.BORDER_NONE)
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self._colour = wx.Colour(colour)
        self._diameter = 0
        self.SetDiameter(diameter)
        self.Bind(wx.EVT_PAINT, self._on_paint)

    def GetColour(self) -> wx.Colour:
        return wx.Colour(self._colour)

    def SetColour(self, colour: wx.Colour) -> None:
        self._colour = wx.Colour(colour)
        self.Refresh()

    def GetDiameter(self) -> int:
        return self._diameter

    def SetDiameter(self, diameter: int) -> None:
        self._diameter = max(1, diameter)
        size = wx.Size(self._diameter, self._diameter)
        self.SetMinSize(size)
        self.SetInitialSize(size)
        self.InvalidateBestSize()
        self.Refresh()

    def DoGetBestSize(self) -> wx.Size:
        return wx.Size(self._diameter, self._diameter)

    def _on_paint(self, _event: wx.PaintEvent) -> None:
        dc = wx.AutoBufferedPaintDC(self)
        if self.UseBackgroundColour():
            background = self.GetBackgroundColour()
        else:
            background = self.GetParent().GetBackgroundColour()
        dc.SetBackground(wx.Brush(background))
        dc.Clear()

        gc = wx.GraphicsContext.Create(dc)
        if gc is None:
            return
        size = self.GetClientSize()
        width, height = size.GetWidth(), size.GetHeight()
        diameter = min(width, height, self._diameter)
        gc.SetPen(wx.TRANSPARENT_PEN)
        gc.SetBrush(wx.Brush(self._colour))
        gc.DrawEllipse(
            (width - diameter) / 2, (height - diameter) / 2, diameter, diameter
        )
