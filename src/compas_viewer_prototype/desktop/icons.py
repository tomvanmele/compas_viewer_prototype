"""Turn a packaged SVG into a Qt icon at standard and Retina scale."""

from importlib.resources.abc import Traversable

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer


def action_icon(source: Traversable, foreground: str) -> QIcon:
    """Render an SVG using the window theme's foreground for currentColor."""
    data = source.read_bytes().replace(b"currentColor", foreground.encode("ascii"))
    svg = QSvgRenderer(QByteArray(data))
    icon = QIcon()
    for ratio in (1, 2):
        pixmap = QPixmap(20 * ratio, 20 * ratio)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        try:
            svg.render(painter)
        finally:
            painter.end()
        pixmap.setDevicePixelRatio(ratio)
        icon.addPixmap(pixmap)
    return icon
