"""The standard scene list, reusable in a custom layout."""

from typing import TYPE_CHECKING

from PySide6.QtCore import QItemSelectionModel, QSignalBlocker, Qt, Slot
from PySide6.QtWidgets import QAbstractItemView, QListWidget, QListWidgetItem, QVBoxLayout, QWidget

from ..editor import RenameObject
from ..extensions import Panel
from .object_settings import ObjectSettings

if TYPE_CHECKING:
    from ..viewer import Viewer


class _SceneList(QListWidget):
    """Show and rename Core scene objects in a contributed panel.

    Use `scene_panel()` to let the window build the list when it mounts the panel.

    Examples
    --------
    >>> from compas_viewer_prototype.extensions import ExtensionRegistry, WindowLayout
    >>> registry = ExtensionRegistry()
    >>> registry.add_panel(scene_panel())
    >>> registry.set_layout(WindowLayout(right_panel="viewer.scene"))
    >>> registry.resolve_layout().right_panel
    'viewer.scene'

    """

    def __init__(self, viewer: "Viewer") -> None:
        super().__init__()
        self._viewer = viewer
        viewer.scene_refreshed.connect(self.refresh)
        viewer.selection_changed.connect(self._sync_selection)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.itemSelectionChanged.connect(self._select)
        self.itemChanged.connect(self._rename)
        self.refresh()

    @Slot()
    def refresh(self) -> None:
        objects = self._viewer.scene.objects
        with QSignalBlocker(self):
            for row, obj in enumerate(objects):
                item = self.item(row)
                if item is None:
                    item = QListWidgetItem(self)
                    item.setFlags(item.flags() | Qt.ItemFlag.ItemIsEditable)
                item.setData(Qt.ItemDataRole.UserRole, obj.guid)
                item.setText(obj.name)

            while self.count() > len(objects):
                self.takeItem(self.count() - 1)
        self._sync_selection()

    @Slot()
    def _sync_selection(self) -> None:
        selected = set(self._viewer.selected_object_guids)
        primary = self._viewer.selected_object_guid
        current_row = -1
        with QSignalBlocker(self):
            for row in range(self.count()):
                item = self.item(row)
                guid = item.data(Qt.ItemDataRole.UserRole)
                item.setSelected(guid in selected)
                if guid == primary:
                    current_row = row
            self.setCurrentRow(current_row, QItemSelectionModel.SelectionFlag.NoUpdate)

    @Slot()
    def _select(self) -> None:
        guids = (item.data(Qt.ItemDataRole.UserRole) for item in self.selectedItems())
        self._viewer.select_objects(guids)

    @Slot(QListWidgetItem)
    def _rename(self, item: QListWidgetItem) -> None:
        guid = item.data(Qt.ItemDataRole.UserRole)
        self._viewer.editor.execute(RenameObject(guid, item.text()))


class _ScenePanel(QWidget):
    """Place the scene list and object settings together in the sidebar.

    Examples
    --------
    >>> scene_panel().title
    'Scene'

    """

    def __init__(self, viewer: "Viewer") -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(_SceneList(viewer), 1)
        layout.addWidget(ObjectSettings(viewer))


def scene_panel() -> Panel:
    """Return the stock Scene panel with its object settings section."""
    return Panel("viewer.scene", "Scene", _ScenePanel)
