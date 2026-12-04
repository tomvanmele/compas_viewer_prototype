"""Convert a visible Core mesh scene to position and color rows."""

import numpy as np
from compas.datastructures import Mesh
from compas.geometry import transform_points_numpy
from compas.scene import MeshObject, Scene
from numpy.typing import NDArray


def mesh_vertices(scene: Scene) -> NDArray[np.float32]:
    """Return triangle vertices in world coordinates with one color per occurrence."""
    batches = []
    for obj in scene.objects:
        if not obj.show or any(not parent.show for parent in obj.ancestors):
            continue
        if not isinstance(obj, MeshObject) or not isinstance(mesh := obj.item, Mesh):
            raise TypeError(f"The prototype draws only bound Mesh objects. Cannot draw {obj.name!r}.")
        vertices, faces = mesh.triangulated().to_vertices_and_faces()
        if not faces:
            continue
        positions = transform_points_numpy(vertices, obj.worldtransformation)
        corners = positions[np.asarray(faces, dtype=np.intp).ravel()]
        color = obj.color
        colors = np.broadcast_to(color.rgb if color is not None else (0.55, 0.62, 0.69), corners.shape)
        batches.append(np.column_stack((corners, colors)))
    if batches:
        return np.concatenate(batches).astype(np.float32)
    return np.empty((0, 6), dtype=np.float32)
