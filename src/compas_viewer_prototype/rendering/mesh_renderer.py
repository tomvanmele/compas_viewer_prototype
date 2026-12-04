"""Draw a Core MeshObject as colored triangles."""

import numpy as np
from compas.datastructures import Mesh
from compas.geometry import transform_points_numpy
from compas.scene import MeshObject
from numpy.typing import NDArray


class MeshRenderer:
    """Prepare triangles using the mesh occurrence's placement and color.

    Examples
    --------
    >>> from compas.geometry import Box
    >>> mesh = Box(1, 1, 1).to_tessellation().to_mesh()
    >>> target = MeshObject(item=mesh)
    >>> MeshRenderer.draw(target).shape
    (36, 6)

    """

    @staticmethod
    def draw(target: MeshObject) -> NDArray[np.float32]:
        """Return world-space triangle vertices with one RGB color per row."""
        mesh = target.item
        if not isinstance(mesh, Mesh):
            raise TypeError(f"MeshObject {target.name!r} requires a Mesh binding. Received {type(mesh).__name__}.")

        vertices, faces = mesh.triangulated().to_vertices_and_faces()
        if not faces:
            return np.empty((0, 6), dtype=np.float32)

        positions = transform_points_numpy(vertices, target.worldtransformation)
        corners = positions[np.asarray(faces, dtype=np.intp).ravel()]
        color = target.color
        colors = np.broadcast_to(color.rgb if color is not None else (0.55, 0.62, 0.69), corners.shape)
        return np.column_stack((corners, colors)).astype(np.float32)
