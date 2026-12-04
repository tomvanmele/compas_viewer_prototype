"""The standard scene list, reusable in a custom layout."""

from typing import TYPE_CHECKING

from PySide6.QtCore import Slot
from PySide6.QtWidgets import QAbstractItemView, QListWidget

from ..extensions import Panel

if TYPE_CHECKING:
    from ..viewer import Viewer


class _SceneList(QListWidget):
    def __init__(self, viewer: "Viewer") -> None:
        super().__init__()
        self._viewer = viewer
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        viewer.scene_refreshed.connect(self.refresh)
        self.refresh()

    @Slot()
    def refresh(self) -> None:
        self.clear()
        self.addItems([obj.name for obj in self._viewer.scene.objects])


def scene_panel() -> Panel:
    """Return the stock Scene panel without adding a window layout."""
    return Panel("viewer.scene", "Scene", _SceneList)
