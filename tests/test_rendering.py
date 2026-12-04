"""Check the Core Scene to viewport boundary without a graphics context."""

import numpy as np
from compas.geometry import Box, Translation
from compas.scene import Scene

from compas_viewer_prototype.interaction import Camera, View
from compas_viewer_prototype.rendering import mesh_vertices


def test_mesh_conversion_keeps_occurrence_placement_and_visibility():
    scene = Scene(context="ViewerPrototype")
    mesh = Box(1, 1, 1).to_tessellation().to_mesh()
    scene.add(mesh)
    visible = scene.add(mesh)
    visible.transformation = Translation.from_vector([2, 0, 0])
    scene.add(mesh, show=False)

    vertices = mesh_vertices(scene)
    assert vertices.shape == (72, 6)
    np.testing.assert_allclose(vertices[:36, :3] + [2, 0, 0], vertices[36:, :3])
    assert mesh.number_of_faces() == 12


def test_top_view_fits_geometry_in_a_portrait_viewport():
    camera = Camera()
    corners = np.array([[-3, -2, 1], [3, 2, 1]], dtype=np.float32)
    camera.fit(corners)
    camera.set_view(View.TOP)
    points = np.column_stack((corners, np.ones(2)))
    clip = points @ camera.matrix(240, 420).T
    assert np.max(np.abs(clip[:, :2] / clip[:, 3:])) < 1
