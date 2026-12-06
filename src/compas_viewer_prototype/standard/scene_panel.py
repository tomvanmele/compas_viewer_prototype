"""The standard Scene tree and its object settings section."""

from typing import TYPE_CHECKING
from uuid import UUID

from PySide6.QtCore import QItemSelectionModel
from PySide6.QtCore import QSignalBlocker
from PySide6.QtCore import Qt
from PySide6.QtCore import Slot
from PySide6.QtWidgets import QAbstractItemView
from PySide6.QtWidgets import QFrame
from PySide6.QtWidgets import QScrollArea
from PySide6.QtWidgets import QSizePolicy
from PySide6.QtWidgets import QSplitter
from PySide6.QtWidgets import QTreeWidget
from PySide6.QtWidgets import QTreeWidgetItem
from PySide6.QtWidgets import QVBoxLayout
from PySide6.QtWidgets import QWidget

from ..editor import RenameObject
from ..extensions import Panel
from .object_settings import ObjectSettings

if TYPE_CHECKING:
    from PySide6.QtGui import QShowEvent

    from ..viewer import Viewer


class _SceneTree(QTreeWidget):
    """Display the Core scene-object hierarchy and synchronize selection.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.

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
        """Create a tree that follows the Viewer scene and selection.

        Parameters
        ----------
        viewer
            The Viewer that owns the active document and viewport.

        Examples
        --------
        ```python
        tree = _SceneTree(viewer)
        ```

        """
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
        """Update names and rebuild rows when the Core hierarchy changes.

        Examples
        --------
        ```python
        tree.refresh()
        ```

        """
        scene = self._viewer.scene
        hierarchy = tuple((node.object_guid, node.parent.object_guid) for node in scene.nodes if node.parent is not None)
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
        """Match the tree's selected rows to the Viewer selection.

        Parameters
        ----------
        reveal
            Whether to bring the first selected tree row into view.

        Examples
        --------
        ```python
        tree._sync_selection(reveal=False)
        ```

        """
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
        """Publish the selected tree rows to the Viewer.

        Examples
        --------
        ```python
        tree._select()  # Publish the current Qt selection.
        ```

        """
        self._viewer.select_objects(item.data(0, Qt.ItemDataRole.UserRole) for item in self.selectedItems())

    @Slot(QTreeWidgetItem, int)
    def _rename(self, item: QTreeWidgetItem, column: int) -> None:
        """Submit an edit for an occurrence renamed in the tree.

        Parameters
        ----------
        item
            The Qt tree item whose name was edited.
        column
            The tree column that was edited.

        Examples
        --------
        ```python
        tree._rename(item, column=0)
        ```

        """
        guid = item.data(0, Qt.ItemDataRole.UserRole)
        self._viewer.editor.execute(RenameObject(guid, item.text(column)))


class _ScenePanel(QWidget):
    """Place the Scene tree and object settings together in the sidebar.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document and viewport.

    Examples
    --------
    >>> scene_panel().title
    'Scene'

    """

    def __init__(self, viewer: "Viewer") -> None:
        """Create a resizable split with an inset around Object Settings.

        Parameters
        ----------
        viewer
            The Viewer that owns the active document and viewport.

        Examples
        --------
        ```python
        panel = _ScenePanel(viewer)
        ```

        """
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
        canvas = QWidget()
        canvas.setObjectName("viewerObjectSettingsCanvas")
        canvas_layout = QVBoxLayout(canvas)
        canvas_layout.setContentsMargins(8, 8, 8, 8)
        canvas_layout.addWidget(ObjectSettings(viewer))
        settings.setWidget(canvas)
        self._splitter.addWidget(settings)
        layout.addWidget(self._splitter)
        self._split_initialized = False

    def showEvent(self, event: "QShowEvent") -> None:
        """Give settings one-third of the available height on first show.

        Parameters
        ----------
        event
            The event supplied by Qt.

        Examples
        --------
        ```python
        panel.show()  # Qt runs the initial splitter sizing callback.
        ```

        """
        super().showEvent(event)
        if not self._split_initialized:
            available = self._splitter.height() - self._splitter.handleWidth()
            settings_height = available // 3
            self._splitter.setSizes([available - settings_height, settings_height])
            self._split_initialized = True


def scene_panel() -> Panel:
    """Return the stock Scene panel with its object settings section.

    Returns
    -------
    Panel
        The stock Scene panel contribution.

    Examples
    --------
    ```python
    registry.add_panel(scene_panel())
    ```

    """
    return Panel("viewer.scene", "Scene", _ScenePanel)
