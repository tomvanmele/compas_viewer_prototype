"""Apply Viewer colors to Qt controls and resolve the system appearance."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette

from ..theme import DARK_THEME, LIGHT_THEME, Appearance, Theme


def resolve_theme(appearance: Appearance, scheme: Qt.ColorScheme) -> Theme:
    """Choose the configured theme or use the Qt system scheme."""
    dark = appearance == "dark" or (appearance == "system" and scheme == Qt.ColorScheme.Dark)
    return DARK_THEME if dark else LIGHT_THEME


def window_palette(theme: Theme) -> QPalette:
    """Create the palette for a single Viewer window and its children."""
    palette = QPalette()
    for role, color in (
        (QPalette.ColorRole.Window, theme.window),
        (QPalette.ColorRole.Base, theme.panel),
        (QPalette.ColorRole.AlternateBase, theme.window),
        (QPalette.ColorRole.Button, theme.window),
        (QPalette.ColorRole.WindowText, theme.text),
        (QPalette.ColorRole.Text, theme.text),
        (QPalette.ColorRole.ButtonText, theme.text),
        (QPalette.ColorRole.Highlight, theme.accent),
        (QPalette.ColorRole.HighlightedText, theme.accent_text),
        (QPalette.ColorRole.ToolTipBase, theme.panel),
        (QPalette.ColorRole.ToolTipText, theme.text),
    ):
        palette.setColor(role, QColor(color))
    return palette


def dock_separator_style(theme: Theme) -> str:
    """Give Qt's sidebar resize handle a visible hit area and hover state."""
    return f"""
        QMainWindow::separator {{
            width: 7px;
            height: 7px;
            background: {theme.divider};
        }}
        QMainWindow::separator:hover {{
            background: {theme.accent};
        }}
    """


def toolbar_style(theme: Theme) -> str:
    """Use the Viewer theme for the toolbar surface under its tinted icons."""
    return f"""
        QToolBar#viewerTools {{
            background: {theme.window};
            border: 0;
            border-bottom: 1px solid {theme.divider};
        }}
        QToolBar#viewerTools QToolButton {{
            background: transparent;
            border: 1px solid transparent;
            border-radius: 4px;
        }}
        QToolBar#viewerTools QToolButton:hover:enabled,
        QToolBar#viewerTools QToolButton:pressed:enabled {{
            background: {theme.panel};
            border-color: {theme.divider};
        }}
    """
