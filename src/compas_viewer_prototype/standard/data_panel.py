"""List document items and open read-only details for each item."""

from itertools import chain
from typing import TYPE_CHECKING

from PySide6.QtCore import QEvent
from PySide6.QtCore import QSize
from PySide6.QtCore import Qt
from PySide6.QtCore import Slot
from PySide6.QtWidgets import QAbstractItemView
from PySide6.QtWidgets import QDialog
from PySide6.QtWidgets import QDialogButtonBox
from PySide6.QtWidgets import QFormLayout
from PySide6.QtWidgets import QHeaderView
from PySide6.QtWidgets import QLabel
from PySide6.QtWidgets import QSizePolicy
from PySide6.QtWidgets import QTableWidget
from PySide6.QtWidgets import QTableWidgetItem
from PySide6.QtWidgets import QVBoxLayout

from compas.datastructures import Graph
from compas.datastructures import Mesh
from compas.datastructures import VolMesh
from compas.geometry import PlanarRegion
from compas.geometry import Pointcloud
from compas.geometry import PolygonalSurface
from compas.geometry import Polyhedron

from ..assets import icon_resource
from ..desktop.icons import svg_icon
from .item_icons import item_icon_name

if TYPE_CHECKING:
    from uuid import UUID

    from PySide6.QtGui import QIcon
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtGui import QMouseEvent

    from compas.data import Data

    from ..viewer import Viewer


_NAME, _TYPE, _DETAILS = range(3)
_ICON_SIZE = 16


class DataTable(QTableWidget):
    """Display one row per item in the working document store.

    Parameters
    ----------
    viewer
        The Viewer that owns the active document.

    Examples
    --------
    Open the standard Viewer's Data tab to display this table.

    >>> table = viewer.window.findChild(DataTable)  # doctest: +SKIP

    """

    def __init__(self, viewer: "Viewer") -> None:
        """Build a read-only inventory with links to item details.

        Parameters
        ----------
        viewer
            The Viewer supplying the active document and update signals.

        Examples
        --------
        >>> table = DataTable(viewer)  # doctest: +SKIP

        """
        super().__init__(0, 3)
        self._viewer = viewer
        self._rows: tuple[tuple[UUID, str, str, str], ...] = ()
        self.setObjectName("viewerDataTable")
        self.setAccessibleName("Document data")
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self.setHorizontalHeaderLabels(["Name", "Type", ""])
        self.horizontalHeader().setSectionResizeMode(_NAME, QHeaderView.ResizeMode.Stretch)
        self.horizontalHeader().setSectionResizeMode(_TYPE, QHeaderView.ResizeMode.Fixed)
        self.horizontalHeader().setSectionResizeMode(_DETAILS, QHeaderView.ResizeMode.Fixed)
        self.horizontalHeader().resizeSection(_DETAILS, self.fontMetrics().horizontalAdvance("Details") + 16)
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(max(self.fontMetrics().height() + 8, _ICON_SIZE + 8))
        self.setIconSize(QSize(_ICON_SIZE, _ICON_SIZE))
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setShowGrid(False)
        self.setMouseTracking(True)
        self.cellClicked.connect(self._open_details)
        viewer.scene_refreshed.connect(self.refresh)
        self.refresh()

    @Slot()
    def refresh(self) -> None:
        """Refresh the inventory when the active document or its items change.

        Examples
        --------
        >>> viewer.refresh_scene()  # doctest: +SKIP

        """
        store = self._viewer.editor.document.item_store
        rows = tuple((guid, item.name, type(item).__name__, item_icon_name(item)) for guid, item in store.items())
        if self._rows == rows:
            return
        current = self.item(self.currentRow(), _NAME)
        selected = current.data(Qt.ItemDataRole.UserRole) if current is not None else None
        scroll = self.verticalScrollBar().value()
        self._rows = rows
        self.setUpdatesEnabled(False)
        try:
            self.setRowCount(len(rows))
            self.setCurrentCell(-1, -1)
            metrics = self.fontMetrics()
            types = {"Type", *(type_name for _, _, type_name, _ in rows)}
            type_width = min(max(map(metrics.horizontalAdvance, types)), metrics.horizontalAdvance("PolygonalSurface"))
            self.horizontalHeader().resizeSection(_TYPE, type_width + 12)
            for row, (guid, name, type_name, _) in enumerate(rows):
                name_item = QTableWidgetItem(name)
                name_item.setData(Qt.ItemDataRole.UserRole, guid)
                name_item.setToolTip(name)
                type_item = QTableWidgetItem(type_name)
                type_item.setToolTip(type_name)
                link = QTableWidgetItem("Details")
                link.setToolTip("Open item details (Enter)")
                link.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                font = self.font()
                font.setUnderline(True)
                link.setFont(font)
                self.setItem(row, _NAME, name_item)
                self.setItem(row, _TYPE, type_item)
                self.setItem(row, _DETAILS, link)
                if guid == selected:
                    self.selectRow(row)
            self._apply_palette()
            self.verticalScrollBar().setValue(scroll)
        finally:
            self.setUpdatesEnabled(True)

    def changeEvent(self, event: QEvent) -> None:
        """Retint the item icons and links when the window palette changes.

        Parameters
        ----------
        event
            The change event supplied by Qt.

        Examples
        --------
        >>> viewer.set_appearance("dark")  # doctest: +SKIP

        """
        super().changeEvent(event)
        if event.type() == QEvent.Type.PaletteChange:
            self._apply_palette()

    def keyPressEvent(self, event: "QKeyEvent") -> None:
        """Open details for the current row when the user presses Enter.

        Parameters
        ----------
        event
            The key event supplied by Qt.

        Examples
        --------
        With a data row focused, press Enter.

        >>> QTest.keyClick(table, Qt.Key.Key_Return)  # doctest: +SKIP

        """
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.currentRow() >= 0:
            self._open_details(self.currentRow(), _DETAILS)
            event.accept()
            return
        super().keyPressEvent(event)

    def mouseMoveEvent(self, event: "QMouseEvent") -> None:
        """Show a link cursor when the pointer is over a row's Details cell.

        Parameters
        ----------
        event
            The mouse move supplied by Qt.

        Examples
        --------
        >>> QTest.mouseMove(table.viewport(), details_cell.center())  # doctest: +SKIP

        """
        index = self.indexAt(event.position().toPoint())
        if index.column() == _DETAILS:
            self.viewport().setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.viewport().unsetCursor()
        super().mouseMoveEvent(event)

    def _apply_palette(self) -> None:
        """Update the row icons and link colors from the current palette.

        Examples
        --------
        >>> table._apply_palette()  # doctest: +SKIP

        """
        palette = self.palette()
        icons: dict[str, QIcon] = {}
        for row, (_, _, _, resource) in enumerate(self._rows):
            if resource not in icons:
                icons[resource] = svg_icon(icon_resource(resource), palette.text().color().name(), size=_ICON_SIZE, selected_foreground=palette.highlightedText().color().name())
            self.item(row, _NAME).setIcon(icons[resource])
            self.item(row, _DETAILS).setForeground(palette.highlight())

    @Slot(int, int)
    def _open_details(self, row: int, column: int) -> None:
        """Resolve the current item by GUID and open its information dialog.

        Parameters
        ----------
        row
            The inventory row activated by the user.
        column
            The column activated by the user.

        Examples
        --------
        >>> table._open_details(0, 2)  # doctest: +SKIP

        """
        if column == _DETAILS:
            guid = self.item(row, _NAME).data(Qt.ItemDataRole.UserRole)
            item = self._viewer.editor.document.item_store.get(guid)
            if item is not None:
                _show_item_details(self._viewer, item)


def _show_item_details(viewer: "Viewer", item: "Data") -> None:
    """Show the item's identity, scene usage, and available geometry counts.

    Parameters
    ----------
    viewer
        The Viewer supplying the active scene and owning the dialog.
    item
        The item selected in the inventory.

    Examples
    --------
    Open the Details link on a point in the Data tab.

    >>> _show_item_details(viewer, point)  # doctest: +SKIP

    """
    occurrences = sum(entry.item_guid == item.guid for entry in chain(viewer.scene.objects, viewer.scene.annotations))
    fields = {
        "Name": item.name,
        "Type": item.__dtype__,
        "GUID": str(item.guid),
        "Scene occurrences": str(occurrences),
    }
    fields.update({label: f"{count:,}" for label, count in _item_counts(item).items()})

    dialog = QDialog(viewer.window)
    dialog.setObjectName("itemDetails")
    dialog.setWindowTitle("Item Details")
    dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    dialog.setMinimumWidth(440)
    layout = QVBoxLayout(dialog)
    form = QFormLayout()
    for label, value in fields.items():
        text = QLabel(value, dialog)
        text.setTextFormat(Qt.TextFormat.PlainText)
        text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse | Qt.TextInteractionFlag.TextSelectableByKeyboard)
        text.setWordWrap(label == "Name")
        form.addRow(label, text)
    layout.addLayout(form)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, dialog)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    dialog.open()


def _item_counts(item: "Data") -> dict[str, int]:
    """Summarize the number of source components in common data types.

    Parameters
    ----------
    item
        The data item being inspected.

    Returns
    -------
    dict[str, int]
        Counts by label, or an empty dictionary when the type has no listed counts.

    Examples
    --------
    >>> _item_counts(Graph())
    {'Nodes': 0, 'Edges': 0}

    """
    if isinstance(item, Graph):
        return {"Nodes": item.number_of_nodes(), "Edges": item.number_of_edges()}
    if isinstance(item, VolMesh):
        return {"Vertices": item.number_of_vertices(), "Cells": item.number_of_cells()}
    if isinstance(item, Mesh):
        return {"Vertices": item.number_of_vertices(), "Faces": item.number_of_faces()}
    if isinstance(item, (PolygonalSurface, Polyhedron)):
        return {"Vertices": len(item.vertices), "Faces": len(item.faces)}
    if isinstance(item, PlanarRegion):
        return {"Boundary loops": len(item.boundaries)}
    if isinstance(item, Pointcloud):
        return {"Points": len(item)}
    return {}
