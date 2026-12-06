"""Camera math shared by mouse, keyboard, and UI actions."""

from dataclasses import dataclass
from dataclasses import replace
from enum import StrEnum
from math import cos
from math import degrees
from math import exp
from math import isfinite
from math import pi
from math import radians
from math import sin
from math import tan

import numpy as np
from numpy.typing import NDArray


class View(StrEnum):
    """The camera orientations available in the prototype.

    Parameters
    ----------
    value
        The displayed preset name, such as Top or Perspective.

    Examples
    --------
    >>> camera = Camera(View.TOP)
    >>> camera.set_view(View.FRONT)
    >>> camera.view.value
    'Front'

    """

    PERSPECTIVE = "Perspective"
    TOP = "Top"
    FRONT = "Front"
    RIGHT = "Right"


_ANGLES = {
    View.PERSPECTIVE: (-55, 28),
    View.TOP: (-90, 90),
    View.FRONT: (-90, 0),
    View.RIGHT: (0, 0),
}
_DEFAULT_HALF_FOV = radians(20)


@dataclass(frozen=True, slots=True)
class CameraSettings:
    """Editable camera state, with angles in degrees and distances in scene units.

    Parameters
    ----------
    view
        The requested camera preset.
    target
        The world-space XYZ coordinates of the camera target.
    distance
        Camera distance from the target in scene units.
    yaw
        The horizontal orbit angle in degrees.
    pitch
        The vertical orbit angle in degrees.
    field_of_view
        The vertical perspective field of view in degrees for a landscape viewport.

    Examples
    --------
    ```python
    settings = CameraSettings(View.TOP, (0, 0, 0), 3.6, -90, 90, 40)
    ```

    """

    view: View
    target: tuple[float, float, float]
    distance: float
    yaw: float
    pitch: float
    field_of_view: float

    def with_view(self, view: View) -> "CameraSettings":
        """Return these settings aligned to the requested view preset.

        Parameters
        ----------
        view
            The requested camera preset.

        Returns
        -------
        CameraSettings
            A copy of the camera settings with the preset's view and angles.

        Examples
        --------
        ```python
        top = camera.settings.with_view(View.TOP)
        ```

        """
        yaw, pitch = _ANGLES[view]
        return replace(self, view=view, yaw=yaw, pitch=pitch)


class Camera:
    """Maintain one viewport's orientation, target, and zoom.

    Parameters
    ----------
    view
        The requested camera preset.
    field_of_view
        The vertical perspective field of view in degrees for a landscape viewport.

    Examples
    --------
    >>> camera = Camera(View.TOP)
    >>> points = np.array([[-2, -1, 0], [2, 1, 0]], dtype=np.float32)
    >>> camera.fit(points)
    >>> camera.set_clip_bounds(points)
    >>> camera.matrix(800, 600).shape
    (4, 4)

    """

    def __init__(self, view: View = View.PERSPECTIVE, field_of_view: float = 40.0) -> None:
        """Create a camera with the given preset and perspective field of view.

        Parameters
        ----------
        view
            The requested camera preset.
        field_of_view
            The vertical perspective field of view in degrees for a landscape viewport.

        Examples
        --------
        ```python
        camera = Camera(View.TOP)
        ```

        """
        self.target = np.zeros(3)
        self.radius = 1.0
        self.distance = 3.6
        self._clip_bounds = np.empty((0, 2, 3), dtype=np.float64)
        self.set_view(view)
        self.set_field_of_view(field_of_view)

    @property
    def field_of_view(self) -> float:
        """The vertical perspective field of view in degrees for a landscape viewport.

        Returns
        -------
        float
            The vertical perspective field of view in degrees for a landscape viewport.

        Examples
        --------
        ```python
        camera.field_of_view
        ```

        """
        return self._field_of_view

    @property
    def settings(self) -> CameraSettings:
        """Capture the camera's editable state after navigation.

        Returns
        -------
        CameraSettings
            Capture the camera's editable state after navigation.

        Examples
        --------
        ```python
        camera.settings
        ```

        """
        x, y, z = self.target
        return CameraSettings(
            view=self.view,
            target=(float(x), float(y), float(z)),
            distance=self.distance,
            yaw=degrees(self.yaw),
            pitch=degrees(self.pitch),
            field_of_view=self.field_of_view,
        )

    def set_settings(self, settings: CameraSettings) -> None:
        """Apply one validated camera state while keeping orthographic presets aligned.

        Parameters
        ----------
        settings
            The replacement settings.

        Examples
        --------
        ```python
        camera.set_settings(camera.settings.with_view(View.FRONT))
        ```

        """
        view = View(settings.view)
        if view != View.PERSPECTIVE:
            settings = settings.with_view(view)
        target = np.array(settings.target, dtype=float)
        if target.shape != (3,) or not np.isfinite(target).all():
            raise ValueError("Camera target must contain three finite coordinates.")
        if not isfinite(settings.distance) or settings.distance <= 0:
            raise ValueError("Camera distance must be positive and finite.")
        if not isfinite(settings.yaw) or not -90 <= settings.pitch <= 90:
            raise ValueError("Yaw must be finite and pitch must be between −90 and 90 degrees.")

        self.set_field_of_view(settings.field_of_view)
        self.view = view
        self.target = target
        self.distance = settings.distance
        self.yaw = radians(settings.yaw)
        self.pitch = radians(settings.pitch)

    def set_field_of_view(self, degrees: float) -> None:
        """Set the perspective field of view in degrees.

        Parameters
        ----------
        degrees
            The perspective field of view in degrees.

        Examples
        --------
        ```python
        camera.set_field_of_view(60)
        ```

        """
        if not 1 <= degrees <= 179:
            raise ValueError("Field of view must be between 1 and 179 degrees.")
        self._field_of_view = degrees

    def set_view(self, view: View) -> None:
        """Align the camera with a named view.

        Parameters
        ----------
        view
            The requested camera preset.

        Examples
        --------
        ```python
        camera.set_view(View.TOP)
        ```

        """
        self.view = view
        yaw, pitch = _ANGLES[view]
        self.yaw = radians(yaw)
        self.pitch = radians(pitch)

    def fit(self, points: NDArray[np.float32]) -> None:
        """Center the visible points and fit a sphere enclosing them.

        Parameters
        ----------
        points
            The XYZ coordinates in world space.

        Examples
        --------
        ```python
        camera.fit(np.array([[0, 0, 0], [1, 2, 3]], dtype=np.float32))
        ```

        """
        if len(points):
            low = points.min(axis=0).astype(float)
            high = points.max(axis=0).astype(float)
            self.target = (low + high) / 2
            radius = float(np.linalg.norm(high - low) / 2)
            self.radius = max(radius, 1e-6) if radius else 1.0
        else:
            self.target = np.zeros(3)
            self.radius = 1.0
        self.distance = self.radius * 3.6 * sin(_DEFAULT_HALF_FOV) / sin(self._half_fov())

    def set_clip_bounds(self, *point_sets: NDArray[np.float32]) -> None:
        """Set depth bounds for the visible geometry and guides without reframing the view.

        Parameters
        ----------
        point_sets
            XYZ point arrays used to calculate clipping bounds.

        Examples
        --------
        ```python
        camera.set_clip_bounds(drawing.positions(), guide_vertices[:, :3])
        ```

        """
        bounds = [(points.min(axis=0), points.max(axis=0)) for points in point_sets if len(points)]
        self._clip_bounds = np.asarray(bounds, dtype=np.float64).reshape(-1, 2, 3)

    def orbit(self, dx: float, dy: float) -> None:
        """Rotate about the target in Perspective using viewport drag distances.

        Parameters
        ----------
        dx
            Horizontal drag distance in logical pixels.
        dy
            Vertical drag distance in logical pixels.

        Examples
        --------
        ```python
        camera.orbit(dx=20, dy=-10)
        ```

        """
        if self.view != View.PERSPECTIVE:
            return
        self.yaw -= dx * 0.008
        limit = pi / 2 - 0.001
        self.pitch = float(np.clip(self.pitch + dy * 0.008, -limit, limit))

    def pan(self, dx: float, dy: float, width: int, height: int) -> None:
        """Translate the target in the screen plane.

        Parameters
        ----------
        dx
            Horizontal drag distance in logical pixels.
        dy
            Vertical drag distance in logical pixels.
        width
            The width in pixels.
        height
            The height in pixels.

        Examples
        --------
        ```python
        camera.pan(dx=20, dy=-10, width=800, height=600)
        ```

        """
        right, up, _ = self._axes()
        units_per_pixel = 2 * self._half_height(width, height) / max(1, height)
        self.target += units_per_pixel * (dy * up - dx * right)

    def zoom(self, steps: float) -> None:
        """Move the camera toward or away from its target.

        Parameters
        ----------
        steps
            Signed wheel steps, with positive values zooming in.

        Examples
        --------
        ```python
        camera.zoom(steps=1)
        ```

        """
        distance = self.distance * exp(-0.15 * float(np.clip(steps, -20, 20)))
        radius = self.radius
        if len(self._clip_bounds):
            low = self._clip_bounds[:, 0, :].min(axis=0)
            high = self._clip_bounds[:, 1, :].max(axis=0)
            radius = max(radius, float(np.linalg.norm(high - low) / 2))
        # A smaller visible extent should not snap the current zoom.
        maximum_distance = max(self.distance, radius * 1_000)
        self.distance = float(np.clip(distance, self.radius * 0.02, maximum_distance))

    def world_axes_in_view(self) -> NDArray[np.float64]:
        """Return the world X, Y, and Z axes in camera coordinates, one per row.

        Returns
        -------
        NDArray[np.float64]
            The camera-space directions of the world X, Y, and Z axes, one axis per row.

        Examples
        --------
        ```python
        x_axis, y_axis, z_axis = camera.world_axes_in_view()
        ```

        """
        return np.column_stack(self._axes())

    def matrix(self, width: int, height: int) -> NDArray[np.float32]:
        """Return the world-to-clip transform.

        Parameters
        ----------
        width
            The width in pixels.
        height
            The height in pixels.

        Returns
        -------
        NDArray[np.float32]
            The 4 by 4 matrix that transforms world coordinates to clip coordinates.

        Examples
        --------
        ```python
        world_to_clip = camera.matrix(800, 600)
        ```

        """
        right, up, back = self._axes()
        perspective = self.view == View.PERSPECTIVE
        depth = self.distance if perspective else self.radius * 3.6
        eye = self.target + depth * back
        view = np.eye(4)
        view[:3, :3] = [right, up, back]
        view[:3, 3] = -(view[:3, :3] @ eye)

        top = self._half_height(width, height)
        side = top * max(1, width) / max(1, height)
        near, far = self._depth_range(back, depth, perspective)
        projection = np.zeros((4, 4))
        if perspective:
            projection[0, 0] = depth / side
            projection[1, 1] = depth / top
            projection[2, 2] = -(far + near) / (far - near)
            projection[2, 3] = -2 * far * near / (far - near)
            projection[3, 2] = -1
        else:
            projection[0, 0] = 1 / side
            projection[1, 1] = 1 / top
            projection[2, 2] = -2 / (far - near)
            projection[2, 3] = -(far + near) / (far - near)
            projection[3, 3] = 1
        return (projection @ view).astype(np.float32)

    def _axes(self) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
        """Calculate the camera's right, up, and back directions in world coordinates.

        Returns
        -------
        tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]
            The right, up, and back unit vectors, in that order.

        Examples
        --------
        ```python
        right, up, back = camera._axes()
        ```

        """
        right = np.array([-sin(self.yaw), cos(self.yaw), 0.0])
        back = np.array([cos(self.pitch) * cos(self.yaw), cos(self.pitch) * sin(self.yaw), sin(self.pitch)])
        return right, np.cross(back, right), back

    def _half_height(self, width: int, height: int) -> float:
        """Calculate the view's vertical half-span at the target.

        Parameters
        ----------
        width
            The width in pixels.
        height
            The height in pixels.

        Returns
        -------
        float
            The vertical half-span in scene units.

        Examples
        --------
        ```python
        half_span = camera._half_height(800, 600)
        ```

        """
        return self.distance * tan(self._half_fov()) / min(1, max(1, width) / max(1, height))

    def _half_fov(self) -> float:
        """Calculate the angular half-height used by the current projection.

        Returns
        -------
        float
            The angular half-height in radians.

        Examples
        --------
        ```python
        half_angle = camera._half_fov()
        ```

        """
        return radians(self.field_of_view / 2) if self.view == View.PERSPECTIVE else _DEFAULT_HALF_FOV

    def _depth_range(self, back: NDArray[np.float64], depth: float, perspective: bool) -> tuple[float, float]:
        """Calculate the near and far clipping distances for the projection.

        Parameters
        ----------
        back
            The world-space unit vector pointing back from the target toward the eye.
        depth
            The eye-to-target depth along the camera's back axis.
        perspective
            Whether to use perspective clipping limits.

        Returns
        -------
        tuple[float, float]
            The near and far distances, in that order.

        Examples
        --------
        ```python
        near, far = camera._depth_range(back, camera.distance, perspective=True)
        ```

        """
        near, far = depth - 2 * self.radius, depth + 2 * self.radius
        if len(self._clip_bounds):
            # Project each bounding box onto the viewing axis, measured from the eye.
            offsets = (self.target - self._clip_bounds) * back
            near = depth + float(offsets.min(axis=1).sum(axis=1).min())
            far = depth + float(offsets.max(axis=1).sum(axis=1).max())

        minimum_near = depth * 0.001
        margin = max((far - near) * 0.01, minimum_near)
        near -= margin
        far += margin
        if perspective:
            near = max(near, minimum_near)
            far = max(far, near + margin)
        return near, far
