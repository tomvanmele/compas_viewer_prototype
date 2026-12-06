"""Display a mesh, point, and circle with the stock Viewer layout."""

from compas.geometry import Box
from compas.geometry import Circle
from compas.geometry import Frame
from compas.geometry import Point
from compas.scene import Scene
from compas_viewer_prototype import SceneDocument
from compas_viewer_prototype import Viewer

scene = Scene()

scene.add(
    Box(1, 1, 1).to_polygonal_surface().to_mesh(),
    color="ff0000",
    show_vertices=True,
)

scene.add(Point(3, 0, 0), pointsize=10)

scene.add(Circle(2.0, frame=Frame([2, 1, 0])))

doc = SceneDocument(scene)

Viewer(doc).show()
