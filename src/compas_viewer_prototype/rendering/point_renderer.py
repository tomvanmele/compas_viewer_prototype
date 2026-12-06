"""Draw a Core point using the viewport's marker primitive."""

import numpy as np

from compas.colors import Color
from compas.scene import PointObject

from .scene_drawing import ComponentDrawing
from .scene_drawing import ObjectDrawing
from .scene_drawing import Primitive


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
    >>> occurrence = Scene().add(Point(1.0, 0.0, 0.0), pointsize=8)
    >>> draw_point(occurrence).components[0].size
    8.0

    """
    point = target.point.transformed(target.worldtransformation)
    color = target.color or Color.white()
    rows = np.array([(*point, *color.rgb)], dtype=np.float32)
    marker = ComponentDrawing(target.guid, Primitive.POINTS, rows, target.pointsize)
    return ObjectDrawing(np.empty((0, 6), dtype=np.float32), (marker,))
