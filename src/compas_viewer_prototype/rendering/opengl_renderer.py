"""Draw colored triangles using the current OpenGL context."""

from ctypes import c_void_p

import numpy as np
from numpy.typing import NDArray
from OpenGL import GL
from OpenGL.GL.shaders import compileProgram, compileShader

from ..assets import shader_source
from ..theme import RGB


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
        self._program = compileProgram(
            compileShader(shader_source("mesh.vert"), GL.GL_VERTEX_SHADER),
            compileShader(shader_source("mesh.frag"), GL.GL_FRAGMENT_SHADER),
            validate=False,  # Draw-state validation requires a bound vertex array.
        )
        self._transform = GL.glGetUniformLocation(self._program, "transform")
        self._guide_uniform = GL.glGetUniformLocation(self._program, "guides")
        self._selected_uniform = GL.glGetUniformLocation(self._program, "selected")
        self._selection_color = GL.glGetUniformLocation(self._program, "selection_color")
        self._array = int(GL.glGenVertexArrays(1))
        self._buffer = int(GL.glGenBuffers(1))
        self._count = 0
        self._guide_count = 0
        GL.glBindVertexArray(self._array)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._buffer)
        stride = 6 * np.dtype(np.float32).itemsize
        for location, offset in ((0, 0), (1, stride // 2)):
            GL.glEnableVertexAttribArray(location)
            GL.glVertexAttribPointer(location, 3, GL.GL_FLOAT, GL.GL_FALSE, stride, c_void_p(offset))
        GL.glBindVertexArray(0)
        GL.glEnable(GL.GL_DEPTH_TEST)
        GL.glEnable(GL.GL_MULTISAMPLE)

    def upload(self, vertices: NDArray[np.float32], guides: NDArray[np.float32] | None = None) -> None:
        """Replace the mesh and viewport guide data."""
        self._count = len(vertices)
        self._guide_count = 0 if guides is None else len(guides)
        if guides is not None:
            vertices = np.concatenate((vertices, guides))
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
    ) -> None:
        """Draw scene triangles and the independent line guides."""
        GL.glViewport(0, 0, width, height)
        GL.glClearColor(*background, 1.0)
        GL.glClear(int(GL.GL_COLOR_BUFFER_BIT) | int(GL.GL_DEPTH_BUFFER_BIT))
        GL.glUseProgram(self._program)
        GL.glUniformMatrix4fv(self._transform, 1, GL.GL_FALSE, np.ascontiguousarray(matrix.T))
        GL.glBindVertexArray(self._array)
        GL.glUniform1i(self._guide_uniform, False)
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

        if self._guide_count:
            GL.glUniform1i(self._guide_uniform, True)
            # Guides are occluded by the scene but do not occlude each other.
            GL.glDepthMask(GL.GL_FALSE)
            try:
                GL.glDrawArrays(GL.GL_LINES, self._count, self._guide_count)
            finally:
                GL.glDepthMask(GL.GL_TRUE)
        GL.glBindVertexArray(0)
        GL.glUseProgram(0)

    def close(self) -> None:
        """Release resources while their context is current."""
        GL.glDeleteBuffers(1, [self._buffer])
        GL.glDeleteVertexArrays(1, [self._array])
        GL.glDeleteProgram(self._program)
