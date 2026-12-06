"""Reversible operations on a scene document."""

from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from compas.colors import ColorDict

from .scene_document import DocumentChange
from .scene_document import SceneDocument


class EditCommand(Protocol):
    """An edit that can return the operation that reverses it.

    Examples
    --------
    >>> command: EditCommand = RenameObject(UUID(int=1), "North wall")
    >>> command.change is DocumentChange.OBJECT_NAME
    True

    """

    @property
    def change(self) -> DocumentChange:
        """The part of the document affected by this edit.

        Returns
        -------
        DocumentChange
            The part of the document affected by this edit.

        Examples
        --------
        ```python
        command.change
        ```

        """
        ...

    def apply(self, document: SceneDocument) -> "EditCommand | None":
        """Apply the edit. Return the inverse, or None when nothing changes.

        Parameters
        ----------
        document
            The working scene document.

        Returns
        -------
        EditCommand | None
            The command to reverse the edit, or None if it did not change the document.

        Examples
        --------
        ```python
        inverse = command.apply(document)
        ```

        """
        ...


@dataclass(frozen=True, slots=True)
class RenameObject:
    """Set the name of an occurrence identified by its scene-object GUID.

    Parameters
    ----------
    object_guid
        The GUID of the occurrence to rename.
    name
        The replacement occurrence name.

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

    @property
    def change(self) -> DocumentChange:
        """A rename changes the object name.

        Returns
        -------
        DocumentChange
            A rename changes the object name.

        Examples
        --------
        ```python
        command.change
        ```

        """
        return DocumentChange.OBJECT_NAME

    def apply(self, document: SceneDocument) -> "RenameObject | None":
        """Rename the object and capture its previous name.

        Parameters
        ----------
        document
            The working scene document.

        Returns
        -------
        RenameObject | None
            The command that restores the previous name, or None if unchanged.

        Examples
        --------
        ```python
        inverse = RenameObject(occurrence.guid, "Pier").apply(document)
        ```

        """
        target = document.scene.object(self.object_guid)
        if target.name == self.name:
            return None
        previous_name = target.name
        target.update_editable_attribute("name", self.name)
        return RenameObject(self.object_guid, previous_name)


@dataclass(frozen=True, slots=True)
class SetObjectAttribute:
    """Set a Core editable attribute on selected scene objects as one edit.

    Parameters
    ----------
    attribute
        The Core editable attribute to replace.
    values
        Replacement values keyed by occurrence GUID.

    Examples
    --------
    >>> from compas.geometry import Point
    >>> from compas.scene import Scene
    >>> document = SceneDocument(Scene(context="ViewerPrototype"))
    >>> marker = document.scene.add(Point(0, 0, 0))
    >>> _ = SetObjectAttribute("name", {marker.guid: "Control point"}).apply(document)
    >>> marker.name
    'Control point'

    """

    attribute: str
    values: Mapping[UUID, object]

    @property
    def change(self) -> DocumentChange:
        """Names are metadata. Other editable attributes can affect drawing.

        Returns
        -------
        DocumentChange
            Names are metadata. Other editable attributes can affect drawing.

        Examples
        --------
        ```python
        command.change
        ```

        """
        return DocumentChange.OBJECT_NAME if self.attribute == "name" else DocumentChange.SCENE

    def apply(self, document: SceneDocument) -> "SetObjectAttribute | None":
        """Apply changes atomically and record each object's previous value.

        Parameters
        ----------
        document
            The working scene document.

        Returns
        -------
        SetObjectAttribute | None
            The command that restores the previous values, or None if unchanged.

        Examples
        --------
        ```python
        inverse = SetObjectAttribute("show", {occurrence.guid: False}).apply(document)
        ```

        """
        updates = []
        previous = {}
        for guid, value in self.values.items():
            target = document.scene.object(guid)
            if self.attribute not in target.editable_attributes():
                raise KeyError(f"Scene object attribute is not editable: {self.attribute}.")
            current = getattr(target, self.attribute)
            # ColorDict's mapping equality does not compare the default color.
            same_default = not isinstance(current, ColorDict) or (isinstance(value, ColorDict) and current.default == value.default)
            if current != value or not same_default:
                previous[guid] = deepcopy(current)
                updates.append((target, deepcopy(value)))

        if not updates:
            return None

        applied = []
        try:
            for target, value in updates:
                target.update_editable_attribute(self.attribute, value)
                applied.append(target)
        except Exception:
            for target in reversed(applied):
                target.update_editable_attribute(self.attribute, previous[target.guid])
            raise
        return SetObjectAttribute(self.attribute, previous)
