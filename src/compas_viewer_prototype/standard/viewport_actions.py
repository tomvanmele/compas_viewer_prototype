"""Stock actions for the camera, viewport guides, appearance, and sidebars."""

from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING, ClassVar, Literal

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QPushButton,
    QSpinBox,
)

from ..assets import icon_resource
from ..config import GridSettings
from ..extensions import Action, ExtensionRegistry
from ..interaction import CameraSettings, View
from ..theme import Appearance, ViewportColors
from .dialogs import color_swatch, dialog_buttons

if TYPE_CHECKING:
    from ..viewer import Viewer


def register_view_actions(registry: ExtensionRegistry) -> tuple[str, ...]:
    """Register the navigation actions shared by the stock menus and toolbar."""
    actions = tuple(
        Action(
            f"viewer.{view.name.lower()}",
            view.value,
            lambda viewer, view=view: viewer.set_view(view),
            icon_resource(view.name.lower()),
        )
        for view in View
    ) + (
        Action("viewer.fit", "Fit Scene", lambda viewer: viewer.fit_scene(), icon_resource("fit")),
        Action("viewer.grid", "Toggle Grid", lambda viewer: viewer.toggle_grid(), icon_resource("grid")),
    )
    for action in actions:
        registry.add_action(action)
    return tuple(action.id for action in actions)


def register_viewport_settings_actions(registry: ExtensionRegistry) -> tuple[str, ...]:
    """Register the viewport settings dialogs shared by window layouts."""
    actions = (
        Action("viewer.camera_settings", "Camera Settings…", _camera_settings, icon_resource("camera")),
        Action("viewer.grid_settings", "Grid Settings…", _grid_settings, icon_resource("grid")),
        Action("viewer.theme", "Theme…", _theme, icon_resource("palette")),
        Action("viewer.colors", "Viewport Colors…", _viewport_colors, icon_resource("palette")),
    )
    for action in actions:
        registry.add_action(action)
    return tuple(action.id for action in actions)


def register_sidebar_actions(registry: ExtensionRegistry) -> tuple[str, ...]:
    """Register actions to toggle the sidebars mounted by the layout."""
    actions = (
        Action(
            "viewer.toggle_left_sidebar",
            "Toggle Left Sidebar",
            lambda viewer: viewer.toggle_sidebar("left"),
            icon_resource("sidebar_left"),
            enabled=lambda viewer: viewer.has_sidebar("left"),
        ),
        Action(
            "viewer.toggle_right_sidebar",
            "Toggle Right Sidebar",
            lambda viewer: viewer.toggle_sidebar("right"),
            icon_resource("sidebar_right"),
            enabled=lambda viewer: viewer.has_sidebar("right"),
        ),
    )
    for action in actions:
        registry.add_action(action)
    return tuple(action.id for action in actions)


def _camera_settings(viewer: "Viewer") -> None:
    dialog = QDialog(viewer.window)
    dialog.setWindowTitle("Camera Settings")
    form = QFormLayout(dialog)
    current = viewer.camera_settings
    originals: dict[QDoubleSpinBox, tuple[float, float]] = {}

    def number(name: str, initial: float, low: float, high: float, *, angle: bool = False) -> QDoubleSpinBox:
        field = QDoubleSpinBox()
        field.setObjectName(f"camera.{name}")
        field.setDecimals(4 if angle else 9)
        field.setRange(low, high)
        if angle:
            field.setSuffix("°")
        field.setValue(initial)
        originals[field] = (initial, field.value())
        return field

    def value(field: QDoubleSpinBox) -> float:
        initial, displayed = originals[field]
        edited = field.value()
        return initial if edited == displayed else edited

    view = QComboBox()
    view.addItems([preset.value for preset in View])
    view.setCurrentText(current.view.value)
    form.addRow("View", view)

    target = QGroupBox("Target (scene units)")
    target_row = QHBoxLayout(target)
    coordinates = []
    for axis, coordinate in zip("XYZ", current.target, strict=True):
        limit = max(1e12, abs(coordinate))
        field = number(f"target_{axis.lower()}", coordinate, -limit, limit)
        field.setPrefix(f"{axis} ")
        field.setAccessibleName(f"Target {axis}")
        target_row.addWidget(field)
        coordinates.append(field)
    form.addRow(target)

    distance = number("distance", current.distance, 1e-9, max(1e12, current.distance))
    distance.setToolTip("Camera-to-target distance in Perspective. Increase this value to zoom out in any view.")
    form.addRow("Zoom distance (scene units)", distance)

    perspective = current if current.view == View.PERSPECTIVE else current.with_view(View.PERSPECTIVE)
    orientation = QGroupBox("Perspective")
    perspective_form = QFormLayout(orientation)
    yaw_limit = max(360.0, abs(perspective.yaw))
    yaw = number("yaw", perspective.yaw, -yaw_limit, yaw_limit, angle=True)
    pitch = number("pitch", perspective.pitch, -90, 90, angle=True)
    field_of_view = number("field_of_view", perspective.field_of_view, 1, 179, angle=True)
    perspective_form.addRow("Yaw", yaw)
    perspective_form.addRow("Pitch", pitch)
    perspective_form.addRow("Field of view", field_of_view)
    orientation.setEnabled(current.view == View.PERSPECTIVE)
    view.currentTextChanged.connect(lambda name: orientation.setEnabled(name == View.PERSPECTIVE.value))
    form.addRow(orientation)
    form.addRow(dialog_buttons(dialog))

    if dialog.exec() == QDialog.DialogCode.Accepted:
        x, y, z = coordinates
        settings = CameraSettings(
            view=View(view.currentText()),
            target=(value(x), value(y), value(z)),
            distance=value(distance),
            yaw=value(yaw),
            pitch=value(pitch),
            field_of_view=value(field_of_view),
        )
        if settings.view != View.PERSPECTIVE:
            settings = settings.with_view(settings.view)
        if settings != current:
            viewer.set_camera_settings(settings)


def _grid_settings(viewer: "Viewer") -> None:
    dialog = QDialog(viewer.window)
    dialog.setWindowTitle("Grid Settings")
    form = QFormLayout(dialog)

    current = viewer.grid_settings
    visible = QCheckBox()
    visible.setChecked(current.visible)
    spacing = QDoubleSpinBox()
    spacing.setDecimals(9)
    spacing.setRange(1e-9, max(current.spacing, 1e9))
    spacing.setValue(current.spacing)
    original_display_value = spacing.value()
    steps = QSpinBox()
    steps.setRange(1, max(current.steps, 2_000))
    steps.setValue(current.steps)
    form.addRow("Show grid and axes", visible)
    form.addRow("Spacing (scene units)", spacing)
    form.addRow("Intervals per side", steps)
    form.addRow(dialog_buttons(dialog))

    if dialog.exec() == QDialog.DialogCode.Accepted:
        value = spacing.value()
        if value == original_display_value:
            value = current.spacing
        viewer.set_grid_settings(GridSettings(visible.isChecked(), value, steps.value()))


def _theme(viewer: "Viewer") -> None:
    choices: dict[str, Appearance] = {"System": "system", "Light": "light", "Dark": "dark"}
    names = list(choices)
    current = next(name for name, mode in choices.items() if mode == viewer.appearance)
    choice, accepted = QInputDialog.getItem(viewer.window, "Theme", "Appearance", names, names.index(current), False)
    if accepted:
        viewer.set_appearance(choices[choice])


def _viewport_colors(viewer: "Viewer") -> None:
    dialog = _ViewportColorsDialog(viewer)
    if dialog.exec() == QDialog.DialogCode.Accepted:
        viewer.set_viewport_colors(dialog.colors)


type _ColorRole = Literal["background", "grid", "x_axis", "y_axis", "selection"]


class _ViewportColorsDialog(QDialog):
    """Edit independent color overrides before applying them to the viewer.

    Examples
    --------
    >>> _ViewportColorsDialog.roles["grid"]
    'Grid lines'

    """

    roles: ClassVar[dict[_ColorRole, str]] = {
        "background": "Background",
        "grid": "Grid lines",
        "x_axis": "X axis",
        "y_axis": "Y axis",
        "selection": "Selection highlight",
    }

    def __init__(self, viewer: "Viewer") -> None:
        super().__init__(viewer.window)
        self.setWindowTitle("Viewport Colors")
        self.colors: ViewportColors = viewer.viewport_colors
        self._theme_colors = viewer.viewport_base_theme
        form = QFormLayout(self)
        self._controls: dict[_ColorRole, tuple[QPushButton, QPushButton]] = {}
        for role, title in self.roles.items():
            choose = QPushButton()
            choose.setAccessibleName(f"Choose {title.lower()} color")
            reset = QPushButton("Use Theme")
            reset.setAccessibleName(f"Use theme color for {title.lower()}")
            self._controls[role] = choose, reset
            choose.clicked.connect(partial(self._choose, role))
            reset.clicked.connect(partial(self._reset, role))
            row = QHBoxLayout()
            row.addWidget(choose)
            row.addWidget(reset)
            form.addRow(title, row)
        for role in self.roles:
            self._refresh(role)
        form.addRow(dialog_buttons(self))

    def _color(self, role: _ColorRole) -> QColor:
        override = getattr(self.colors, role)
        return QColor.fromRgbF(*(override if override is not None else getattr(self._theme_colors, role)))

    def _choose(self, role: _ColorRole) -> None:
        color = QColorDialog.getColor(self._color(role), self, self.roles[role])
        if color.isValid():
            self.colors = replace(self.colors, **{role: (color.redF(), color.greenF(), color.blueF())})
            self._refresh(role)

    def _reset(self, role: _ColorRole) -> None:
        self.colors = replace(self.colors, **{role: None})
        self._refresh(role)

    def _refresh(self, role: _ColorRole) -> None:
        choose, reset = self._controls[role]
        color = self._color(role)
        choose.setIcon(color_swatch(color))
        choose.setText(color.name().upper())
        reset.setEnabled(getattr(self.colors, role) is not None)
