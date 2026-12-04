"""Host the OpenGL renderer and translate Qt input to camera operations."""

from typing import TYPE_CHECKING
from uuid import UUID

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QSurfaceFormat
from PySide6.QtOpenGLWidgets import QOpenGLWidget

from ..interaction import Camera, View
from ..rendering import SceneDrawing
from ..rendering.opengl_renderer import OpenGLRenderer
from ..rendering.viewport_helpers import grid_vertices
from ..theme import LIGHT_THEME, Theme

if TYPE_CHECKING:
    from PySide6.QtGui import QKeyEvent, QMouseEvent, QWheelEvent

    from ..config import ViewportConfig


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
        self._camera = Camera(config.initial_view)
        self._background = config.background
        self._theme = LIGHT_THEME
        self._grid_spacing = config.grid_spacing
        self._grid_steps = config.grid_steps
        self._guides = grid_vertices(self._grid_spacing, self._grid_steps, self._theme) if config.show_grid else None
        self._selected: frozenset[UUID] = frozenset()
        self._renderer: OpenGLRenderer | None = None
        self._last_position: QPointF | None = None
        self.set_drawing(drawing)
        self.fit_scene()

    def set_drawing(self, drawing: SceneDrawing) -> None:
        """Queue new geometry for upload when Qt next paints."""
        self._drawing = drawing
        self._update_clip_bounds()
        self._upload_pending = True
        self.update()

    def fit_scene(self) -> None:
        """Frame the current geometry."""
        self._camera.fit(self._drawing.vertices[:, :3])
        self.update()

    def set_view(self, view: View) -> None:
        """Change the camera orientation."""
        self._camera.set_view(view)
        self.update()

    def set_theme(self, theme: Theme) -> None:
        """Update viewport colors while retaining an explicit background override."""
        self._theme = theme
        if self._guides is not None:
            self._guides = grid_vertices(self._grid_spacing, self._grid_steps, self._theme)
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
        self._guides = (
            grid_vertices(self._grid_spacing, self._grid_steps, self._theme) if self._guides is None else None
        )
        self._update_clip_bounds()
        self._upload_pending = True
        self.update()

    def initializeGL(self) -> None:
        self.context().aboutToBeDestroyed.connect(self.release_renderer)

    def paintGL(self) -> None:
        if self._renderer is None:
            self._renderer = OpenGLRenderer()
            self._upload_pending = True
        renderer = self._renderer
        if self._upload_pending:
            renderer.upload(self._drawing.vertices, self._guides)
            self._upload_pending = False
        ratio = self.devicePixelRatioF()
        width, height = self.width(), self.height()
        spans = tuple(span for guid, span in self._drawing.ranges.items() if guid in self._selected)
        renderer.draw(
            self._camera.matrix(width, height),
            round(width * ratio),
            round(height * ratio),
            self._background if self._background is not None else self._theme.background,
            highlight=(spans, self._theme.selection) if spans else None,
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

    def _update_clip_bounds(self) -> None:
        positions = self._drawing.vertices[:, :3]
        if self._guides is None:
            self._camera.set_clip_bounds(positions)
        else:
            self._camera.set_clip_bounds(positions, self._guides[:, :3])
