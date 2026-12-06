"""Draw a Core point using the viewport's marker primitive."""

import numpy as np
from compas.colors import Color
from compas.scene import PointObject

from .scene_drawing import ComponentDrawing, ObjectDrawing, Primitive


def draw_point(target: PointObject) -> ObjectDrawing:
    """Prepare the point marker in world coordinates with its authored appearance."""
    point = target.point.transformed(target.worldtransformation)
    color = target.color or Color.white()
    rows = np.array([(*point, *color.rgb)], dtype=np.float32)
    marker = ComponentDrawing(target.guid, Primitive.POINTS, rows, target.pointsize)
    return ObjectDrawing(np.empty((0, 6), dtype=np.float32), (marker,))
