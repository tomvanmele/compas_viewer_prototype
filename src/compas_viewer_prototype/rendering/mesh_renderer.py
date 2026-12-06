"""Convert the enabled channels of a Core MeshObject into drawing rows."""

from collections.abc import Sequence
from functools import partial
from typing import cast

import numpy as np

from compas.colors import ColorDict
from compas.datastructures import Mesh
from compas.geometry import transform_points_numpy
from compas.geometry import triangulate_polygon
from compas.scene import MeshObject

from .scene_drawing import ComponentDrawing
from .scene_drawing import ObjectDrawing
from .scene_drawing import Primitive
from .scene_drawing import VertexRows


def _rows(target: MeshObject, points: Sequence[Sequence[float]], colors: Sequence[Sequence[float]]) -> VertexRows:
    """Convert local mesh coordinates and component colors to world-space vertex rows.

    Parameters
    ----------
    target
        The Core scene occurrence being converted to drawing data.
    points
        The local XYZ coordinates to transform.
    colors
        One normalized RGB triple per point.

    Returns
    -------
    VertexRows
        The world-space XYZ and RGB rows used for drawing.

    Examples
    --------
    >>> from compas.geometry import Box
    >>> mesh = Box(1, 1, 1).to_polygonal_surface().to_mesh()
    >>> mesh_object = MeshObject(item=mesh)
    >>> rows = _rows(mesh_object, [(0, 0, 0)], [(1, 0, 0)])
    >>> rows.tolist()
    [[0.0, 0.0, 0.0, 1.0, 0.0, 0.0]]

    """
    if not points:
        return np.empty((0, 6), dtype=np.float32)
    positions = transform_points_numpy(points, target.worldtransformation)
    return np.column_stack((positions, colors)).astype(np.float32)


class MeshRenderer:
    """Prepare faces, edges, and vertices using the occurrence's Core settings.

    Examples
    --------
    >>> from compas.geometry import Box
    >>> mesh = Box(1, 1, 1).to_polygonal_surface().to_mesh()
    >>> mesh_object = MeshObject(item=mesh)
    >>> drawing = MeshRenderer.draw(mesh_object)
    >>> drawing.faces.shape
    (36, 6)

    """

    @staticmethod
    def draw(target: MeshObject) -> ObjectDrawing:
        """Prepare all enabled mesh channels.

        Parameters
        ----------
        target
            The Core scene occurrence being converted to drawing data.

        Returns
        -------
        ObjectDrawing
            Triangles and enabled point and line batches for the mesh occurrence.

        Examples
        --------
        >>> from compas.geometry import Box
        >>> mesh = Box(1, 1, 1).to_polygonal_surface().to_mesh()
        >>> mesh_object = MeshObject(item=mesh)
        >>> drawing = MeshRenderer.draw(mesh_object)
        >>> drawing.faces.shape
        (36, 6)

        """
        mesh = target.item
        if not isinstance(mesh, Mesh):
            raise TypeError(f"MeshObject {target.name!r} requires a Mesh binding. Received {type(mesh).__name__}.")

        return ObjectDrawing(MeshRenderer._faces(target, mesh), MeshRenderer._components(target, mesh), partial(MeshRenderer._face_outline, target, mesh))

    @staticmethod
    def _face_outline(target: MeshObject, mesh: Mesh) -> ComponentDrawing | None:
        """Prepare the topology edges of enabled faces for Wireframe mode.

        Parameters
        ----------
        target
            The occurrence providing face visibility and edge appearance.
        mesh
            The bound mesh providing the original face topology.

        Returns
        -------
        ComponentDrawing | None
            The face edges that are outside the authored edge batch, if any.

        Examples
        --------
        >>> from compas.geometry import Box
        >>> mesh = Box(1, 1, 1).to_polygonal_surface().to_mesh()
        >>> mesh_object = MeshObject(item=mesh)
        >>> outline = MeshRenderer._face_outline(mesh_object, mesh_object.mesh)
        >>> outline.rows.shape
        (24, 6)

        """
        if not target.show_faces:
            return None

        # Key by the undirected edge and retain one face's edge orientation.
        edges = {(min(u, v), max(u, v)): (u, v) for face in target.selected_faces() for u, v in mesh.face_halfedges(face)}
        if target.show_edges and target.edgewidth > 0:
            for u, v in target.selected_edges():
                edges.pop((min(u, v), max(u, v)), None)
        if not edges:
            return None

        edge_colors = cast(ColorDict, target.edgecolor)
        points = [point for edge in edges.values() for point in mesh.edge_coordinates(edge)]
        colors = [edge_colors[edge].rgb for edge in edges.values() for _ in range(2)]
        width = target.edgewidth if target.edgewidth > 0 else 1.0
        return ComponentDrawing(target.guid, Primitive.LINES, _rows(target, points, colors), width)

    @staticmethod
    def _faces(target: MeshObject, mesh: Mesh) -> VertexRows:
        """Triangulate the enabled mesh faces and assign their colors.

        Parameters
        ----------
        target
            The Core scene occurrence being converted to drawing data.
        mesh
            The bound mesh providing face polygons and colors.

        Returns
        -------
        VertexRows
            The XYZ and RGB rows of the triangles making up the visible faces.

        Examples
        --------
        >>> from compas.geometry import Box
        >>> mesh = Box(1, 1, 1).to_polygonal_surface().to_mesh()
        >>> mesh_object = MeshObject(item=mesh)
        >>> face_rows = MeshRenderer._faces(mesh_object, mesh_object.mesh)
        >>> face_rows.shape
        (36, 6)

        """
        points = []
        colors = []
        # These Core descriptors return ColorDict on reads and accept color inputs on writes.
        face_colors = cast(ColorDict, target.facecolor)
        vertex_colors = cast(ColorDict, target.vertexcolor)
        for face in target.selected_faces() if target.show_faces else ():
            keys = mesh.face_vertices(face)
            corners = [mesh.vertex_coordinates(key) for key in keys]
            triangles = [(0, 1, 2)] if len(keys) == 3 else triangulate_polygon(corners)
            for triangle in triangles:
                for index in triangle:
                    points.append(corners[index])
                    color = vertex_colors[keys[index]] if target.use_vertexcolors else face_colors[face]
                    colors.append(color.rgb)
        return _rows(target, points, colors)

    @staticmethod
    def _components(target: MeshObject, mesh: Mesh) -> tuple[ComponentDrawing, ...]:
        """Prepare enabled mesh edges and vertices with their display sizes.

        Parameters
        ----------
        target
            The Core scene occurrence being converted to drawing data.
        mesh
            The bound mesh providing the edge and vertex positions.

        Returns
        -------
        tuple[ComponentDrawing, ...]
            The enabled edge and vertex batches.

        Examples
        --------
        >>> from compas.geometry import Box
        >>> mesh = Box(1, 1, 1).to_polygonal_surface().to_mesh()
        >>> mesh_object = MeshObject(item=mesh)
        >>> mesh_object.show_edges = True
        >>> batches = MeshRenderer._components(mesh_object, mesh_object.mesh)
        >>> any(batch.primitive is Primitive.LINES for batch in batches)
        True

        """
        edges = target.selected_edges() if target.show_edges else ()
        vertices = target.selected_vertices() if target.show_vertices else ()
        components = []
        if edges and target.edgewidth > 0:
            points = [point for edge in edges for point in mesh.edge_coordinates(edge)]
            edge_colors = cast(ColorDict, target.edgecolor)
            colors = [edge_colors[edge].rgb for edge in edges for _ in range(2)]
            components.append(ComponentDrawing(target.guid, Primitive.LINES, _rows(target, points, colors), target.edgewidth))
        if vertices and target.vertexsize > 0:
            points = [mesh.vertex_coordinates(key) for key in vertices]
            vertex_colors = cast(ColorDict, target.vertexcolor)
            colors = [vertex_colors[key].rgb for key in vertices]
            components.append(ComponentDrawing(target.guid, Primitive.POINTS, _rows(target, points, colors), target.vertexsize))
        return tuple(components)
