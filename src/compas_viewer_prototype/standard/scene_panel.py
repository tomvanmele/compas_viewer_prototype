"""The standard scene list, reusable in a custom layout."""

from typing import TYPE_CHECKING

from PySide6.QtCore import QSignalBlocker, Qt, Slot
from PySide6.QtWidgets import QListWidget, QListWidgetItem

from ..editor import RenameObject
from ..extensions import Panel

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
        self.currentItemChanged.connect(self._select)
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
        selected = self._viewer.selected_object_guid
        row = next(
            (row for row in range(self.count()) if self.item(row).data(Qt.ItemDataRole.UserRole) == selected),
            -1,
        )
        with QSignalBlocker(self):
            self.setCurrentRow(row)

    @Slot(QListWidgetItem, QListWidgetItem)
    def _select(self, item: QListWidgetItem | None, previous: QListWidgetItem | None) -> None:
        guid = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        self._viewer.select_object(guid)

    @Slot(QListWidgetItem)
    def _rename(self, item: QListWidgetItem) -> None:
        guid = item.data(Qt.ItemDataRole.UserRole)
        self._viewer.editor.execute(RenameObject(guid, item.text()))


def scene_panel() -> Panel:
    """Return the stock Scene panel without adding a window layout."""
    return Panel("viewer.scene", "Scene", _SceneList)
