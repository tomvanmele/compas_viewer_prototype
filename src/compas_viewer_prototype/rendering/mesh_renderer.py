"""Convert the enabled channels of a Core MeshObject into drawing rows."""

from collections.abc import Sequence

import numpy as np
from compas.datastructures import Mesh
from compas.geometry import transform_points_numpy, triangulate_polygon
from compas.scene import MeshObject

from .scene_drawing import ComponentDrawing, ObjectDrawing, Primitive, VertexRows


def _rows(target: MeshObject, points: Sequence[Sequence[float]], colors: Sequence[Sequence[float]]) -> VertexRows:
    if not points:
        return np.empty((0, 6), dtype=np.float32)
    positions = transform_points_numpy(points, target.worldtransformation)
    return np.column_stack((positions, colors)).astype(np.float32)


class MeshRenderer:
    """Prepare faces, edges, and vertices using the occurrence's Core settings."""

    @staticmethod
    def draw(target: MeshObject) -> ObjectDrawing:
        """Prepare all enabled mesh channels."""
        mesh = target.item
        if not isinstance(mesh, Mesh):
            raise TypeError(f"MeshObject {target.name!r} requires a Mesh binding. Received {type(mesh).__name__}.")

        return ObjectDrawing(MeshRenderer._faces(target, mesh), MeshRenderer._components(target, mesh))

    @staticmethod
    def _faces(target: MeshObject, mesh: Mesh) -> VertexRows:
        points = []
        colors = []
        for face in target.selected_faces() if target.show_faces else ():
            keys = mesh.face_vertices(face)
            corners = [mesh.vertex_coordinates(key) for key in keys]
            triangles = [(0, 1, 2)] if len(keys) == 3 else triangulate_polygon(corners)
            for triangle in triangles:
                for index in triangle:
                    points.append(corners[index])
                    color = target.vertexcolor[keys[index]] if target.use_vertexcolors else target.facecolor[face]
                    colors.append(color.rgb)
        return _rows(target, points, colors)

    @staticmethod
    def _components(target: MeshObject, mesh: Mesh) -> tuple[ComponentDrawing, ...]:
        """Prepare enabled mesh edges and vertices with their display sizes."""
        edges = target.selected_edges() if target.show_edges else ()
        vertices = target.selected_vertices() if target.show_vertices else ()
        components = []
        if edges and target.edgewidth > 0:
            points = [point for edge in edges for point in mesh.edge_coordinates(edge)]
            colors = [target.edgecolor[edge].rgb for edge in edges for _ in range(2)]
            components.append(
                ComponentDrawing(target.guid, Primitive.LINES, _rows(target, points, colors), target.edgewidth)
            )
        if vertices and target.vertexsize > 0:
            points = [mesh.vertex_coordinates(key) for key in vertices]
            colors = [target.vertexcolor[key].rgb for key in vertices]
            components.append(
                ComponentDrawing(target.guid, Primitive.POINTS, _rows(target, points, colors), target.vertexsize)
            )
        return tuple(components)
