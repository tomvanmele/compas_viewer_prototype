"""Shared controls for the stock popup dialogs."""

from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QDialog, QDialogButtonBox


def dialog_buttons(dialog: QDialog) -> QDialogButtonBox:
    """Create the standard OK and Cancel buttons wired to the dialog."""
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    return buttons


def color_swatch(color: QColor, second: QColor | None = None) -> QIcon:
    """Make a square icon, split when the selection has mixed colors."""
    swatch = QPixmap(16, 16)
    swatch.fill(color)
    if second is not None:
        painter = QPainter(swatch)
        painter.fillRect(8, 0, 8, 16, second)
        painter.end()
    return QIcon(swatch)
