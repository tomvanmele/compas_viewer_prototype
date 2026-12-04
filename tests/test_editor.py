"""Exercise the document command path without Qt or OpenGL."""

import pytest
from compas.geometry import Point
from compas.scene import Scene

from compas_viewer_prototype.editor import DocumentChange, DocumentEditor, RenameObject, SceneDocument


def test_rename_is_undoable_and_publishes_only_committed_changes():
    scene = Scene(context="ViewerPrototype")
    marker = scene.add(Point(0, 0, 0), name="Marker")
    editor = DocumentEditor(SceneDocument(scene))
    changes = []
    unsubscribe = editor.subscribe(lambda change: changes.append((change, marker.name)))

    assert editor.execute(RenameObject(marker.guid, "Survey marker"))
    assert not editor.execute(RenameObject(marker.guid, "Survey marker"))
    assert editor.undo()
    assert not editor.undo()
    assert editor.redo()
    assert changes == [
        (DocumentChange.OBJECT_NAME, "Survey marker"),
        (DocumentChange.OBJECT_NAME, "Marker"),
        (DocumentChange.OBJECT_NAME, "Survey marker"),
    ]

    unsubscribe()
    assert editor.undo()
    assert editor.execute(RenameObject(marker.guid, "Control point"))
    assert not editor.redo()
    assert changes[-1][1] == "Survey marker"


def test_refresh_discards_undo_after_external_scene_edit():
    scene = Scene(context="ViewerPrototype")
    marker = scene.add(Point(0, 0, 0), name="Marker")
    editor = DocumentEditor(SceneDocument(scene))
    changes = []
    editor.subscribe(changes.append)

    editor.execute(RenameObject(marker.guid, "Survey marker"))
    marker.name = "Updated in Core"
    editor.refresh_scene()
    assert marker.name == "Updated in Core"
    assert changes[-1] is DocumentChange.SCENE
    assert not editor.undo()


def test_failed_edit_leaves_history_intact():
    scene = Scene(context="ViewerPrototype")
    marker = scene.add(Point(0, 0, 0), name="Marker")
    editor = DocumentEditor(SceneDocument(scene))
    editor.execute(RenameObject(marker.guid, "Survey marker"))

    with pytest.raises(KeyError):
        editor.execute(RenameObject(scene.guid, "Other object"))
    assert editor.undo()
    assert marker.name == "Marker"
