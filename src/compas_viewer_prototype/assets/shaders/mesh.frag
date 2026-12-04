#version 330 core
in vec3 world_position;
in vec3 object_color;
out vec4 fragment_color;
void main() {
    vec3 normal = normalize(cross(dFdx(world_position), dFdy(world_position)));
    float light = 0.55 + 0.45 * abs(dot(normal, normalize(vec3(0.4, -0.5, 1.0))));
    fragment_color = vec4(light * object_color, 1.0);
}
