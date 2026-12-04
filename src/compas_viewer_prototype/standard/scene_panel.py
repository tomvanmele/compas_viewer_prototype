"""The standard Scene tree and its object settings section."""

from typing import TYPE_CHECKING
from uuid import UUID

from PySide6.QtCore import QItemSelectionModel, QSignalBlocker, Qt, Slot
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..editor import RenameObject
from ..extensions import Panel
from .object_settings import ObjectSettings

if TYPE_CHECKING:
    from PySide6.QtGui import QShowEvent

    from ..viewer import Viewer


class _SceneTree(QTreeWidget):
    """Display the Core scene-object hierarchy and synchronize selection.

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
        self._items: dict[UUID, QTreeWidgetItem] = {}
        self._hierarchy: tuple[tuple[UUID, UUID], ...] = ()
        self.setHeaderHidden(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.itemSelectionChanged.connect(self._select)
        self.itemChanged.connect(self._rename)
        viewer.scene_refreshed.connect(self.refresh)
        viewer.selection_changed.connect(self._sync_selection)
        self.refresh()

    @Slot()
    def refresh(self) -> None:
        """Update names and rebuild rows when the Core hierarchy changes."""
        scene = self._viewer.scene
        hierarchy = tuple(
            (node.object_guid, node.parent.object_guid) for node in scene.nodes if node.parent is not None
        )
        with QSignalBlocker(self):
            if hierarchy != self._hierarchy:
                expanded = {guid: item.isExpanded() for guid, item in self._items.items() if item.childCount()}
                self.clear()
                self._items.clear()
                root = self.invisibleRootItem()
                root_guid = scene.root_node.object_guid
                for guid, parent_guid in hierarchy:
                    parent = root if parent_guid == root_guid else self._items[parent_guid]
                    item = QTreeWidgetItem(parent)
                    item.setFlags(item.flags() | Qt.ItemFlag.ItemIsEditable)
                    item.setData(0, Qt.ItemDataRole.UserRole, guid)
                    self._items[guid] = item
                for guid, item in self._items.items():
                    if item.childCount():
                        item.setExpanded(expanded.get(guid, True))
                self._hierarchy = hierarchy

            for guid, item in self._items.items():
                item.setText(0, scene.object(guid).name)
        self._sync_selection(reveal=False)

    @Slot()
    def _sync_selection(self, *, reveal: bool = True) -> None:
        selected = set(self._viewer.selected_object_guids)
        guid = self._viewer.selected_object_guid
        current = self._items.get(guid) if guid is not None else None
        with QSignalBlocker(self):
            for guid, item in self._items.items():
                item.setSelected(guid in selected)
            if current is None:
                self.selectionModel().clearCurrentIndex()
            else:
                self.setCurrentItem(current, 0, QItemSelectionModel.SelectionFlag.NoUpdate)
                if reveal:
                    parent = current.parent()
                    while parent is not None:
                        parent.setExpanded(True)
                        parent = parent.parent()
                    self.scrollToItem(current)

    @Slot()
    def _select(self) -> None:
        self._viewer.select_objects(item.data(0, Qt.ItemDataRole.UserRole) for item in self.selectedItems())

    @Slot(QTreeWidgetItem, int)
    def _rename(self, item: QTreeWidgetItem, column: int) -> None:
        guid = item.data(0, Qt.ItemDataRole.UserRole)
        self._viewer.editor.execute(RenameObject(guid, item.text(column)))


class _ScenePanel(QWidget):
    """Place the Scene tree and object settings together in the sidebar.

    Examples
    --------
    >>> scene_panel().title
    'Scene'

    """

    def __init__(self, viewer: "Viewer") -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self._splitter = QSplitter(Qt.Orientation.Vertical)
        self._splitter.setChildrenCollapsible(False)
        self._splitter.addWidget(_SceneTree(viewer))

        settings = QScrollArea()
        settings.setFrameShape(QFrame.Shape.NoFrame)
        settings.setWidgetResizable(True)
        settings.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        settings.setWidget(ObjectSettings(viewer))
        self._splitter.addWidget(settings)
        layout.addWidget(self._splitter)
        self._split_initialized = False

    def showEvent(self, event: "QShowEvent") -> None:
        """Give settings one-third of the available height on first show."""
        super().showEvent(event)
        if not self._split_initialized:
            available = self._splitter.height() - self._splitter.handleWidth()
            settings_height = available // 3
            self._splitter.setSizes([available - settings_height, settings_height])
            self._split_initialized = True


def scene_panel() -> Panel:
    """Return the stock Scene panel with its object settings section."""
    return Panel("viewer.scene", "Scene", _ScenePanel)
