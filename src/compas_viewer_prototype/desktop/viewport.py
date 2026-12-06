"""Host the OpenGL renderer and translate Qt input to camera operations."""

from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import UUID

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QSurfaceFormat
from PySide6.QtOpenGLWidgets import QOpenGLWidget

from ..config import GridSettings
from ..interaction import Camera, View
from ..rendering import SceneDrawing
from ..rendering.opengl_renderer import OpenGLRenderer
from ..rendering.viewport_helpers import grid_vertices
from ..theme import LIGHT_THEME, Theme, ViewportColors
from .orientation_overlay import OrientationOverlay

if TYPE_CHECKING:
    import numpy as np
    from numpy.typing import NDArray
    from PySide6.QtGui import QKeyEvent, QMouseEvent, QResizeEvent, QWheelEvent

    from ..config import ViewportConfig
    from ..interaction import CameraSettings


def surface_format(samples: int = 4) -> QSurfaceFormat:
    """Use the same core profile for the viewport and Qt's compositor."""
    fmt = QSurfaceFormat()
    fmt.setVersion(3, 3)
    fmt.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
    fmt.setDepthBufferSize(24)
    fmt.setSamples(samples)
    return fmt


class Viewport(QOpenGLWidget):
    """Draw mesh data and handle viewport navigation independently of the window layout.

    Examples
    --------
    >>> from PySide6.QtWidgets import QApplication
    >>> import numpy as np
    >>> from compas_viewer_prototype import ViewportConfig
    >>> app = QApplication.instance()
    >>> if app is None:
    ...     QSurfaceFormat.setDefaultFormat(surface_format())
    ...     app = QApplication([])
    >>> drawing = SceneDrawing(np.empty((0, 6), dtype=np.float32), {})
    >>> viewport = Viewport(drawing, ViewportConfig())
    >>> viewport.set_view(View.TOP)

    """

    object_picked = Signal(object, bool)

    def __init__(self, drawing: SceneDrawing, config: "ViewportConfig") -> None:
        super().__init__()
        self.setFormat(surface_format(config.samples))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._camera = Camera(config.initial_view, config.field_of_view)
        self._orientation = OrientationOverlay(self._camera, self)
        self._colors = ViewportColors(background=config.background)
        self._base_theme = LIGHT_THEME
        self._theme = self._colors.apply(self._base_theme)
        self._grid = GridSettings(config.show_grid, config.grid_spacing, config.grid_steps)
        self._guides = self._grid_vertices()
        self._selected: frozenset[UUID] = frozenset()
        self._renderer: OpenGLRenderer | None = None
        self._last_position: QPointF | None = None
        self.set_drawing(drawing)
        self.fit_scene()

    @property
    def view(self) -> View:
        """The current view preset used by the camera."""
        return self._camera.view

    @property
    def field_of_view(self) -> float:
        """The perspective field of view in degrees."""
        return self._camera.field_of_view

    @property
    def camera_settings(self) -> "CameraSettings":
        """The current camera state, including mouse and keyboard navigation."""
        return self._camera.settings

    @property
    def grid_settings(self) -> GridSettings:
        """The current world grid settings."""
        return self._grid

    @property
    def colors(self) -> ViewportColors:
        """The current viewport color overrides."""
        return self._colors

    @property
    def base_theme(self) -> Theme:
        """The current theme before per-viewport color overrides."""
        return self._base_theme

    def set_drawing(self, drawing: SceneDrawing) -> None:
        """Queue new geometry for upload when Qt next paints."""
        self._drawing = drawing
        self._update_clip_bounds()
        self._upload_pending = True
        self.update()

    def fit_scene(self) -> None:
        """Frame the current scene drawing."""
        self.fit(self._drawing.positions())

    def fit(self, points: "NDArray[np.float32]") -> None:
        """Frame the supplied world-space points."""
        self._camera.fit(points)
        self.update()

    def set_view(self, view: View) -> None:
        """Change the camera orientation."""
        self._camera.set_view(view)
        self._orientation.update()
        self.update()

    def set_field_of_view(self, degrees: float) -> None:
        """Set the perspective field of view and repaint."""
        self._camera.set_field_of_view(degrees)
        self.update()

    def set_camera_settings(self, settings: "CameraSettings") -> None:
        """Apply camera settings and repaint the scene and world axes."""
        self._camera.set_settings(settings)
        self._orientation.update()
        self.update()

    def set_theme(self, theme: Theme) -> None:
        """Change the base theme while retaining explicit color overrides."""
        self._base_theme = theme
        self.set_colors(self._colors)

    def set_colors(self, colors: ViewportColors) -> None:
        """Replace viewport color overrides and apply the resulting palette."""
        self._colors = colors
        previous = self._theme
        self._theme = colors.apply(self._base_theme)
        self._orientation.set_theme(self._theme)
        if (previous.grid, previous.x_axis, previous.y_axis) != (
            self._theme.grid,
            self._theme.x_axis,
            self._theme.y_axis,
        ):
            self._guides = self._grid_vertices()
            self._upload_pending = True
        self.update()

    def set_selected(self, guids: tuple[UUID, ...]) -> None:
        """Highlight the selected scene objects."""
        selected = frozenset(guids)
        if selected != self._selected:
            self._selected = selected
            self.update()

    def toggle_grid(self) -> None:
        """Show or hide the world grid and axes."""
        self.set_grid_settings(replace(self._grid, visible=not self._grid.visible))

    def set_grid_settings(self, settings: GridSettings) -> None:
        """Update guides and their depth bounds without moving the camera."""
        if settings != self._grid:
            self._grid = settings
            self._guides = self._grid_vertices()
            self._update_clip_bounds()
            self._upload_pending = True
            self.update()

    def initializeGL(self) -> None:
        self.context().aboutToBeDestroyed.connect(self.release_renderer)

    def resizeEvent(self, event: "QResizeEvent") -> None:
        super().resizeEvent(event)
        self._orientation.move(12, max(0, self.height() - self._orientation.height() - 12))

    def paintGL(self) -> None:
        if self._renderer is None:
            self._renderer = OpenGLRenderer()
            self._upload_pending = True
        renderer = self._renderer
        if self._upload_pending:
            renderer.upload(self._drawing.vertices, self._guides, self._drawing.components)
            self._upload_pending = False
        ratio = self.devicePixelRatioF()
        width, height = self.width(), self.height()
        spans = tuple(span for guid, span in self._drawing.ranges.items() if guid in self._selected)
        renderer.draw(
            self._camera.matrix(width, height),
            round(width * ratio),
            round(height * ratio),
            self._theme.background,
            highlight=(spans, self._theme.selection) if self._selected else None,
            selected=self._selected,
            pixel_ratio=ratio,
        )

    def release_renderer(self) -> None:
        """Dispose of GPU resources before the Qt surface goes away."""
        if self._renderer is not None:
            self.makeCurrent()
            try:
                self._renderer.close()
            finally:
                self._renderer = None
                self.doneCurrent()

    def mousePressEvent(self, event: "QMouseEvent") -> None:
        if event.button() in (Qt.MouseButton.RightButton, Qt.MouseButton.MiddleButton):
            self._last_position = event.position()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: "QMouseEvent") -> None:
        if self._last_position is None:
            super().mouseMoveEvent(event)
            return
        delta = event.position() - self._last_position
        self._last_position = event.position()
        if event.buttons() & Qt.MouseButton.MiddleButton or event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self._camera.pan(delta.x(), delta.y(), self.width(), self.height())
        else:
            self._camera.orbit(delta.x(), delta.y())
            self._orientation.update()
        self.update()
        event.accept()

    def mouseReleaseEvent(self, event: "QMouseEvent") -> None:
        if self._last_position is not None:
            self._last_position = None
            event.accept()
        elif event.button() == Qt.MouseButton.LeftButton:
            position = event.position()
            width, height = self.width(), self.height()
            guid = self._drawing.pick(self._camera.matrix(width, height), position.x(), position.y(), width, height)
            self.object_picked.emit(guid, bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier))
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def wheelEvent(self, event: "QWheelEvent") -> None:
        pixels = event.pixelDelta().y()
        steps = pixels / 40 if pixels else event.angleDelta().y() / 120
        self._camera.zoom(steps)
        self.update()
        event.accept()

    def keyPressEvent(self, event: "QKeyEvent") -> None:
        views: dict[int, View] = {
            Qt.Key.Key_1: View.PERSPECTIVE,
            Qt.Key.Key_2: View.TOP,
            Qt.Key.Key_3: View.FRONT,
            Qt.Key.Key_4: View.RIGHT,
        }
        if event.key() in views:
            self.set_view(views[event.key()])
        elif event.key() == Qt.Key.Key_H:
            self.fit_scene()
        else:
            super().keyPressEvent(event)
            return
        event.accept()

    def _grid_vertices(self) -> "NDArray[np.float32] | None":
        return grid_vertices(self._grid.spacing, self._grid.steps, self._theme) if self._grid.visible else None

    def _update_clip_bounds(self) -> None:
        positions = self._drawing.positions()
        if self._guides is None:
            self._camera.set_clip_bounds(positions)
        else:
            self._camera.set_clip_bounds(positions, self._guides[:, :3])
