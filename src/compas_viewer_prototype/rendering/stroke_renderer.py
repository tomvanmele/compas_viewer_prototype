"""Prepare Core line geometry for the Viewer's stroke primitive."""

from collections.abc import Iterable

import numpy as np

from compas.colors import Color
from compas.geometry import Point
from compas.geometry import transform_points_numpy
from compas.scene import LineObject
from compas.scene import SceneObject

from .scene_drawing import ComponentDrawing
from .scene_drawing import ObjectDrawing
from .scene_drawing import Primitive


def stroke_component(target: SceneObject, points: Iterable[Point], width: float) -> ComponentDrawing:
    """Create a stroke batch from consecutive points in item coordinates.

    Parameters
    ----------
    target
        Scene occurrence supplying the owner GUID, world placement, and stroke color.
    points
        Two or more ordered points along the stroke.
    width
        Line width in logical pixels.

    Returns
    -------
    ComponentDrawing
        World-space endpoint pairs with the occurrence's authored appearance.

    Examples
    --------
    >>> from compas.geometry import Line
    >>> target = LineObject(Line([0, 0, 0], [1, 0, 0]), stroke_width=2)
    >>> stroke_component(target, target.line, target.stroke_width).rows.shape
    (2, 6)

    """
    positions = transform_points_numpy([tuple(point) for point in points], target.worldtransformation)
    segments = np.stack((positions[:-1], positions[1:]), axis=1).reshape(-1, 3)
    color = target.color or Color.white()
    rows = np.column_stack((segments, np.broadcast_to(color.rgb, segments.shape))).astype(np.float32)
    return ComponentDrawing(target.guid, Primitive.LINES, rows, width)


def draw_line(target: LineObject) -> ObjectDrawing:
    """Draw the exact segment between the two Core line endpoints.

    Parameters
    ----------
    target
        The occurrence whose bound line and authored stroke settings are used.

    Returns
    -------
    ObjectDrawing
        A single stroke batch for the occurrence.

    Examples
    --------
    >>> from compas.geometry import Line
    >>> target = LineObject(Line([0, 0, 0], [1, 0, 0]), stroke_width=2)
    >>> draw_line(target).components[0].size
    2.0

    """
    stroke = stroke_component(target, target.line, target.stroke_width)
    return ObjectDrawing(np.empty((0, 6), dtype=np.float32), (stroke,))
