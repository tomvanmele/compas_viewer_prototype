"""Draw Core reference geometry as scene-owned strokes, markers, and faces."""

import numpy as np

from compas.colors import Color
from compas.geometry import Frame
from compas.geometry import Point
from compas.geometry import transform_points_numpy
from compas.scene import FrameObject
from compas.scene import GeometryObject
from compas.scene import PlaneObject
from compas.scene import VectorObject

from .point_renderer import point_component
from .scene_drawing import ComponentDrawing
from .scene_drawing import ObjectDrawing
from .stroke_renderer import stroke_component


def draw_frame(target: FrameObject) -> ObjectDrawing:
    """Draw the frame's red X, green Y, and blue Z axes and optional origin.

    Parameters
    ----------
    target
        The occurrence supplying the frame, display size, and appearance.

    Returns
    -------
    ObjectDrawing
        The enabled axis strokes and origin marker in world coordinates.

    Examples
    --------
    >>> occurrence = FrameObject(item=Frame.worldXY(), size=2)
    >>> draw_frame(occurrence).components[0].rows[-1, :3].tolist()
    [2.0, 0.0, 0.0]

    """
    frame = target.geometry
    components = _origin_marker(target, frame.point, show=target.show_origin)
    if target.linewidth > 0 and target.size > 0:
        axes = (frame.xaxis, frame.yaxis, frame.zaxis)
        colors = (Color.red(), Color.green(), Color.blue())
        components.extend(
            stroke_component(target, (frame.point, frame.point + axis * target.size), target.linewidth, color=color) for axis, color in zip(axes, colors, strict=True)
        )
    return ObjectDrawing(np.empty((0, 6), dtype=np.float32), tuple(components))


def draw_plane(target: PlaneObject) -> ObjectDrawing:
    """Draw the plane base and its independently visible normal.

    Parameters
    ----------
    target
        The occurrence supplying the analytic plane and its patch settings.

    Returns
    -------
    ObjectDrawing
        The enabled base and normal in world coordinates.

    Examples
    --------
    >>> from compas.geometry import Plane
    >>> occurrence = PlaneObject(item=Plane.worldXY(), size=2)
    >>> draw_plane(occurrence).faces.shape
    (6, 6)
    >>> [batch.rows.shape for batch in draw_plane(occurrence).wireframe()]
    [(1, 6), (8, 6)]

    """
    plane = target.plane
    components = _origin_marker(target, plane.point, show=target.show_base)
    faces = np.empty((0, 6), dtype=np.float32)
    if target.size <= 0:
        return ObjectDrawing(faces, tuple(components))

    width = target.linewidth if target.linewidth > 0 else 1.0
    if target.show_normal:
        tip = plane.point + plane.normal * target.size
        components.append(stroke_component(target, (plane.point, tip), width, color=target.linecolor, arrowhead=True))
    if not target.show_base:
        return ObjectDrawing(faces, tuple(components))

    frame = Frame.from_plane(plane)
    u = frame.xaxis * (target.size / 2)
    v = frame.yaxis * (target.size / 2)
    origin = frame.point
    corners = [origin - u - v, origin + u - v, origin + u + v, origin - u + v]
    positions = transform_points_numpy([tuple(corners[index]) for index in (0, 1, 2, 0, 2, 3)], target.worldtransformation)
    color = target.surfacecolor or target.color or Color.white()
    faces = np.column_stack((positions, np.broadcast_to(color.rgb, positions.shape))).astype(np.float32)
    components.append(stroke_component(target, [*corners, corners[0]], width, color=target.linecolor))
    return ObjectDrawing(faces, tuple(components))


def draw_vector(target: VectorObject) -> ObjectDrawing:
    """Draw an anchored vector with a shaft and a viewport arrowhead.

    Parameters
    ----------
    target
        The occurrence supplying the analytic vector, anchor, and appearance.

    Returns
    -------
    ObjectDrawing
        The arrow shaft and optional anchor marker in world coordinates.

    Examples
    --------
    >>> from compas.geometry import Vector
    >>> occurrence = VectorObject(item=Vector(2, 0, 0), anchor=Point(1, 0, 0))
    >>> draw_vector(occurrence).components[0].rows[:, :3].tolist()
    [[1.0, 0.0, 0.0], [3.0, 0.0, 0.0]]
    >>> draw_vector(occurrence).components[0].arrowhead
    True

    """
    anchor = target.anchor
    vector = target.vector
    components = _origin_marker(target, anchor, show=target.show_anchor)
    if target.linewidth > 0 and vector.length > 0:
        tip = anchor + vector
        components.append(stroke_component(target, (anchor, tip), target.linewidth, color=target.linecolor, arrowhead=True))
    return ObjectDrawing(np.empty((0, 6), dtype=np.float32), tuple(components))


def _origin_marker(target: GeometryObject, point: Point, *, show: bool) -> list[ComponentDrawing]:
    """Prepare the origin marker when its display channel is enabled.

    Parameters
    ----------
    target
        The occurrence supplying marker visibility, size, and color.
    point
        The marker position in item coordinates.
    show
        Whether the marker is visible.

    Returns
    -------
    list[ComponentDrawing]
        The visible marker batch, or an empty list.

    Examples
    --------
    >>> occurrence = FrameObject(item=Frame.worldXY(), pointsize=6.0)
    >>> _origin_marker(occurrence, Point(0, 0, 0), show=True)[0].size
    6.0

    """
    if show and target.pointsize > 0:
        return [point_component(target, (point,), target.pointsize, color=target.pointcolor)]
    return []
