"""Paint transient distance measurement feedback over the viewport."""

from typing import TYPE_CHECKING

from PySide6.QtCore import QPointF
from PySide6.QtCore import QRectF
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtGui import QPainter
from PySide6.QtGui import QPen
from PySide6.QtWidgets import QWidget

if TYPE_CHECKING:
    from PySide6.QtGui import QPaintEvent

    from ..theme import Theme


class DistanceOverlay(QWidget):
    """Show a snap ring and a temporary line in logical viewport pixels.

    Parameters
    ----------
    parent
        The viewport hosting the overlay.

    Examples
    --------
    >>> overlay = DistanceOverlay(viewport)  # doctest: +SKIP

    """

    def __init__(self, parent: QWidget) -> None:
        """Make a hidden layer that passes pointer events to the viewport.

        Parameters
        ----------
        parent
            The viewport receiving measurement input.

        Examples
        --------
        >>> overlay = DistanceOverlay(viewport)  # doctest: +SKIP
        >>> overlay.isHidden()  # doctest: +SKIP
        True

        """
        super().__init__(parent)
        self.setObjectName("viewport.distanceMeasurement")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._start: QPointF | None = None
        self._end = QPointF()
        self._snapped = False
        self._bounds = QRectF()
        self._accent = QColor()
        self._outline = QColor()
        self.hide()

    def show_preview(self, start: QPointF | None, end: QPointF, snapped: bool, theme: "Theme") -> None:
        """Update the first endpoint, tentative endpoint, and snap highlight.

        Parameters
        ----------
        start
            The projected first point when it is within the camera depth range.
        end
            The projected snap candidate or the raw cursor position.
        snapped
            Whether the tentative endpoint is a snap candidate.
        theme
            The theme supplying the overlay colors.

        Examples
        --------
        >>> overlay.show_preview(QPointF(50, 40), QPointF(100, 120), True, LIGHT_THEME)  # doctest: +SKIP

        """
        if start is None and not snapped:
            self.hide()
            return
        accent, outline = QColor(theme.accent), QColor(theme.window)
        if not self.isHidden() and (self._start, self._end, self._snapped, self._accent, self._outline) == (start, end, snapped, accent, outline):
            return
        previous_bounds = self._bounds
        self._start, self._end, self._snapped = start, end, snapped
        self._accent, self._outline = accent, outline
        self._bounds = QRectF(start if start is not None else end, end).normalized().adjusted(-9, -9, 9, 9)
        self.show()
        self.update(previous_bounds.united(self._bounds).intersected(QRectF(self.rect())).toAlignedRect())

    def paintEvent(self, event: "QPaintEvent") -> None:
        """Paint the line and snap markers with a contrasting outline.

        Parameters
        ----------
        event
            The paint event supplied by Qt.

        Examples
        --------
        >>> overlay.update()  # doctest: +SKIP

        """
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            for color, width in ((self._outline, 4.0), (self._accent, 2.0)):
                painter.setPen(QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                if self._start is not None:
                    painter.drawLine(self._start, self._end)
                    painter.drawEllipse(self._start, 2.5, 2.5)
                if self._snapped:
                    painter.drawEllipse(self._end, 6.0, 6.0)
                    painter.drawPoint(self._end)
        finally:
            painter.end()
