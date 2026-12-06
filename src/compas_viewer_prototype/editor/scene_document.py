"""The document and the categories of change its views handle."""

from dataclasses import dataclass
from enum import Enum
from enum import auto

from compas.scene import Scene


@dataclass(frozen=True, slots=True)
class SceneDocument:
    """The working document's Core scene.

    Parameters
    ----------
    scene
        The Core scene.

    Examples
    --------
    >>> scene = Scene(name="Survey", context="ViewerPrototype")
    >>> document = SceneDocument(scene)
    >>> document.scene is scene
    True

    """

    scene: Scene


class DocumentChange(Enum):
    """Describe which parts of a document a change affects.

    Parameters
    ----------
    value
        The value of the document change category.

    Examples
    --------
    >>> def needs_new_triangles(change: DocumentChange) -> bool:
    ...     return change is DocumentChange.SCENE
    >>> needs_new_triangles(DocumentChange.OBJECT_NAME)
    False

    """

    OBJECT_NAME = auto()
    SCENE = auto()
