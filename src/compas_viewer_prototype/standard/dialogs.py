"""Shared controls for the stock popup dialogs."""

from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import QDialog, QDialogButtonBox


def dialog_buttons(dialog: QDialog) -> QDialogButtonBox:
    """Create the standard OK and Cancel buttons wired to the dialog."""
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    return buttons


def color_swatch(color: QColor) -> QIcon:
    """Make an icon that displays the supplied color."""
    swatch = QPixmap(16, 16)
    swatch.fill(color)
    return QIcon(swatch)
