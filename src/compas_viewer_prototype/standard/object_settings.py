"""Edit the supported Core attributes of the current selection."""

from typing import TYPE_CHECKING

from compas.colors import Color
from compas.scene import Group, SceneObject
from PySide6.QtCore import QSignalBlocker, Qt, Slot
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..editor import SetObjectAttribute

if TYPE_CHECKING:
    from ..viewer import Viewer


class ObjectSettings(QGroupBox):
    """The settings section of the standard Scene panel.

    The available controls depend on the Core attributes shared by the selection.

    Examples
    --------
    >>> from compas_viewer_prototype.standard import scene_panel
    >>> scene_panel().id
    'viewer.scene'

    """

    def __init__(self, viewer: "Viewer") -> None:
        super().__init__("Object Settings")
        self._viewer = viewer
        self._info = QLabel()
        self._info.setWordWrap(True)
        self._name = QLineEdit()
        self._name.setObjectName("object.name")
        self._visible = QCheckBox("Visible")
        self._visible.setObjectName("object.show")
        self._color = QLineEdit()
        self._color.setObjectName("object.color")
        choose = QPushButton("Choose…")
        choose.setAccessibleName("Choose object color")

        info = QGroupBox("Name and Info")
        info_layout = QFormLayout(info)
        info_layout.addRow("Name", self._name)
        info_layout.addRow("Type", self._info)
        self._name_label = info_layout.labelForField(self._name)

        self._visibility_group = QGroupBox("Visibility")
        QVBoxLayout(self._visibility_group).addWidget(self._visible)

        self._color_group = QGroupBox("Color")
        color_row = QWidget()
        color_layout = QHBoxLayout(color_row)
        color_layout.setContentsMargins(0, 0, 0, 0)
        color_layout.addWidget(self._color)
        color_layout.addWidget(choose)
        QFormLayout(self._color_group).addRow("Base color", color_row)

        self._empty = QLabel("Select objects to edit their settings.")
        self._info_group = info
        layout = QVBoxLayout(self)
        layout.addWidget(self._empty)
        layout.addWidget(info)
        layout.addWidget(self._visibility_group)
        layout.addWidget(self._color_group)

        self._name.editingFinished.connect(self._edit_name)
        self._visible.clicked.connect(self._edit_visibility)
        self._color.editingFinished.connect(self._edit_color)
        choose.clicked.connect(self._choose_color)
        viewer.selection_changed.connect(self.refresh)
        viewer.scene_refreshed.connect(self.refresh)
        self.refresh()

    @Slot()
    def refresh(self) -> None:
        """Show common attributes and mark values that differ across the selection."""
        objects = self._objects()
        editable = [obj.editable_attributes() for obj in objects]
        supported = {
            name
            for name in ("name", "show", "color")
            if editable and all(name in fields and fields[name] is None for fields in editable)
        }
        if any(isinstance(obj, Group) for obj in objects):
            supported.discard("color")
        self._empty.setVisible(not objects)
        self._info_group.setVisible(bool(objects))
        self._name.setVisible("name" in supported)
        if self._name_label is not None:
            self._name_label.setVisible("name" in supported)
        self._visibility_group.setVisible("show" in supported)
        self._color_group.setVisible("color" in supported)
        self._info.setText(", ".join(dict.fromkeys(type(obj).__name__ for obj in objects)))

        self._set_text(self._name, [obj.name for obj in objects])
        self._set_text(self._color, [obj.color.hex if obj.color is not None else "" for obj in objects])
        with QSignalBlocker(self._visible):
            values = {obj.show for obj in objects}
            mixed = len(values) > 1
            self._visible.setTristate(mixed)
            if mixed:
                self._visible.setCheckState(Qt.CheckState.PartiallyChecked)
            else:
                self._visible.setChecked(values == {True})

    def _objects(self) -> list[SceneObject]:
        return [self._viewer.scene.object(guid) for guid in self._viewer.selected_object_guids]

    @staticmethod
    def _set_text(field: QLineEdit, values: list[str]) -> None:
        mixed = len(set(values)) > 1
        with QSignalBlocker(field):
            field.setPlaceholderText("Mixed" if mixed else "")
            field.setText(values[0] if values and not mixed else "")
            field.setModified(False)

    @Slot()
    def _edit_name(self) -> None:
        if self._name.isModified():
            self._apply("name", self._name.text())

    @Slot(bool)
    def _edit_visibility(self, visible: bool) -> None:
        self._apply("show", visible)

    @Slot()
    def _edit_color(self) -> None:
        if self._color.isModified():
            self._apply_color(QColor(self._color.text()))

    @Slot()
    def _choose_color(self) -> None:
        color = QColorDialog.getColor(QColor(self._color.text()), self, "Object Color")
        if color.isValid():
            self._apply_color(color)

    def _apply(self, name: str, value: object) -> None:
        if not self._viewer.editor.execute(
            SetObjectAttribute(name, dict.fromkeys(self._viewer.selected_object_guids, value))
        ):
            self.refresh()

    def _apply_color(self, color: QColor) -> None:
        if color.isValid():
            rgb = Color.from_rgb255(color.red(), color.green(), color.blue()).rgb
            values = {}
            for obj in self._objects():
                current = obj.color
                values[obj.guid] = Color(*rgb, current.a if current is not None else 1.0)
            if self._viewer.editor.execute(SetObjectAttribute("color", values)):
                return
        self.refresh()
