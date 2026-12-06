"""Build Object Settings from the editable attributes declared by Core."""

from typing import TYPE_CHECKING

from compas.scene import SceneObject
from PySide6.QtCore import Slot
from PySide6.QtWidgets import QFormLayout, QGroupBox, QLabel, QVBoxLayout

from ..editor import SetObjectAttribute
from .object_setting_field import FieldKind, ObjectSettingField, field_kind

if TYPE_CHECKING:
    from ..viewer import Viewer


class ObjectSettings(QGroupBox):
    """Edit the Core attributes shared by the current selection."""

    def __init__(self, viewer: "Viewer") -> None:
        super().__init__("Object Settings")
        self._viewer = viewer
        self._selected: tuple[SceneObject, ...] = ()
        self._fields: dict[str, ObjectSettingField] = {}
        self._empty = QLabel("Select objects to edit their settings.")
        self._info = QLabel()
        self._info.setWordWrap(True)
        self._error = QLabel()
        self._error.setObjectName("objectSettingsError")
        self._error.setWordWrap(True)
        layout = QVBoxLayout(self)
        layout.addWidget(self._empty)
        self._groups: dict[str, tuple[QGroupBox, QFormLayout]] = {}
        for title in ("Info", "Visibility", "Color", "Display"):
            group = QGroupBox(title)
            form = QFormLayout(group)
            form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
            form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
            self._groups[title] = group, form
            layout.addWidget(group)
        self._groups["Info"][1].addRow("Type", self._info)
        layout.addWidget(self._error)
        layout.addStretch()
        viewer.selection_changed.connect(self.refresh)
        viewer.scene_refreshed.connect(self.refresh)
        self.refresh()

    @Slot()
    def refresh(self) -> None:
        """Resolve common field types and refresh the controls from Core."""
        objects = tuple(self._viewer.scene.object(guid) for guid in self._viewer.selected_object_guids)
        if objects != self._selected:
            self._show_error("")
        self._selected = objects
        editable = [obj.editable_attributes() for obj in objects]
        state_types = [
            {field.attribute: field.value_type for fields in obj.scene_state_fields().values() for field in fields}
            for obj in objects
        ]
        schema: dict[str, FieldKind] = {}
        values: dict[str, list[object]] = {}
        for name in editable[0] if editable else ():
            if all(name in attributes for attributes in editable):
                values[name] = [getattr(obj, name) for obj in objects]
                kinds = {
                    field_kind(value, fields.get(name, object)) for value, fields in zip(values[name], state_types)
                }
                schema[name] = kinds.pop() if len(kinds) == 1 else "readonly"
        if schema != {name: field.kind for name, field in self._fields.items()}:
            self._rebuild_fields(schema)
        for name, field in self._fields.items():
            field.set_values(values[name])
        self._empty.setVisible(not objects)
        self._info.setText(", ".join(dict.fromkeys(type(obj).__name__ for obj in objects)))
        for group, form in self._groups.values():
            group.setVisible(bool(objects) and form.rowCount() > 0)

    def _rebuild_fields(self, schema: dict[str, FieldKind]) -> None:
        for name, field in self._fields.items():
            self._groups[_section(name, field.kind)][1].removeRow(field)
        self._fields = {}
        for name in sorted(schema, key=lambda name: name == "opacity"):
            kind = schema[name]
            field = ObjectSettingField(name, kind, self._apply, self._show_error)
            self._fields[name] = field
            section = _section(name, kind)
            _, form = self._groups[section]
            if section == "Info":
                form.insertRow(0, field.label, field)
            else:
                form.addRow(field.label, field)

    def _apply(self, name: str, values: list[object]) -> None:
        changes = {obj.guid: value for obj, value in zip(self._selected, values, strict=True)}
        self._viewer.editor.execute(SetObjectAttribute(name, changes))
        self._show_error("")
        self.refresh()

    def _show_error(self, message: str) -> None:
        self._error.setText(message)
        self._error.setVisible(bool(message))


def _section(name: str, kind: FieldKind) -> str:
    if name == "name":
        return "Info"
    if name == "show" or name.startswith(("show_", "hide_")) or kind in {"components", "keys"}:
        return "Visibility"
    if name == "opacity" or kind in {"color", "color_dict"}:
        return "Color"
    return "Display"
