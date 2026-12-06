#version 330 core
layout (location = 0) in vec3 position;
layout (location = 1) in vec3 color;
uniform mat4 transform;
uniform float point_size;
out vec3 world_position;
out vec3 object_color;
void main() {
    world_position = position;
    object_color = color;
    gl_PointSize = point_size;
    gl_Position = transform * vec4(position, 1.0);
}
