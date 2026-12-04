"""The document and the categories of change its views handle."""

from dataclasses import dataclass
from enum import Enum, auto

from compas.scene import Scene


@dataclass(frozen=True, slots=True)
class SceneDocument:
    """The working document's Core scene."""

    scene: Scene


class DocumentChange(Enum):
    """Describe which parts of a document a change affects."""

    OBJECT_NAME = auto()
    SCENE = auto()
