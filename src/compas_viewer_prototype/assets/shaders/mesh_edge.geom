#version 330 core
layout(lines) in;
layout(triangle_strip, max_vertices = 4) out;
in vec3 object_color[];
out vec3 edge_color;
uniform vec2 viewport_size;
uniform float line_width;

void main() {
    vec4 a = gl_in[0].gl_Position;
    vec4 b = gl_in[1].gl_Position;
    float a_near = a.z + a.w;
    float b_near = b.z + b.w;
    if (a_near < 0.0 && b_near < 0.0) return;
    if (a_near < 0.0) a = mix(a, b, a_near / (a_near - b_near));
    if (b_near < 0.0) b = mix(b, a, b_near / (b_near - max(a_near, 0.0)));
    vec2 delta = (b.xy / b.w - a.xy / a.w) * viewport_size;
    if (dot(delta, delta) == 0.0) return;
    vec2 offset = normalize(vec2(-delta.y, delta.x)) * line_width / viewport_size;
    for (int end = 0; end < 2; ++end) {
        vec4 point = end == 0 ? a : b;
        for (int side = -1; side <= 1; side += 2) {
            edge_color = object_color[end];
            gl_Position = point + vec4(float(side) * offset * point.w, 0.0, 0.0);
            EmitVertex();
        }
    }
    EndPrimitive();
}
