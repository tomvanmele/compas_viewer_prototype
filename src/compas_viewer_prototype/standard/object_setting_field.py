"""Qt controls for the value types used by editable Core scene attributes."""

from collections.abc import Callable
from copy import deepcopy
from json import dumps, loads
from math import isfinite
from typing import Literal

from compas.colors import Color, ColorDict
from compas.colors.color import ColorError
from PySide6.QtCore import QSignalBlocker, QSize, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QCheckBox, QColorDialog, QComboBox, QHBoxLayout, QLabel, QLineEdit, QToolButton, QWidget

from .dialogs import color_swatch

FieldKind = Literal["boolean", "components", "keys", "color", "color_dict", "integer", "number", "text", "readonly"]


def field_kind(value: object, declared: type[object] | tuple[type[object], ...]) -> FieldKind:
    """Choose a control using Core's declared types and current value."""
    accepted = declared if isinstance(declared, tuple) else (declared,)
    if bool in accepted and list in accepted:
        return "components"
    if isinstance(value, list) and list in accepted:
        return "keys"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, ColorDict):
        return "color_dict"
    if isinstance(value, Color) or (value is None and Color in accepted):
        return "color"
    if isinstance(value, (int, float)):
        return "number" if float in accepted or isinstance(value, float) else "integer"
    if isinstance(value, str):
        return "text"
    return "readonly"


def _label(name: str) -> str:
    if name == "show":
        return "Visible"
    if name == "color":
        return "Base color"
    if len(name) == 1:
        return name.upper()
    for suffix in ("color", "width", "size"):
        if name != suffix and name.endswith(suffix) and not name.endswith("_" + suffix):
            name = name[: -len(suffix)] + "_" + suffix
            break
    return name.replace("_", " ").capitalize()


def _component_keys(value: str) -> list[object]:
    keys = loads(value)
    if not isinstance(keys, list):
        raise TypeError("Enter a list of component keys.")
    result = []
    for key in keys:
        if type(key) in (int, str):
            result.append(key)
        elif isinstance(key, list) and all(type(part) in (int, str) for part in key):
            result.append(tuple(key))
        else:
            raise ValueError("Use integers, strings, or pairs such as [1, 2] as component keys.")
    return result


class ObjectSettingField(QWidget):
    """Bind one generated control to a common Core attribute."""

    def __init__(
        self,
        name: str,
        kind: FieldKind,
        apply: Callable[[str, list[object]], None],
        report_error: Callable[[str], None],
    ) -> None:
        super().__init__()
        self.kind = kind
        self.label = _label(name)
        self._name = name
        self._apply = apply
        self._report_error = report_error
        self._values: list[object] = []
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        if kind == "boolean":
            self._check = QCheckBox()
            self._check.clicked.connect(self._submit)
            control = self._check
        elif kind == "readonly":
            self._summary = QLabel()
            self._summary.setWordWrap(True)
            control = self._summary
        elif kind in {"color", "color_dict"}:
            self._swatch = QToolButton()
            self._swatch.setFixedSize(24, 24)
            self._swatch.setIconSize(QSize(16, 16))
            self._swatch.setCursor(Qt.CursorShape.PointingHandCursor)
            self._swatch.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            self._swatch.clicked.connect(self._choose_color)
            control = self._swatch
        else:
            self._text = QLineEdit()
            self._text.editingFinished.connect(self._submit_text)
            control = self._text
            if kind == "components":
                self._combo = QComboBox()
                self._combo.setEditable(True)
                self._combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
                self._combo.addItems(["All", "None"])
                self._combo.setLineEdit(self._text)
                self._combo.textActivated.connect(self._submit)
                self._text.setToolTip("Show all, show none, or enter a list of component keys.")
                control = self._combo
            if kind == "keys":
                self._text.setToolTip("Enter All, component keys such as [1, 2], or edge pairs such as [[1, 2]].")
        control.setObjectName(f"object.{name}")
        control.setAccessibleName(self.label)
        self.setFocusProxy(control)
        layout.addWidget(control, 0 if kind in {"color", "color_dict"} else 1)
        if kind == "color_dict":
            self._overrides = QLabel()
            layout.addWidget(self._overrides)
        if kind in {"color", "color_dict"}:
            layout.addStretch()

    def set_values(self, values: list[object]) -> None:
        """Display current or mixed values without submitting an edit."""
        self._values = values
        if self.kind in {"color", "color_dict"}:
            self._refresh_swatch()
            return
        if self.kind == "boolean":
            mixed = any(value != values[0] for value in values[1:])
            with QSignalBlocker(self._check):
                self._check.setTristate(mixed)
                self._check.setCheckState(
                    Qt.CheckState.PartiallyChecked
                    if mixed
                    else (Qt.CheckState.Checked if values[0] else Qt.CheckState.Unchecked)
                )
            return
        texts = [self._display(value) for value in values]
        mixed = any(text != texts[0] for text in texts[1:])
        if self.kind == "readonly":
            self._summary.setText("Mixed" if mixed else texts[0])
            return
        with QSignalBlocker(self._text):
            if self.kind == "components":
                with QSignalBlocker(self._combo):
                    self._combo.setCurrentIndex(-1 if mixed else self._combo.findText(texts[0]))
            self._text.setPlaceholderText("Mixed" if mixed else "")
            self._text.setText("" if mixed else texts[0])
            self._text.setModified(False)

    def _refresh_swatch(self) -> None:
        names = tuple(dict.fromkeys(self._display(value) for value in self._values))
        colors = [QColor(name or "gray") for name in names[:2]]
        self._swatch.setIcon(color_swatch(*colors))
        value = "Mixed colors" if len(names) > 1 else names[0] or "No color set"
        self._swatch.setAccessibleDescription(value)
        tooltip = f"{self.label} ({value})"
        if self.kind == "color_dict":
            counts = {len(previous) for previous in self._values if isinstance(previous, ColorDict)}
            count = next(iter(counts)) if len(counts) == 1 else None
            self._overrides.setText("Mixed overrides" if count is None else f"{count} overrides" if count else "")
            tooltip += "\nClick to edit the default color. Per-component colors are preserved."
        self._swatch.setToolTip(tooltip)

    def _display(self, value: object) -> str:
        if isinstance(value, ColorDict):
            return value.default.hex
        if isinstance(value, Color):
            return value.hex
        if self.kind == "keys":
            return dumps(value) if value else "All"
        if self.kind == "components":
            return ("All" if value else "None") if isinstance(value, bool) else dumps(value)
        return "" if value is None else str(value)

    def _submit_text(self) -> None:
        if self._text.isModified():
            self._submit(self._text.text())

    def _choose_color(self) -> None:
        color = QColorDialog.getColor(QColor(self._display(self._values[0])), self, self.label)
        if color.isValid():
            self._submit(color)

    def _submit(self, value: str | bool | QColor) -> None:
        try:
            if isinstance(value, QColor):
                rgb = Color.from_rgb255(value.red(), value.green(), value.blue()).rgb
                values = [self._replace_color(previous, rgb) for previous in self._values]
            else:
                parsed = self._parse(value)
                values = [parsed] * len(self._values)
            self._apply(self._name, values)
        except (ColorError, ValueError, TypeError, LookupError) as error:
            self.set_values(self._values)
            self._report_error(f"{self.label} — {error}")

    def _parse(self, value: str | bool) -> object:
        if self.kind == "keys" and str(value).strip().casefold() == "all":
            return []
        if self.kind == "components":
            mode = str(value).strip().casefold()
            if mode in {"all", "none"}:
                return mode == "all"
        if self.kind in {"components", "keys"}:
            return _component_keys(str(value).strip())
        if self.kind == "integer":
            return int(value)
        if self.kind == "number":
            number = float(value)
            if not isfinite(number):
                raise ValueError("Enter a finite number.")
            if self._name == "opacity" and not 0 <= number <= 1:
                raise ValueError("Enter a value between 0 and 1.")
            return number
        return value

    @staticmethod
    def _replace_color(previous: object, rgb: tuple[float, float, float]) -> Color | ColorDict:
        if isinstance(previous, ColorDict):
            result = deepcopy(previous)
            result.default = Color(*rgb, previous.default.a)
            return result
        return Color(*rgb, previous.a if isinstance(previous, Color) else 1.0)
