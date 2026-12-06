"""Draw colored triangles using the current OpenGL context."""

from ctypes import c_void_p

import numpy as np
from numpy.typing import NDArray
from OpenGL import GL
from OpenGL.GL.shaders import compileProgram
from OpenGL.GL.shaders import compileShader

from ..assets import shader_source
from ..theme import RGB
from .scene_drawing import ComponentDrawing
from .scene_drawing import Primitive


class OpenGLRenderer:
    """Own the shader program and buffer of one viewport.

    Create, upload, draw, and close while the owning OpenGL context is current.

    Examples
    --------
    >>> renderer = OpenGLRenderer()  # doctest: +SKIP
    >>> renderer.upload(np.empty((0, 6), dtype=np.float32))  # doctest: +SKIP
    >>> renderer.draw(np.eye(4, dtype=np.float32), 800, 600, (0.1, 0.2, 0.3))  # doctest: +SKIP
    >>> renderer.close()  # doctest: +SKIP

    """

    def __init__(self) -> None:
        """Allocate shaders and drawing buffers in the current OpenGL context.

        Examples
        --------
        ```python
        renderer = OpenGLRenderer()  # With its viewport context current.
        ```

        """
        self._program = compileProgram(
            compileShader(shader_source("mesh.vert"), GL.GL_VERTEX_SHADER),
            compileShader(shader_source("mesh.frag"), GL.GL_FRAGMENT_SHADER),
            validate=False,  # Draw-state validation requires a bound vertex array.
        )
        self._transform = GL.glGetUniformLocation(self._program, "transform")
        self._unlit = GL.glGetUniformLocation(self._program, "unlit")
        self._point_size = GL.glGetUniformLocation(self._program, "point_size")
        self._selected_uniform = GL.glGetUniformLocation(self._program, "selected")
        self._selection_color = GL.glGetUniformLocation(self._program, "selection_color")
        self._edge_program = compileProgram(
            compileShader(shader_source("mesh.vert"), GL.GL_VERTEX_SHADER),
            compileShader(shader_source("mesh_edge.geom"), GL.GL_GEOMETRY_SHADER),
            compileShader(shader_source("mesh_edge.frag"), GL.GL_FRAGMENT_SHADER),
            validate=False,
        )
        self._edge_transform = GL.glGetUniformLocation(self._edge_program, "transform")
        self._edge_width = GL.glGetUniformLocation(self._edge_program, "line_width")
        self._edge_viewport = GL.glGetUniformLocation(self._edge_program, "viewport_size")
        self._edge_selected = GL.glGetUniformLocation(self._edge_program, "selected")
        self._edge_selection_color = GL.glGetUniformLocation(self._edge_program, "selection_color")
        self._array = int(GL.glGenVertexArrays(1))
        self._buffer = int(GL.glGenBuffers(1))
        self._count = 0
        self._guide_count = 0
        self._components: tuple[ComponentDrawing, ...] = ()
        GL.glBindVertexArray(self._array)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._buffer)
        stride = 6 * np.dtype(np.float32).itemsize
        for location, offset in ((0, 0), (1, stride // 2)):
            GL.glEnableVertexAttribArray(location)
            GL.glVertexAttribPointer(location, 3, GL.GL_FLOAT, GL.GL_FALSE, stride, c_void_p(offset))
        GL.glBindVertexArray(0)
        GL.glEnable(GL.GL_DEPTH_TEST)
        GL.glEnable(GL.GL_MULTISAMPLE)
        GL.glEnable(GL.GL_PROGRAM_POINT_SIZE)

    def upload(
        self,
        vertices: NDArray[np.float32],
        guides: NDArray[np.float32] | None = None,
        components: tuple[ComponentDrawing, ...] = (),
    ) -> None:
        """Replace the mesh and viewport guide data.

        Parameters
        ----------
        vertices
            The packed world-space XYZ and RGB rows for scene triangles.
        guides
            Packed XYZ and RGB rows for viewport guides, or None to omit them.
        components
            The batches of styled point and line geometry.

        Examples
        --------
        ```python
        renderer.upload(drawing.vertices, components=drawing.components)
        ```

        """
        self._count = len(vertices)
        self._guide_count = 0 if guides is None else len(guides)
        self._components = components
        rows = [vertices, *(batch.rows for batch in components)]
        if guides is not None:
            rows.append(guides)
        vertices = np.concatenate(rows)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._buffer)
        GL.glBufferData(GL.GL_ARRAY_BUFFER, vertices.nbytes, vertices, GL.GL_STATIC_DRAW)

    def draw(
        self,
        matrix: NDArray[np.float32],
        width: int,
        height: int,
        background: RGB,
        *,
        highlight: tuple[tuple[range, ...], RGB] | None = None,
        selected: frozenset = frozenset(),
        pixel_ratio: float = 1.0,
        lit: bool = True,
    ) -> None:
        """Draw scene triangles and the independent line guides.

        Parameters
        ----------
        matrix
            The world-to-clip transform.
        width
            Physical framebuffer width in pixels.
        height
            Physical framebuffer height in pixels.
        background
            The viewport background as a normalized RGB triple.
        highlight
            Selected face row ranges and the highlight RGB color, if supplied.
        selected
            The GUIDs of highlighted occurrences.
        pixel_ratio
            Physical pixels per logical pixel.
        lit
            Whether to apply lighting to face colors.

        Examples
        --------
        ```python
        renderer.draw(camera.matrix(800, 600), 800, 600, LIGHT_THEME.background)
        ```

        """
        GL.glViewport(0, 0, width, height)
        GL.glClearColor(*background, 1.0)
        GL.glClear(int(GL.GL_COLOR_BUFFER_BIT) | int(GL.GL_DEPTH_BUFFER_BIT))
        GL.glUseProgram(self._program)
        transform = np.ascontiguousarray(matrix.T)
        GL.glUniformMatrix4fv(self._transform, 1, GL.GL_FALSE, transform)
        GL.glBindVertexArray(self._array)
        GL.glUniform1i(self._unlit, not lit)
        GL.glUniform1i(self._selected_uniform, False)
        start = 0
        if highlight is not None:
            spans, selection_color = highlight
            GL.glUniform3f(self._selection_color, *selection_color)
            for span in spans:
                GL.glDrawArrays(GL.GL_TRIANGLES, start, span.start - start)
                GL.glUniform1i(self._selected_uniform, True)
                GL.glDrawArrays(GL.GL_TRIANGLES, span.start, len(span))
                GL.glUniform1i(self._selected_uniform, False)
                start = span.stop
        GL.glDrawArrays(GL.GL_TRIANGLES, start, self._count - start)

        end = self._count
        if self._components:
            selection_color = highlight[1] if highlight is not None else (1.0, 0.5, 0.0)
            GL.glDepthFunc(GL.GL_LEQUAL)
            for batch in self._components:
                if batch.primitive is Primitive.LINES:
                    GL.glUseProgram(self._edge_program)
                    GL.glUniformMatrix4fv(self._edge_transform, 1, GL.GL_FALSE, transform)
                    GL.glUniform2f(self._edge_viewport, width, height)
                    GL.glUniform1f(self._edge_width, batch.size * pixel_ratio)
                    GL.glUniform1i(self._edge_selected, batch.guid in selected)
                    GL.glUniform3f(self._edge_selection_color, *selection_color)
                    GL.glDrawArrays(GL.GL_LINES, end, len(batch.rows))
                else:
                    GL.glUseProgram(self._program)
                    GL.glUniform1i(self._unlit, True)
                    GL.glUniform1f(self._point_size, batch.size * pixel_ratio)
                    GL.glUniform1i(self._selected_uniform, batch.guid in selected)
                    GL.glUniform3f(self._selection_color, *selection_color)
                    GL.glDrawArrays(GL.GL_POINTS, end, len(batch.rows))
                end += len(batch.rows)
            GL.glDepthFunc(GL.GL_LESS)

        if self._guide_count:
            GL.glUseProgram(self._program)
            GL.glUniform1i(self._unlit, True)
            GL.glUniform1i(self._selected_uniform, False)
            # Guides are occluded by the scene but do not occlude each other.
            GL.glDepthMask(GL.GL_FALSE)
            try:
                GL.glDrawArrays(GL.GL_LINES, end, self._guide_count)
            finally:
                GL.glDepthMask(GL.GL_TRUE)
        GL.glBindVertexArray(0)
        GL.glUseProgram(0)

    def close(self) -> None:
        """Release resources while their context is current.

        Examples
        --------
        ```python
        renderer.close()  # With the owning OpenGL context current.
        ```

        """
        GL.glDeleteBuffers(1, [self._buffer])
        GL.glDeleteVertexArrays(1, [self._array])
        GL.glDeleteProgram(self._program)
        GL.glDeleteProgram(self._edge_program)
