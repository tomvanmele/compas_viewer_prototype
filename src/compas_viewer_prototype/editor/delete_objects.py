"""Remove scene branches and restore their original placements on undo."""

from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import UUID

from .scene_document import DocumentChange, SceneDocument

if TYPE_CHECKING:
    from compas.scene import Scene, SceneObject


@dataclass(frozen=True, slots=True)
class DeleteObjects:
    """Remove the selected non-root objects and their descendants as one edit.

    Examples
    --------
    >>> from compas.scene import Scene
    >>> from compas_viewer_prototype.editor import DocumentEditor
    >>> scene = Scene(context="ViewerPrototype")
    >>> group = scene.add_group("Assembly")
    >>> editor = DocumentEditor(SceneDocument(scene))
    >>> editor.execute(DeleteObjects((group.guid,)))
    True
    >>> scene.objects
    []
    >>> editor.undo()
    True
    >>> scene.objects[0] is group
    True

    """

    guids: tuple[UUID, ...]

    @property
    def change(self) -> DocumentChange:
        """Deleting objects changes both the scene hierarchy and drawing."""
        return DocumentChange.SCENE

    def apply(self, document: SceneDocument) -> "_RestoreObjects | None":
        """Detach selected branches and capture their original sibling positions."""
        scene = document.scene
        selected = set(self.guids)
        removed: dict[UUID, _Placement] = {}
        roots = []
        for node in scene.nodes:
            parent = node.parent
            if parent is None:
                continue
            guid = node.object_guid
            parent_removed = parent.object_guid in removed
            if guid in selected or parent_removed:
                obj = scene.object(guid)
                removed[guid] = (obj, parent.object_guid, parent.children.index(node))
                if not parent_removed:
                    roots.append(obj)

        if not roots:
            return None

        inverse = _RestoreObjects(tuple(roots), tuple(removed.values()))
        try:
            for root in roots:
                scene.remove(root)
        except Exception:
            inverse.restore(scene)
            raise
        return inverse


type _Placement = tuple["SceneObject", UUID, int]


@dataclass(frozen=True, slots=True)
class _RestoreObjects:
    """Reattach deleted branches using their original objects and placements.

    Examples
    --------
    >>> from compas.scene import Scene
    >>> scene = Scene(context="ViewerPrototype")
    >>> group = scene.add_group("Assembly")
    >>> document = SceneDocument(scene)
    >>> restore = DeleteObjects((group.guid,)).apply(document)
    >>> _ = restore.apply(document)
    >>> scene.objects[0] is group
    True

    """

    roots: tuple["SceneObject", ...]
    placements: tuple[_Placement, ...]

    @property
    def change(self) -> DocumentChange:
        """Restoring objects changes both the scene hierarchy and drawing."""
        return DocumentChange.SCENE

    def apply(self, document: SceneDocument) -> DeleteObjects:
        """Undo deletion and return the operation for redo."""
        scene = document.scene
        try:
            self.restore(scene)
        except Exception:
            for root in self.roots:
                if root.scene is scene:
                    scene.remove(root)
            raise
        return DeleteObjects(tuple(root.guid for root in self.roots))

    def restore(self, scene: "Scene") -> None:
        """Restore detached objects in parent-first sibling order."""
        for obj, parent, index in self.placements:
            if obj.scene is None:
                scene.add_object(obj, parent=scene.node(parent), index=index)
