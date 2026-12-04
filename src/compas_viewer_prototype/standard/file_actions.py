"""File dialogs for the default Viewer extension."""

from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QFileDialog, QMessageBox

from ..assets import icon_resource
from ..extensions import Action, ExtensionRegistry

if TYPE_CHECKING:
    from ..viewer import Viewer


def register_file_actions(registry: ExtensionRegistry) -> tuple[str, ...]:
    """Register the default document actions and return their IDs."""
    actions = (
        Action("viewer.open", "Open Scene…", _open_scene, icon_resource("open")),
        Action("viewer.save_as", "Save Scene As…", _save_scene_as, icon_resource("save")),
    )
    for action in actions:
        registry.add_action(action)
    return tuple(action.id for action in actions)


def _open_scene(viewer: "Viewer") -> None:
    filename, _ = QFileDialog.getOpenFileName(viewer.window, "Open Scene", filter=_file_filter(viewer))
    if filename:
        try:
            viewer.open_document(Path(filename))
        except (OSError, TypeError, ValueError, KeyError) as error:
            QMessageBox.critical(viewer.window, "Could not open scene", str(error))


def _save_scene_as(viewer: "Viewer") -> None:
    dialog = QFileDialog(viewer.window, "Save Scene As")
    dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
    dialog.setNameFilter(_file_filter(viewer))
    dialog.setDefaultSuffix(viewer.store.suffix.removeprefix("."))
    if dialog.exec():
        try:
            viewer.save_document(Path(dialog.selectedFiles()[0]))
        except (OSError, TypeError, ValueError, KeyError) as error:
            QMessageBox.critical(viewer.window, "Could not save scene", str(error))


def _file_filter(viewer: "Viewer") -> str:
    return f"Scene documents (*{viewer.store.suffix})"
