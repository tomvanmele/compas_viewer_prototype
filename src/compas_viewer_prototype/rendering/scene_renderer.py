"""Choose a renderer for each visible Core scene object."""

from collections.abc import Callable
from functools import singledispatch

import numpy as np
from compas.scene import MeshObject, Scene, SceneObject
from numpy.typing import NDArray

from .mesh_renderer import MeshRenderer


def _unsupported(target: SceneObject) -> NDArray[np.float32]:
    raise TypeError(f"No renderer for {type(target).__name__} {target.name!r}.")


class SceneRenderer:
    """Convert a scene to colored triangle rows using per-instance registrations.

    Examples
    --------
    >>> from compas.geometry import Box
    >>> class WallObject(MeshObject):
    ...     pass
    >>> renderer = SceneRenderer()
    >>> renderer.register(WallObject, MeshRenderer.draw)
    >>> scene = Scene(context="ViewerPrototype")
    >>> _ = scene.add_object(WallObject(item=Box(1, 1, 1).to_tessellation().to_mesh()))
    >>> renderer.draw(scene).shape
    (36, 6)

    """

    def __init__(self) -> None:
        self._draw = singledispatch(_unsupported)
        self.register(MeshObject, MeshRenderer.draw)

    def register[T: SceneObject](self, scene_object_type: type[T], draw: Callable[[T], NDArray[np.float32]]) -> None:
        """Associate a scene-object type with a function that returns triangle rows."""
        if scene_object_type in self._draw.registry:
            raise ValueError(f"Renderer already registered for {scene_object_type.__name__}.")
        self._draw.register(scene_object_type, draw)

    def draw(self, scene: Scene) -> NDArray[np.float32]:
        """Build world-space triangles with position and RGB in each row."""
        batches = [
            self._draw(obj) for obj in scene.objects if obj.show and all(parent.show for parent in obj.ancestors)
        ]
        return np.concatenate(batches) if batches else np.empty((0, 6), dtype=np.float32)
