// Rede do gol: malha de fios por pixel, transparente entre os fios.
shader_type spatial;
render_mode cull_disabled, blend_mix, depth_draw_always;

uniform float cell = 0.12;
uniform float thread = 0.012;
uniform vec3 colour : source_color = vec3(0.95);

varying vec3 world_pos;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	// diagonais: o desenho clássico em losango
	vec2 p = vec2(world_pos.x + world_pos.z + world_pos.y, world_pos.x - world_pos.z + world_pos.y) / (cell * 1.4142);
	vec2 g = abs(fract(p) - 0.5) * cell * 1.4142;
	float d = min(g.x, g.y);
	float aa = max(fwidth(d), 0.0008);
	float a = 1.0 - smoothstep(thread * 0.5 - aa, thread * 0.5 + aa, d);
	if (a < 0.05) {
		discard;
	}
	ALBEDO = colour;
	ALPHA = a;
	ROUGHNESS = 0.9;
}
