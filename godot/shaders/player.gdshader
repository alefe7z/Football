// Jogador: a textura do modelo, com as cores do uniforme trocadas pelas do
// time. A máscara diz onde fica a cor principal (vermelho) e a secundária
// (verde); a luz e a sombra pintadas na textura (dobras, costuras) ficam.
shader_type spatial;

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D kit_mask : filter_linear_mipmap, repeat_disable;
uniform vec3 primary : source_color = vec3(0.95, 0.80, 0.10);
uniform vec3 secondary : source_color = vec3(0.10, 0.25, 0.70);
uniform vec3 skin_tint : source_color = vec3(1.0);
// brilho de referência das cores originais da textura (amarelo e azul do Tripo)
uniform float primary_ref = 0.62;
uniform float secondary_ref = 0.22;

float luma(vec3 c) {
	return dot(c, vec3(0.299, 0.587, 0.114));
}

void fragment() {
	vec3 base = texture(albedo_tex, UV).rgb;
	vec2 m = texture(kit_mask, UV).rg;
	vec3 shaded_primary = primary * clamp(luma(base) / primary_ref, 0.15, 1.6);
	vec3 shaded_secondary = secondary * clamp(luma(base) / secondary_ref, 0.15, 1.6);
	float skin = 1.0 - clamp(m.r + m.g, 0.0, 1.0);
	vec3 c = base * mix(vec3(1.0), skin_tint, skin);
	c = mix(c, shaded_primary, m.r);
	c = mix(c, shaded_secondary, m.g);
	ALBEDO = c;
	ROUGHNESS = mix(0.55, 0.8, clamp(m.r + m.g, 0.0, 1.0));
	SPECULAR = 0.35;
}
