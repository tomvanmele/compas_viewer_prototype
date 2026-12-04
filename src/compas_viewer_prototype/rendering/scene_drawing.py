"""Triangle data and the scene objects that own it."""

from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

import numpy as np
from numpy.typing import NDArray


@dataclass(frozen=True, slots=True)
class SceneDrawing:
    """World-space triangle rows and their per-object vertex ranges.

    Examples
    --------
    >>> drawing = SceneDrawing(np.empty((0, 6), dtype=np.float32), {})
    >>> drawing.pick(np.eye(4, dtype=np.float32), 50, 50, 100, 100) is None
    True

    """

    vertices: NDArray[np.float32]
    ranges: Mapping[UUID, range]

    def pick(self, matrix: NDArray[np.float32], x: float, y: float, width: int, height: int) -> UUID | None:
        """Return the nearest scene object on the clipped ray through a logical pixel."""
        if not len(self.vertices) or width <= 0 or height <= 0 or not (0 <= x < width and 0 <= y < height):
            return None

        clip_x = 2 * x / width - 1
        clip_y = 1 - 2 * y / height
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
            return None
        vertex = int(np.where(valid, distance, np.inf).argmin()) * 3
        return next((guid for guid, span in self.ranges.items() if vertex in span), None)
