#version 300 es
precision highp float;

uniform vec2 u_resolution;
uniform float u_time;
uniform vec2 u_mouse;
out vec4 fragColor;

void main() {
    vec2 uv = (gl_FragCoord.xy - 0.5 * u_resolution) / min(u_resolution.x, u_resolution.y);
    float r = length(uv);
    float a = atan(uv.y, uv.x);
    float w1 = sin(r * 18.0 - u_time * 2.2 + cos(a * 6.0));
    float w2 = cos((uv.x * 9.0 + sin(uv.y * 6.0 + u_time)) * 1.4);
    float band = 0.5 + 0.5 * sin(w1 * 2.4 + w2 * 1.8);
    vec3 deep = vec3(0.06, 0.14, 0.28);
    vec3 cobalt = vec3(0.11, 0.36, 0.84);
    vec3 brass = vec3(0.92, 0.65, 0.16);
    vec3 col = mix(deep, cobalt, smoothstep(0.15, 0.72, band));
    col = mix(col, brass, smoothstep(0.76, 0.98, band) * (1.0 - smoothstep(0.35, 0.95, r)));
    fragColor = vec4(col, 1.0);
}
