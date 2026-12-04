"""Working-document actions for the default Viewer extension."""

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
        Action("viewer.new", "New Document", _new_document, icon_resource("new")),
        Action("viewer.open", "Open Document…", _open_document, icon_resource("open")),
        Action("viewer.save", "Save Document", _save_document, icon_resource("save")),
        Action("viewer.save_as", "Save Document As…", _save_document_as, icon_resource("save")),
    )
    for action in actions:
        registry.add_action(action)
    return tuple(action.id for action in actions)


def _new_document(viewer: "Viewer") -> None:
    if _can_replace_document(viewer):
        viewer.new_document()


def _open_document(viewer: "Viewer") -> None:
    filename, _ = QFileDialog.getOpenFileName(viewer.window, "Open Document", filter=_file_filter(viewer))
    if filename and _can_replace_document(viewer):
        try:
            viewer.open_document(Path(filename))
        except (OSError, TypeError, ValueError, KeyError) as error:
            QMessageBox.critical(viewer.window, "Could not open document", str(error))


def _save_document(viewer: "Viewer") -> bool:
    if viewer.document_path is None:
        return _save_document_as(viewer)
    return _write_document(viewer)


def _save_document_as(viewer: "Viewer") -> bool:
    dialog = QFileDialog(viewer.window, "Save Document As")
    dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
    dialog.setNameFilter(_file_filter(viewer))
    dialog.setDefaultSuffix(viewer.store.suffix.removeprefix("."))
    if viewer.document_path is not None:
        dialog.selectFile(str(viewer.document_path))
    return bool(dialog.exec()) and _write_document(viewer, Path(dialog.selectedFiles()[0]))


def _write_document(viewer: "Viewer", path: Path | None = None) -> bool:
    try:
        viewer.save_document(path)
    except (OSError, TypeError, ValueError, KeyError) as error:
        QMessageBox.critical(viewer.window, "Could not save document", str(error))
        return False
    return True


def _can_replace_document(viewer: "Viewer") -> bool:
    if not viewer.has_unsaved_changes:
        return True

    buttons = QMessageBox.StandardButton
    decision = QMessageBox.question(
        viewer.window,
        "Unsaved Changes",
        "Save changes before replacing the current document?",
        buttons.Save | buttons.Discard | buttons.Cancel,
        buttons.Save,
    )
    return decision == buttons.Discard or (decision == buttons.Save and _save_document(viewer))


def _file_filter(viewer: "Viewer") -> str:
    return f"Scene documents (*{viewer.store.suffix})"
