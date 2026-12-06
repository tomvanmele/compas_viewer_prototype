"""Scene exchange and insertion actions for the default Viewer extension."""

from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID

from PySide6.QtWidgets import QFileDialog
from PySide6.QtWidgets import QInputDialog
from PySide6.QtWidgets import QMessageBox

from compas.data import Data
from compas.data import json_load
from compas.data.exceptions import DecoderError
from compas.scene import Group
from compas.scene.exceptions import SceneObjectNotRegisteredError

from ..editor import InsertObjects
from ..extensions import Action
from ..extensions import ExtensionRegistry

if TYPE_CHECKING:
    from ..viewer import Viewer

_EXPORT_FORMATS = {
    "COMPAS Scene JSON (*.json)": "json",
    "Universal Scene Description (*.usda *.usd)": "usda",
    "glTF (*.gltf)": "gltf",
}


def register_scene_actions(registry: ExtensionRegistry) -> tuple[str, ...]:
    """Register scene operations and return their IDs in menu order.

    Parameters
    ----------
    registry
        The registry for the current Viewer.

    Returns
    -------
    tuple[str, ...]
        The scene action IDs in menu order.

    Examples
    --------
    >>> register_scene_actions(ExtensionRegistry())
    ('viewer.export_scene', 'viewer.export_selected', 'viewer.add_group', 'viewer.add_item')

    """
    actions = (
        Action("viewer.export_scene", "Export…", partial(_export, selected=False)),
        Action("viewer.export_selected", "Export Selected…", partial(_export, selected=True), enabled=lambda viewer: bool(viewer.selected_object_guids)),
        Action("viewer.add_group", "Add Group…", _add_group),
        Action("viewer.add_item", "Add Item…", _add_item),
    )
    for action in actions:
        registry.add_action(action)
    return tuple(action.id for action in actions)


def _export(viewer: "Viewer", *, selected: bool) -> None:
    """Choose an exchange format and export the scene or selection.

    Parameters
    ----------
    viewer
        The Viewer whose scene will be written.
    selected
        Whether to export only the selected branches.

    Examples
    --------
    >>> viewer.run_action("viewer.export_selected")  # doctest: +SKIP

    """
    dialog = QFileDialog(viewer.window, "Export Selected" if selected else "Export Scene")
    dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
    dialog.setNameFilters(list(_EXPORT_FORMATS))
    dialog.setDefaultSuffix("json")
    dialog.filterSelected.connect(lambda name_filter: dialog.setDefaultSuffix(_EXPORT_FORMATS.get(name_filter, "json")))
    if not dialog.exec():
        return
    path = Path(dialog.selectedFiles()[0])
    if not path.suffix:
        path = path.with_suffix("." + dialog.defaultSuffix())
    try:
        viewer.export_scene(path, selected=selected)
    except (OSError, TypeError, ValueError, LookupError) as error:
        QMessageBox.critical(viewer.window, "Could not export scene", str(error))


def _add_group(viewer: "Viewer") -> None:
    """Prompt for a group name and insert it into the selected group or root.

    Parameters
    ----------
    viewer
        The Viewer that owns the working scene.

    Examples
    --------
    >>> viewer.run_action("viewer.add_group")  # doctest: +SKIP

    """
    name, accepted = QInputDialog.getText(viewer.window, "Add Group", "Name", text="Group")
    name = name.strip()
    if accepted and name:
        group = Group(name=name)
        viewer.editor.execute(InsertObjects((group,), _selected_group(viewer)), label="Add group")
        viewer.select_object(group.guid)


def _add_item(viewer: "Viewer") -> None:
    """Choose a COMPAS JSON file containing supported geometry to add.

    Parameters
    ----------
    viewer
        The Viewer that owns the working scene.

    Examples
    --------
    >>> viewer.run_action("viewer.add_item")  # doctest: +SKIP

    """
    filename, _ = QFileDialog.getOpenFileName(viewer.window, "Add Item", filter="COMPAS Geometry JSON (*.json)")
    if not filename:
        return
    try:
        data = json_load(Path(filename))
        items = data if isinstance(data, list) else [data]
        if not items or not all(isinstance(item, Data) for item in items):
            raise TypeError("Choose a COMPAS JSON file containing one geometry item or a list of geometry items.")
        viewer.add_items(items, parent=_selected_group(viewer))
    except (OSError, TypeError, ValueError, LookupError, DecoderError, SceneObjectNotRegisteredError) as error:
        QMessageBox.critical(viewer.window, "Could not add item", str(error))


def _selected_group(viewer: "Viewer") -> UUID | None:
    """Choose the destination for new items from the current group selection.

    Parameters
    ----------
    viewer
        The Viewer whose selection determines the destination group.

    Returns
    -------
    UUID | None
        The GUID of the sole selected group, or None for scene level.

    Examples
    --------
    >>> viewer.select_object(group.guid)  # doctest: +SKIP
    >>> _selected_group(viewer) == group.guid  # doctest: +SKIP
    True

    """
    selection = viewer.selected_object_guids
    return selection[0] if len(selection) == 1 and isinstance(viewer.scene.object(selection[0]), Group) else None
