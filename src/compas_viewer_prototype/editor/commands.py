"""Reversible operations on a scene document."""

from dataclasses import dataclass
from typing import ClassVar, Protocol
from uuid import UUID

from .scene_document import DocumentChange, SceneDocument


class EditCommand(Protocol):
    """An edit that can return the operation that reverses it.

    Examples
    --------
    >>> command: EditCommand = RenameObject(UUID(int=1), "North wall")
    >>> command.change is DocumentChange.OBJECT_NAME
    True

    """

    change: ClassVar[DocumentChange]
    """The part of the document affected by this edit."""

    def apply(self, document: SceneDocument) -> "EditCommand | None":
        """Apply the edit. Return the inverse, or None when nothing changes."""
        ...


@dataclass(frozen=True, slots=True)
class RenameObject:
    """Set the name of an occurrence identified by its scene-object GUID.

    Examples
    --------
    >>> from compas.geometry import Point
    >>> from compas.scene import Scene
    >>> document = SceneDocument(Scene(context="ViewerPrototype"))
    >>> marker = document.scene.add(Point(0, 0, 0), name="Marker")
    >>> inverse = RenameObject(marker.guid, "Survey marker").apply(document)
    >>> marker.name
    'Survey marker'
    >>> _ = inverse.apply(document)
    >>> marker.name
    'Marker'

    """

    object_guid: UUID
    name: str
    change: ClassVar[DocumentChange] = DocumentChange.OBJECT_NAME

    def apply(self, document: SceneDocument) -> "RenameObject | None":
        """Rename the object and capture its previous name."""
        target = document.scene.object(self.object_guid)
        if target.name == self.name:
            return None
        previous_name = target.name
        target.name = self.name
        return RenameObject(self.object_guid, previous_name)
