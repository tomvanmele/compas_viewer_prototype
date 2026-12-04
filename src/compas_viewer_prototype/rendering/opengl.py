"""Draw colored triangles using the current OpenGL context."""

from ctypes import c_void_p

import numpy as np
from numpy.typing import NDArray
from OpenGL import GL
from OpenGL.GL.shaders import compileProgram, compileShader

_VERTEX = """#version 330 core
layout (location = 0) in vec3 position;
layout (location = 1) in vec3 color;
uniform mat4 transform;
out vec3 world_position;
out vec3 object_color;
void main() {
    world_position = position;
    object_color = color;
    gl_Position = transform * vec4(position, 1.0);
}
"""

_FRAGMENT = """#version 330 core
in vec3 world_position;
in vec3 object_color;
out vec4 fragment_color;
void main() {
    vec3 normal = normalize(cross(dFdx(world_position), dFdy(world_position)));
    float light = 0.55 + 0.45 * abs(dot(normal, normalize(vec3(0.4, -0.5, 1.0))));
    fragment_color = vec4(light * object_color, 1.0);
}
"""


class OpenGLRenderer:
    """Own the shader program and buffer of one viewport."""

    def __init__(self) -> None:
        self._program = compileProgram(
            compileShader(_VERTEX, GL.GL_VERTEX_SHADER),
            compileShader(_FRAGMENT, GL.GL_FRAGMENT_SHADER),
            validate=False,  # Draw-state validation requires a bound vertex array.
        )
        self._transform = GL.glGetUniformLocation(self._program, "transform")
        self._array = int(GL.glGenVertexArrays(1))
        self._buffer = int(GL.glGenBuffers(1))
        self._count = 0
        GL.glBindVertexArray(self._array)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._buffer)
        stride = 6 * np.dtype(np.float32).itemsize
        for location, offset in ((0, 0), (1, stride // 2)):
            GL.glEnableVertexAttribArray(location)
            GL.glVertexAttribPointer(location, 3, GL.GL_FLOAT, GL.GL_FALSE, stride, c_void_p(offset))
        GL.glBindVertexArray(0)
        GL.glEnable(GL.GL_DEPTH_TEST)

    def upload(self, vertices: NDArray[np.float32]) -> None:
        """Replace the current mesh data."""
        self._count = len(vertices)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._buffer)
        GL.glBufferData(GL.GL_ARRAY_BUFFER, vertices.nbytes, vertices, GL.GL_STATIC_DRAW)

    def draw(self, matrix: NDArray[np.float32], width: int, height: int) -> None:
        """Clear the framebuffer and draw the current meshes."""
        GL.glViewport(0, 0, width, height)
        GL.glClearColor(0.92, 0.93, 0.94, 1.0)
        GL.glClear(int(GL.GL_COLOR_BUFFER_BIT) | int(GL.GL_DEPTH_BUFFER_BIT))
        if self._count:
            GL.glUseProgram(self._program)
            GL.glUniformMatrix4fv(self._transform, 1, GL.GL_FALSE, np.ascontiguousarray(matrix.T))
            GL.glBindVertexArray(self._array)
            GL.glDrawArrays(GL.GL_TRIANGLES, 0, self._count)
            GL.glBindVertexArray(0)
            GL.glUseProgram(0)

    def close(self) -> None:
        """Release resources while their context is current."""
        GL.glDeleteBuffers(1, [self._buffer])
        GL.glDeleteVertexArrays(1, [self._array])
        GL.glDeleteProgram(self._program)
