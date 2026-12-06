"""Draw the authored channels of a Core CircleObject."""

import numpy as np

from compas.colors import Color
from compas.geometry import transform_points_numpy
from compas.scene import CircleObject

from .scene_drawing import ComponentDrawing
from .scene_drawing import ObjectDrawing
from .scene_drawing import Primitive


def draw_circle(target: CircleObject) -> ObjectDrawing:
    """Prepare the enabled stroke and center marker in world coordinates.

    Parameters
    ----------
    target
        The Core scene occurrence being converted to drawing data.

    Returns
    -------
    ObjectDrawing
        The visible stroke and center marker drawing for the Circle.

    Examples
    --------
    >>> from compas.geometry import Circle
    >>> from compas.scene import Scene
    >>> occurrence = Scene().add(Circle(1.0), show_center=True)
    >>> len(draw_circle(occurrence).components)
    2

    """
    circle = target.circle
    transform = target.worldtransformation
    components = []
    if target.show_stroke:
        samples = [tuple(point) for point in circle.to_polyline().points]
        positions = transform_points_numpy(samples, transform)
        segments = np.stack((positions[:-1], positions[1:]), axis=1).reshape(-1, 3)
        color = target.color or Color.white()
        rows = np.column_stack((segments, np.broadcast_to(color.rgb, segments.shape))).astype(np.float32)
        components.append(ComponentDrawing(target.guid, Primitive.LINES, rows, target.stroke_width))
    if target.show_center:
        center = circle.center.transformed(transform)
        color = target.center_color or Color.white()
        rows = np.array([(*center, *color.rgb)], dtype=np.float32)
        components.append(ComponentDrawing(target.guid, Primitive.POINTS, rows, target.center_size))
    return ObjectDrawing(np.empty((0, 6), dtype=np.float32), tuple(components))
