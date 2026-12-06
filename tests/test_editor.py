"""Exercise the document command path without Qt or OpenGL."""

import pytest

from compas.colors import Color
from compas.geometry import Point
from compas.scene import Scene
from compas_viewer_prototype.editor import DocumentChange
from compas_viewer_prototype.editor import DocumentEditor
from compas_viewer_prototype.editor import RenameObject
from compas_viewer_prototype.editor import SceneDocument
from compas_viewer_prototype.editor import SetObjectAttribute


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


def test_batch_attribute_edit_is_atomic_and_restores_each_value():
    scene = Scene(context="ViewerPrototype")
    first = scene.add(Point(0, 0, 0), color=Color.red())
    second = scene.add(Point(1, 0, 0), color=Color.green())
    editor = DocumentEditor(SceneDocument(scene))
    command = SetObjectAttribute("color", {first.guid: Color.blue(), second.guid: "invalid"})

    with pytest.raises(ValueError):
        editor.execute(command)
    assert first.color == Color.red()
    assert second.color == Color.green()
    assert not editor.undo()

    command = SetObjectAttribute("color", {first.guid: Color.blue(), second.guid: Color.blue()})
    assert editor.execute(command)
    assert first.color == second.color == Color.blue()
    assert editor.undo()
    assert first.color == Color.red()
    assert second.color == Color.green()
    assert editor.redo()
    assert first.color == second.color == Color.blue()


def test_saved_state_tracks_undo_redo_and_divergent_edits():
    scene = Scene(context="ViewerPrototype")
    group = scene.add_group("Original")
    editor = DocumentEditor(SceneDocument(scene))
    assert not editor.is_modified
    assert editor.execute(RenameObject(group.guid, "Saved"))
    editor.mark_saved()
    assert not editor.is_modified
    assert editor.undo() and editor.is_modified
    assert editor.redo() and not editor.is_modified
    assert editor.undo()
    assert editor.execute(RenameObject(group.guid, "Different edit"))
    assert editor.is_modified
    editor.mark_saved()
    editor.refresh_scene()
    assert editor.is_modified


def test_seek_replays_multiple_edits_and_publishes_the_final_state_once():
    scene = Scene(context="ViewerPrototype")
    marker = scene.add(Point(0, 0, 0), name="Marker")
    editor = DocumentEditor(SceneDocument(scene))
    editor.execute(RenameObject(marker.guid, "Pier"))
    editor.mark_saved()
    editor.execute(SetObjectAttribute("show", {marker.guid: False}), label="Hide Selected")
    assert [(entry.label, entry.change) for entry in editor.history] == [
        ("Rename to 'Pier'", DocumentChange.OBJECT_NAME),
        ("Hide Selected", DocumentChange.SCENE),
    ]
    changes = []
    editor.subscribe(lambda change: changes.append((change, editor.history_position, marker.name, marker.show)))

    assert editor.seek(0)
    assert editor.is_modified
    assert not editor.seek(0)
    assert editor.seek(2)
    assert changes == [
        (DocumentChange.SCENE, 0, "Marker", True),
        (DocumentChange.SCENE, 2, "Pier", False),
    ]
    assert editor.undo() and not editor.is_modified
    assert editor.saved_history_position == editor.history_position == 1
    with pytest.raises(IndexError):
        editor.seek(3)
    assert not editor.execute(RenameObject(marker.guid, "Pier"))
    assert editor.redo()

    assert editor.seek(0)
    assert editor.execute(RenameObject(marker.guid, "Footing"))
    assert [entry.label for entry in editor.history] == ["Rename to 'Footing'"]
    assert editor.saved_history_position is None
    assert not editor.redo()


def test_seek_keeps_completed_replays_if_a_step_fails():
    scene = Scene(context="ViewerPrototype")
    first = scene.add_group("First")
    second = scene.add_group("Second")
    editor = DocumentEditor(SceneDocument(scene))
    editor.execute(RenameObject(first.guid, "Renamed first"))
    editor.execute(RenameObject(second.guid, "Renamed second"))
    first.name = "First"
    changes = []
    editor.subscribe(changes.append)

    with pytest.raises(RuntimeError, match="Renamed first"):
        editor.seek(0)
    assert editor.history_position == 1
    assert second.name == "Second"
    assert changes == [DocumentChange.OBJECT_NAME]
    assert editor.redo()
    assert editor.history_position == 2
    assert second.name == "Renamed second"
