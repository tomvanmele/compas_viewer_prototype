"""Draw the authored fill and perimeter of a Core polygon occurrence."""

from functools import partial
from typing import TYPE_CHECKING

import numpy as np

from compas.colors import Color
from compas.geometry import transform_points_numpy

from .scene_drawing import ObjectDrawing
from .stroke_renderer import stroke_component

if TYPE_CHECKING:
    from compas.scene import PolygonObject


def draw_polygon(target: "PolygonObject") -> ObjectDrawing:
    """Prepare polygon triangles, boundary strokes, and snap vertices.

    Parameters
    ----------
    target
        The occurrence supplying the polygon, placement, and display settings.

    Returns
    -------
    ObjectDrawing
        The enabled fill and perimeter, with the original perimeter available in Wireframe.

    Examples
    --------
    >>> from compas.geometry import Polygon
    >>> from compas.scene import Scene
    >>> polygon = Polygon([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]])
    >>> drawing = draw_polygon(Scene().add(polygon, show_boundary=False))
    >>> drawing.faces.shape
    (6, 6)
    >>> drawing.wireframe()[0].rows.shape
    (8, 6)

    """
    polygon = target.polygon
    faces = np.empty((0, 6), dtype=np.float32)
    if len(polygon.points) < 3:
        return ObjectDrawing(faces, ())

    if target.show_fill:
        tessellation = polygon.triangulated()
        positions = transform_points_numpy(tessellation.vertices, target.worldtransformation)
        positions = positions[np.asarray(tessellation.triangles, dtype=np.intp).reshape(-1)]
        color = target.color or Color.white()
        faces = np.column_stack((positions, np.broadcast_to(color.rgb, positions.shape))).astype(np.float32)

    boundary = partial(stroke_component, target, [*polygon.points, polygon.points[0]], target.boundary_width, color=target.boundary_color)
    components = (boundary(),) if target.show_boundary else ()
    snap_points = (faces[:, :3], *(batch.rows[:, :3] for batch in components))
    return ObjectDrawing(faces, components, boundary if target.show_fill and not target.show_boundary else None, snap_points=snap_points)
