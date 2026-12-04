#version 330 core
in vec3 world_position;
in vec3 object_color;
out vec4 fragment_color;
uniform bool guides;
uniform bool selected;
uniform vec3 selection_color;
void main() {
    if (guides) {
        fragment_color = vec4(object_color, 1.0);
        return;
    }
    vec3 color = selected ? mix(object_color, selection_color, 0.8) : object_color;
    vec3 normal = normalize(cross(dFdx(world_position), dFdy(world_position)));
    float light = 0.55 + 0.45 * abs(dot(normal, normalize(vec3(0.4, -0.5, 1.0))));
    fragment_color = vec4(light * color, 1.0);
}
