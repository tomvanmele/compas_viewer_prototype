#version 330 core
in vec3 world_position;
in vec3 object_color;
out vec4 fragment_color;
uniform bool unlit;
uniform bool selected;
uniform vec3 selection_color;
uniform float opacity;
void main() {
    vec3 color = selected ? mix(object_color, selection_color, 0.8) : object_color;
    if (unlit) {
        fragment_color = vec4(color, opacity);
        return;
    }
    vec3 normal = normalize(cross(dFdx(world_position), dFdy(world_position)));
    float light = 0.55 + 0.45 * abs(dot(normal, normalize(vec3(0.4, -0.5, 1.0))));
    fragment_color = vec4(light * color, opacity);
}
