"""Turn a packaged SVG into a Qt icon at standard and Retina scale."""

from importlib.resources.abc import Traversable

from PySide6.QtCore import QByteArray
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtGui import QPainter
from PySide6.QtGui import QPixmap
from PySide6.QtSvg import QSvgRenderer


def action_icon(source: Traversable, foreground: str) -> QIcon:
    """Render an action SVG with the window foreground.

    SVGs using `currentColor` are symbolic. Native menus can tint them
    against their own background.

    Parameters
    ----------
    source
        The SVG resource to render.
    foreground
        The display color used for the action icon.

    Returns
    -------
    QIcon
        The icon ready for a Qt action.

    Examples
    --------
    ```python
    icon = action_icon(icon_resource("fit"), "#242B35")
    ```

    """
    data = source.read_bytes()
    symbolic = b"currentColor" in data
    data = data.replace(b"currentColor", foreground.encode("ascii"))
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
    icon.setIsMask(symbolic)
    return icon
