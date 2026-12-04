"""Check the Core Scene to viewport boundary without a graphics context."""

import numpy as np
import pytest
from compas.datastructures import Mesh
from compas.geometry import Box, Point, Translation
from compas.scene import MeshObject, Scene

from compas_viewer_prototype import ViewportConfig
from compas_viewer_prototype.editor import DocumentChange, SceneDocument
from compas_viewer_prototype.interaction import Camera, View
from compas_viewer_prototype.rendering import MeshRenderer, ScenePresenter, SceneRenderer
from compas_viewer_prototype.rendering.viewport_helpers import grid_vertices
from compas_viewer_prototype.theme import LIGHT_THEME


def test_mesh_conversion_keeps_occurrence_placement_and_visibility():
    scene = Scene(context="ViewerPrototype")
    mesh = Box(1, 1, 1).to_tessellation().to_mesh()
    scene.add(mesh)
    visible = scene.add(mesh)
    visible.transformation = Translation.from_vector([2, 0, 0])
    scene.add(mesh, show=False)

    vertices = SceneRenderer().draw(scene).vertices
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


@pytest.mark.parametrize("view", [View.PERSPECTIVE, View.FRONT])
@pytest.mark.parametrize(("size", "zoom_events"), [(1.0, 1), (0.002, 3)])
def test_zoom_out_keeps_the_full_world_grid_in_the_clip_volume(view, size, zoom_events):
    camera = Camera(view)
    center = np.array([0, 0, 4])
    scene = np.array([center - size / 2, center + size / 2], dtype=np.float32)
    config = ViewportConfig()
    guides = grid_vertices(config.grid_spacing, config.grid_steps, LIGHT_THEME)[:, :3]
    camera.fit(scene)
    fitted_distance = camera.distance
    camera.set_clip_bounds(scene, guides)
    np.testing.assert_array_equal(camera.target, center)
    assert camera.distance == fitted_distance

    for _ in range(zoom_events):
        camera.zoom(-20)

    positions = np.concatenate((scene, guides))
    points = np.column_stack((positions, np.ones(len(positions))))
    clip = points @ camera.matrix(800, 600).T
    assert np.all(clip[:, 3] > 0)
    assert np.max(np.abs(clip[:, :3] / clip[:, 3:])) < 1


def test_dispatch_prefers_specific_registration_and_keeps_it_local():
    class WallObject(MeshObject):
        pass

    scene = Scene(context="ViewerPrototype")
    mesh = Box(1, 1, 1).to_tessellation().to_mesh()
    wall = WallObject(item=mesh)
    scene.add_object(wall)
    fallback = SceneRenderer().draw(scene).vertices

    def draw_wall(target: WallObject):
        assert target is wall
        vertices = MeshRenderer.draw(target)
        vertices[:, 3:] = [0, 1, 0]
        return vertices

    renderer = SceneRenderer()
    renderer.register(WallObject, draw_wall)
    np.testing.assert_allclose(renderer.draw(scene).vertices[:, 3:], np.broadcast_to([0, 1, 0], (36, 3)))
    np.testing.assert_allclose(SceneRenderer().draw(scene).vertices, fallback)

    with pytest.raises(ValueError, match="Renderer already registered for WallObject"):
        renderer.register(WallObject, draw_wall)


def test_unsupported_visible_objects_report_the_scene_object_type():
    scene = Scene(context="ViewerPrototype")
    target = scene.add(Point(0, 0, 0), name="Survey marker")
    with pytest.raises(TypeError, match=f"No renderer for {type(target).__name__} 'Survey marker'"):
        SceneRenderer().draw(scene)

    target.show = False
    assert SceneRenderer().draw(scene).vertices.shape == (0, 6)


def test_picking_returns_foreground_object_and_ignores_empty_pixels():
    scene = Scene(context="ViewerPrototype")
    triangle = Mesh.from_vertices_and_faces([[-0.5, -0.5, 0], [0.5, -0.5, 0], [0, 0.5, 0]], [[0, 1, 2]])
    scene.add(triangle, name="Back")
    front = scene.add(triangle, name="Front")
    front.transformation = Translation.from_vector([0, 0, -0.5])
    drawing = SceneRenderer().draw(scene)
    matrix = np.eye(4, dtype=np.float32)
    assert drawing.pick(matrix, 50, 50, 100, 100) == front.guid
    assert drawing.pick(matrix, 5, 5, 100, 100) is None
    assert drawing.pick(matrix, -1, 50, 100, 100) is None


def test_groups_highlight_drawable_descendants_without_own_geometry():
    scene = Scene(context="ViewerPrototype")
    mesh = Box(1, 1, 1).to_tessellation().to_mesh()
    group = scene.add_group("Building")
    branch = scene.add_group("Floor", parent=group)
    child = branch.add(mesh, name="Child")
    other = scene.add(mesh, name="Independent")
    presenter = ScenePresenter(SceneDocument(scene), SceneRenderer())

    assert set(presenter.drawing.ranges) == {child.guid, other.guid}
    assert presenter.highlighted_objects((group.guid, child.guid)) == (child.guid,)

    group.show = False
    presenter.refresh(DocumentChange.SCENE)
    assert set(presenter.drawing.ranges) == {other.guid}
    assert presenter.highlighted_objects((group.guid, other.guid)) == (other.guid,)


def test_world_grid_has_fixed_extent_and_separate_colored_axes():
    defaults = ViewportConfig()
    vertices = grid_vertices(defaults.grid_spacing, defaults.grid_steps, LIGHT_THEME)
    expected_axes = [[-10, 0], [10, 0], [0, -10], [0, 10]]
    np.testing.assert_array_equal(vertices[-4:, :2], expected_axes)
    np.testing.assert_allclose(vertices[-4:, 3:], [LIGHT_THEME.x_axis] * 2 + [LIGHT_THEME.y_axis] * 2)
    regular_lines = vertices[:-4, :2].reshape(-1, 2, 2)
    assert len(regular_lines) == 40
    assert not np.any((regular_lines == 0).all(axis=1))
    np.testing.assert_array_equal(vertices[:, :2].min(axis=0), [-10, -10])
    np.testing.assert_array_equal(vertices[:, :2].max(axis=0), [10, 10])

    scaled = grid_vertices(0.5, 3, LIGHT_THEME)
    np.testing.assert_array_equal(scaled[:, :2].max(axis=0), [1.5, 1.5])
