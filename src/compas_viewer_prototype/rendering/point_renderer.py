"""Draw Core points and scene-object markers."""

from collections.abc import Iterable

import numpy as np

from compas.colors import Color
from compas.geometry import Point
from compas.scene import PointObject
from compas.scene import SceneObject

from .scene_drawing import ComponentDrawing
from .scene_drawing import ObjectDrawing
from .scene_drawing import Primitive


def point_component(target: SceneObject, points: Iterable[Point], size: float, *, color: Color | None = None) -> ComponentDrawing:
    """Create markers with the occurrence's placement and authored color.

    Parameters
    ----------
    target
        The occurrence supplying the owner GUID, world placement, and base color.
    points
        The marker positions in item coordinates.
    size
        The marker size in logical pixels.
    color
        The marker color. Defaults to the occurrence's base color.

    Returns
    -------
    ComponentDrawing
        The styled marker positions in world coordinates.

    Examples
    --------
    >>> occurrence = PointObject(Point(1, 0, 0))
    >>> point_component(occurrence, (occurrence.point,), 8).rows.shape
    (1, 6)

    """
    transform = target.worldtransformation
    color = color or target.color or Color.white()
    rows = np.array([(*point.transformed(transform), *color.rgb) for point in points], dtype=np.float32).reshape(-1, 6)
    return ComponentDrawing(target.guid, Primitive.POINTS, rows, size)


def draw_point(target: PointObject) -> ObjectDrawing:
    """Prepare the point marker in world coordinates with its authored appearance.

    Parameters
    ----------
    target
        The Core scene occurrence being converted to drawing data.

    Returns
    -------
    ObjectDrawing
        The styled point batch for the occurrence.

    Examples
    --------
    >>> from compas.geometry import Point
    >>> from compas.scene import Scene
    >>> occurrence = Scene().add(Point(1.0, 0.0, 0.0), point_size=8)
    >>> draw_point(occurrence).components[0].size
    8.0

    """
    marker = point_component(target, (target.point,), target.point_size)
    return ObjectDrawing(np.empty((0, 6), dtype=np.float32), (marker,))
