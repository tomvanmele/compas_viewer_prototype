"""Drawing data and the scene objects that own it."""

from collections.abc import Callable
from collections.abc import Mapping
from dataclasses import dataclass
from enum import IntEnum
from uuid import UUID

import numpy as np
from numpy.typing import NDArray

type VertexRows = NDArray[np.float32]

_LINE_PICK_RADIUS = 4.0  # Logical pixels from the projected centerline.


class Primitive(IntEnum):
    """The number of rows that form a component primitive.

    Parameters
    ----------
    value
        The number of rows per primitive.

    Examples
    --------
    ```python
    rows_per_segment = int(Primitive.LINES)
    ```

    """

    POINTS = 1
    LINES = 2


@dataclass(frozen=True, slots=True)
class ComponentDrawing:
    """A batch of styled points or line segments.

    Parameters
    ----------
    guid
        The scene occurrence that owns this drawing batch.
    primitive
        The drawing mode for the component rows.
    rows
        Packed world-space XYZ and RGB vertex rows.
    size
        Point diameter or line width in logical pixels.

    Examples
    --------
    ```python
    batch = ComponentDrawing(occurrence.guid, Primitive.POINTS, rows, 6.0)
    ```

    """

    guid: UUID
    primitive: Primitive
    rows: VertexRows
    size: float

    def pick_depth(self, matrix: VertexRows, screen: NDArray[np.float64], viewport: NDArray[np.float64]) -> float:
        """Return the closest projected depth of a direct hit, or infinity.

        Parameters
        ----------
        matrix
            The world-to-clip transform.
        screen
            The cursor position in normalized device coordinates.
        viewport
            Half the viewport width and height in logical pixels.

        Returns
        -------
        float
            The normalized depth of the frontmost hit, or infinity.

        Examples
        --------
        ```python
        depth = batch.pick_depth(np.eye(4, dtype=np.float32), np.zeros(2), np.array([400, 300]))
        ```

        """
        depth, _ = self._pick_hit(matrix, screen, viewport)
        return depth

    def _pick_hit(self, matrix: VertexRows, screen: NDArray[np.float64], viewport: NDArray[np.float64]) -> tuple[float, float]:
        """Return the nearest direct hit depth and the distance to the nearest line.

        Parameters
        ----------
        matrix
            The world-to-clip transform.
        screen
            The cursor position in normalized device coordinates.
        viewport
            Half the viewport width and height in logical pixels.

        Returns
        -------
        tuple[float, float]
            The direct-hit depth and the distance to the nearest line, or infinity for either missing result.

        Examples
        --------
        ```python
        depth, distance = batch._pick_hit(matrix, screen, viewport_half_size)
        ```

        """
        points = np.column_stack((self.rows[:, :3], np.ones(len(self.rows)))) @ matrix.T
        points = points.reshape(-1, int(self.primitive), 4)
        if self.primitive is Primitive.LINES:
            for sign in (-1, 1):
                depth = points[:, :, 3] + sign * points[:, :, 2]
                points, depth = points[(depth >= 0).any(axis=1)], depth[(depth >= 0).any(axis=1)]
                for end in (0, 1):
                    outside = depth[:, end] < 0
                    a, b = points[outside, end], points[outside, 1 - end]
                    fraction = depth[outside, end] / (depth[outside, end] - depth[outside, 1 - end])
                    points[outside, end] = a + fraction[:, None] * (b - a)
        points = points[(points[:, :, 3] > 0).all(axis=1)]
        projected = points[:, :, :3] / points[:, :, 3:]
        start = projected[:, 0]
        offset = (screen - start[:, :2]) * viewport
        if self.primitive is Primitive.POINTS:
            distance = np.max(np.abs(offset), axis=1)
            depths = start[:, 2]
            hits = distance <= self.size / 2
            line_distance = np.inf
        else:
            direction = projected[:, 1] - start
            pixels = direction[:, :2] * viewport
            lengths = np.einsum("ij,ij->i", pixels, pixels)
            fraction = np.divide(np.einsum("ij,ij->i", offset, pixels), lengths, out=np.zeros_like(lengths), where=lengths > 0)
            on_segment = (fraction >= 0) & (fraction <= 1)
            fraction = np.clip(fraction, 0, 1)
            distance = np.linalg.norm(offset - fraction[:, None] * pixels, axis=1)
            depths = start[:, 2] + fraction * direction[:, 2]
            valid = (lengths > 0) & (np.abs(depths) <= 1)
            hits = (distance <= self.size / 2) & on_segment & valid
            line_distance = np.min(distance[valid], initial=np.inf)
        depth = np.min(depths[hits & (np.abs(depths) <= 1)], initial=np.inf)
        return float(depth), float(line_distance)


@dataclass(frozen=True, slots=True)
class ObjectDrawing:
    """Face triangles and optional component batches from one renderer.

    Parameters
    ----------
    faces
        The packed XYZ and RGB rows for face triangles.
    components
        The batches of styled point and line geometry.
    face_outline
        Optional factory for the edges of the displayed faces, evaluated in Wireframe mode.

    Examples
    --------
    ```python
    drawing = ObjectDrawing(np.empty((0, 6), dtype=np.float32), (batch,))
    ```

    """

    faces: VertexRows
    components: tuple[ComponentDrawing, ...]
    face_outline: Callable[[], ComponentDrawing | None] | None = None

    def wireframe(self, guid: UUID) -> tuple[ComponentDrawing, ...]:
        """Combine native drawing channels with the edges of the visible faces.

        Parameters
        ----------
        guid
            The GUID of the scene object that owns the drawing.

        Returns
        -------
        tuple[ComponentDrawing, ...]
            Point and line batches for Wireframe mode.

        Examples
        --------
        ```python
        batches = drawing.wireframe(occurrence.guid)
        ```

        """
        if self.face_outline is not None:
            outline = self.face_outline()
        elif len(self.faces):
            triangles = self.faces.reshape(-1, 3, 6)
            edges = triangles[:, [0, 1, 1, 2, 2, 0], :].reshape(-1, 6)
            outline = ComponentDrawing(guid, Primitive.LINES, edges, 1.0)
        else:
            outline = None
        return (outline, *self.components) if outline is not None else self.components


@dataclass(frozen=True, slots=True)
class SceneDrawing:
    """World-space triangle rows and their per-object vertex ranges.

    Parameters
    ----------
    vertices
        The packed world-space XYZ and RGB rows for scene triangles.
    ranges
        The triangle row range owned by each scene occurrence.
    components
        The batches of styled point and line geometry.

    Examples
    --------
    >>> drawing = SceneDrawing(np.empty((0, 6), dtype=np.float32), {})
    >>> drawing.pick(np.eye(4, dtype=np.float32), 50, 50, 100, 100) is None
    True

    """

    vertices: VertexRows
    ranges: Mapping[UUID, range]
    components: tuple[ComponentDrawing, ...] = ()

    @property
    def object_guids(self) -> frozenset[UUID]:
        """Return the scene objects with drawn faces, edges, or vertices.

        Returns
        -------
        frozenset[UUID]
            Return the scene objects with drawn faces, edges, or vertices.

        Examples
        --------
        ```python
        drawing.object_guids
        ```

        """
        return frozenset(self.ranges).union(batch.guid for batch in self.components)

    def positions(self, guids: frozenset[UUID] | None = None) -> VertexRows:
        """Return the positions used to fit and clip the enabled drawing channels.

        Parameters
        ----------
        guids
            The scene occurrence identifiers.

        Returns
        -------
        VertexRows
            The XYZ coordinates to include when framing the selected geometry.

        Examples
        --------
        ```python
        points = drawing.positions(frozenset([occurrence.guid]))
        ```

        """
        positions = [self.vertices[:, :3]] if guids is None else [self.vertices[span.start : span.stop, :3] for guid, span in self.ranges.items() if guid in guids]
        positions.extend(batch.rows[:, :3] for batch in self.components if guids is None or batch.guid in guids)
        return np.concatenate(positions) if positions else self.vertices[:0, :3]

    def pick(self, matrix: NDArray[np.float32], x: float, y: float, width: int, height: int) -> UUID | None:
        """Pick under the cursor first, then look for a nearby line in logical pixels.

        Parameters
        ----------
        matrix
            The world-to-clip transform.
        x
            The horizontal cursor coordinate in logical pixels.
        y
            The vertical cursor coordinate in logical pixels.
        width
            The width in pixels.
        height
            The height in pixels.

        Returns
        -------
        UUID | None
            The GUID of the picked occurrence, or None when there is no hit.

        Examples
        --------
        ```python
        hit = drawing.pick(camera.matrix(800, 600), 400, 300, 800, 600)
        ```

        """
        if width <= 0 or height <= 0 or not (0 <= x < width and 0 <= y < height):
            return None

        screen = np.array([2 * x / width - 1, 1 - 2 * y / height])
        viewport = np.array([width / 2, height / 2])
        guid, depth = self._pick_triangle(matrix, *screen)
        nearby_guid, nearby_distance = None, np.inf
        for component in self.components:
            candidate, line_distance = component._pick_hit(matrix, screen, viewport)
            if np.isfinite(candidate) and candidate <= depth + 1e-7:
                guid, depth = component.guid, candidate
            if line_distance <= _LINE_PICK_RADIUS and line_distance < nearby_distance:
                nearby_guid, nearby_distance = component.guid, line_distance
        return nearby_guid if guid is None else guid

    def _pick_triangle(self, matrix: VertexRows, clip_x: float, clip_y: float) -> tuple[UUID | None, float]:
        """Find the nearest intersected face inside the clip volume.

        Parameters
        ----------
        matrix
            The world-to-clip transform.
        clip_x
            The horizontal normalized device coordinate of the pick.
        clip_y
            The vertical normalized device coordinate of the pick.

        Returns
        -------
        tuple[UUID | None, float]
            The hit occurrence GUID and clip-space depth, or None and infinity for a miss.

        Examples
        --------
        ```python
        hit, depth = drawing._pick_triangle(matrix, 0.0, 0.0)
        ```

        """
        if not len(self.vertices):
            return None, np.inf
        clip = np.array([[clip_x, clip_y, -1, 1], [clip_x, clip_y, 1, 1]])
        world = np.linalg.solve(matrix.astype(np.float64), clip.T).T
        near, far = world[:, :3] / world[:, 3:]
        direction = far - near
        triangles = self.vertices[:, :3].reshape(-1, 3, 3).astype(np.float64)
        start, end, other = triangles.transpose(1, 0, 2)
        edge1, edge2 = end - start, other - start

        # Möller–Trumbore intersection, with the ray limited to the clip volume.
        cross = np.cross(direction, edge2)
        determinant = np.einsum("ij,ij->i", edge1, cross)
        threshold = np.finfo(float).eps * np.linalg.norm(edge1, axis=1) * np.linalg.norm(cross, axis=1)
        valid = np.abs(determinant) > threshold
        inverse = np.divide(1.0, determinant, out=np.zeros_like(determinant), where=valid)
        offset = near - start
        u = np.einsum("ij,ij->i", offset, cross) * inverse
        cross = np.cross(offset, edge1)
        v = (cross @ direction) * inverse
        distance = np.einsum("ij,ij->i", edge2, cross) * inverse
        valid &= (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (distance >= 0) & (distance <= 1)
        if not valid.any():
            return None, np.inf
        nearest = np.where(valid, distance, np.inf).argmin()
        hit = matrix @ np.append(near + distance[nearest] * direction, 1)
        guid = next((guid for guid, span in self.ranges.items() if nearest * 3 in span), None)
        return guid, float(hit[2] / hit[3])
