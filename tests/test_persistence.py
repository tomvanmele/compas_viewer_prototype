"""Round-trip scene documents through the file adapter."""

from zipfile import ZipFile

import pytest

from compas.data import json_dumps
from compas.data import json_loads
from compas.geometry import Box
from compas.geometry import Point
from compas.geometry import Translation
from compas.scene import PointObject
from compas.scene import Scene
from compas.scene import TextAnnotation
from compas_viewer_prototype import SceneDocument
from compas_viewer_prototype.persistence import SceneFileStore


def test_round_trip_preserves_scene_identity_hierarchy_and_shared_binding(tmp_path):
    scene = Scene(name="Wall", context="ViewerPrototype")
    mesh = Box(1, 1, 1).to_tessellation().to_mesh()
    first = scene.add(mesh, name="First block")
    second = scene.add(mesh, parent=first, name="Second block")
    second.transformation = Translation.from_vector([2, 0, 0])
    path = tmp_path / "wall.compasscene"

    store = SceneFileStore()
    store.save(SceneDocument(scene), path)
    with ZipFile(path) as archive:
        plain_scene = json_loads(archive.read("scene.json").decode("utf-8"))
        items = json_loads(archive.read("items.json").decode("utf-8"))
    assert not plain_scene.item_store
    assert [item.guid for item in items] == [mesh.guid]

    restored = store.load(path).scene
    target = restored.object(second.guid)
    assert restored.guid == scene.guid
    assert restored.name == "Wall"
    assert target.name == second.name
    assert target.parent is restored.object(first.guid)
    assert target.item is target.parent.item
    assert target.item.guid == mesh.guid
    assert target.worldtransformation == second.worldtransformation


def test_failed_save_leaves_existing_document_readable(tmp_path, monkeypatch):
    scene = Scene(name="Wall", context="ViewerPrototype")
    path = tmp_path / "wall.compasscene"
    store = SceneFileStore()
    store.save(SceneDocument(scene), path)

    def fail_write(*args, **kwargs):
        raise OSError("Write failed")

    monkeypatch.setattr(ZipFile, "writestr", fail_write)
    with pytest.raises(OSError, match="Write failed"):
        store.save(SceneDocument(scene), path)
    assert store.load(path).scene.name == "Wall"
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("annotation", [False, True], ids=["point", "annotation"])
def test_document_requires_all_referenced_items(tmp_path, annotation):
    store = SceneFileStore()
    path = tmp_path / "scene.compasscene"
    store.save(SceneDocument(Scene(name="Saved document")), path)
    original = path.read_bytes()

    scene = Scene()
    if annotation:
        item = TextAnnotation("Label", [0, 0, 0])
        scene.add_annotation_reference(item.guid, name="Missing reference", show=False)
    else:
        item = Point(0, 0, 0)
        scene.add_reference(item.guid, name="Missing reference", object_type=PointObject, show=False)

    message = rf"Missing reference.*references missing item {item.guid}"
    with pytest.raises(ValueError, match=message):
        store.save(SceneDocument(scene), path)
    assert path.read_bytes() == original

    with ZipFile(path, "w") as archive:
        archive.writestr("scene.json", json_dumps(scene))
        archive.writestr("items.json", json_dumps([]))
    with pytest.raises(ValueError, match=message):
        store.load(path)

    scene.bind(item)
    store.save(SceneDocument(scene), path)
    assert list(store.load(path).scene.item_store) == [item.guid]
