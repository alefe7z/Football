// Gramado com as linhas oficiais (FIFA): calculadas por pixel, sem textura,
// nítidas a qualquer distância. Unidades: metros; x = comprimento, z = largura.
shader_type spatial;
render_mode cull_disabled;

uniform float half_length = 52.5;
uniform float half_width = 34.0;
uniform float line_width = 0.12;
uniform float stripe_length = 5.25;    // faixas de corte da grama
uniform vec3 grass_light : source_color = vec3(0.20, 0.47, 0.16);
uniform vec3 grass_dark : source_color = vec3(0.16, 0.40, 0.13);
uniform vec3 line_colour : source_color = vec3(0.93, 0.95, 0.93);

varying vec3 world_pos;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float noise(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1, 0)), u.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), u.x), u.y);
}

// distância até um segmento
float seg(vec2 p, vec2 a, vec2 b) {
	vec2 pa = p - a, ba = b - a;
	float h = clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0);
	return length(pa - ba * h);
}

float ring(vec2 p, vec2 c, float r) {
	return abs(length(p - c) - r);
}

float lines(vec2 p) {
	float L = half_length, W = half_width;
	float d = 1e9;
	// contorno e linha do meio
	d = min(d, seg(p, vec2(-L, -W), vec2(L, -W)));
	d = min(d, seg(p, vec2(-L, W), vec2(L, W)));
	d = min(d, seg(p, vec2(-L, -W), vec2(-L, W)));
	d = min(d, seg(p, vec2(L, -W), vec2(L, W)));
	d = min(d, seg(p, vec2(0.0, -W), vec2(0.0, W)));
	d = min(d, ring(p, vec2(0.0), 9.15));
	d = min(d, length(p) - 0.15);
	for (int s = -1; s <= 1; s += 2) {
		float sx = float(s);
		float gx = sx * L;
		// grande área (16,5 m) e pequena área (5,5 m)
		d = min(d, seg(p, vec2(gx, -20.16), vec2(gx - sx * 16.5, -20.16)));
		d = min(d, seg(p, vec2(gx, 20.16), vec2(gx - sx * 16.5, 20.16)));
		d = min(d, seg(p, vec2(gx - sx * 16.5, -20.16), vec2(gx - sx * 16.5, 20.16)));
		d = min(d, seg(p, vec2(gx, -9.16), vec2(gx - sx * 5.5, -9.16)));
		d = min(d, seg(p, vec2(gx, 9.16), vec2(gx - sx * 5.5, 9.16)));
		d = min(d, seg(p, vec2(gx - sx * 5.5, -9.16), vec2(gx - sx * 5.5, 9.16)));
		// marca do pênalti e meia-lua (só fora da área)
		vec2 spot = vec2(gx - sx * 11.0, 0.0);
		d = min(d, length(p - spot) - 0.11);
		if (sx * (p.x - (gx - sx * 16.5)) < 0.0) {
			d = min(d, ring(p, spot, 9.15));
		}
		// arcos de escanteio
		for (int t = -1; t <= 1; t += 2) {
			vec2 corner = vec2(gx, float(t) * W);
			vec2 q = p - corner;
			if (q.x * sx <= 0.0 && q.y * float(t) <= 0.0) {
				d = min(d, ring(p, corner, 1.0));
			}
		}
	}
	return d;
}

void fragment() {
	vec2 p = world_pos.xz;
	float band = mod(floor((p.x + half_length) / stripe_length), 2.0);
	vec3 grass = mix(grass_dark, grass_light, band);
	float n = noise(p * 0.7) * 0.6 + noise(p * 3.1) * 0.3 + noise(p * 17.0) * 0.1;
	grass *= 0.88 + 0.24 * n;
	float d = lines(p) - line_width * 0.5;
	float aa = max(fwidth(d), 0.002);
	float line = 1.0 - smoothstep(-aa, aa, d);
	ALBEDO = mix(grass, line_colour, line);
	ROUGHNESS = mix(0.92, 0.7, line);
	SPECULAR = 0.25;
}
