// WebGL2 scene: an analytic cutaway Earth, plate lines, hypocentres, and quads that carry live HTML.
// Nothing here knows about the DOM beyond the canvas; app.js owns state and decides when to draw.
import { perspective, lookAt, mul, invert, transform, qmat3, m3v, unit, cross, norm, RAD, EARTH_KM } from './math.js';
import { CUT_GLSL } from './solid.js';
import { arrival, shadowEdge, NR as RAY_NR, ND as RAY_ND } from './rays.js';

// Depth colour ramp, shared with CSS through app.js. [km, r, g, b] in sRGB 0..1.
export const DEPTH_RAMP = [[0, 1.0, 0.84, 0.42], [35, 1.0, 0.62, 0.26], [70, 1.0, 0.39, 0.42], [150, 0.93, 0.36, 0.78], [300, 0.62, 0.45, 1.0], [500, 0.33, 0.66, 1.0], [700, 0.28, 0.93, 0.86]];
export function depthColour(km) {
  const r = DEPTH_RAMP; if (!(km > r[0][0])) return r[0].slice(1);
  for (let i = 1; i < r.length; i++) if (km <= r[i][0]) { const t = (km - r[i - 1][0]) / (r[i][0] - r[i - 1][0]); return [1, 2, 3].map(k => r[i - 1][k] + (r[i][k] - r[i - 1][k]) * t); }
  return r.at(-1).slice(1);
}
const RAMP_GLSL = `vec3 depthRamp(float km) {
  vec3 c = vec3(${DEPTH_RAMP[0].slice(1).map(v => v.toFixed(3))});
  ${DEPTH_RAMP.slice(1).map((s, i) => `c = mix(c, vec3(${s.slice(1).map(v => v.toFixed(3))}), clamp((km - ${DEPTH_RAMP[i][0].toFixed(1)}) / ${(s[0] - DEPTH_RAMP[i][0]).toFixed(1)}, 0.0, 1.0));`).join('\n  ')}
  return c;
}`;

const COMMON = `#version 300 es
precision highp float;
uniform mat4 uVP, uInvVP; uniform mat3 uRot; uniform vec3 uEye; uniform vec2 uRes; uniform float uCut, uPx, uPxRatio, uDot, uStretch;
// Depth scale. At uStretch = 0 radius is true to scale. At 1 the outer 700 km, where earthquakes happen, is drawn at
// three times its true thickness and everything below is compressed to fit. The page says so whenever this is on.
const float RIND = 0.109873, RIND3 = 0.329619;
float warp(float r) { float s = mix(RIND, RIND3, uStretch); return r > 1.0 - RIND ? 1.0 - (1.0 - r) / RIND * s : r / (1.0 - RIND) * (1.0 - s); }
float unwarp(float q) { float s = mix(RIND, RIND3, uStretch); return q > 1.0 - s ? 1.0 - (1.0 - q) / s * RIND : q / (1.0 - s) * (1.0 - RIND); }
`;

const EARTH_VS = `#version 300 es
void main() { vec2 p = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2)); gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0); }`;

const EARTH_FS = COMMON + `
uniform sampler2D uMap, uNoise, uOcean;
out vec4 o;
${CUT_GLSL}
float hash2(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
const vec3 LIGHT = vec3(-0.46, 0.52, 0.72);
float ring(float r, float at, float w) { return 1.0 - smoothstep(0.0, w, abs(r - at)); }

vec3 surface(vec3 p, vec3 rd, float t) {
  vec3 e = transpose(uRot) * p;
  float lon = atan(-e.z, e.x), lat = asin(clamp(e.y, -1.0, 1.0));
  vec2 uv = vec2(lon / 6.2831853 + 0.5, 0.5 - lat / 3.14159265);
  float facing = max(dot(p, -rd), 0.08), tpp = t * uPx * 2048.0 / 6.2831853 / facing; // map texels per screen pixel
  vec3 m = textureLod(uMap, uv, clamp(log2(tpp), 0.0, 5.0)).rgb;
  float sd = (m.r - 0.5) * 255.0 / 16.0, aa = max(tpp, 0.4) * 0.75;
  float land = smoothstep(-aa, aa, sd) * (1.0 - smoothstep(0.35, 0.65, m.b));
  float d = texture(uOcean, uv).r, n = texture(uNoise, uv * vec2(6.0, 3.0)).r, n2 = texture(uNoise, uv * vec2(22.0, 11.0)).g;
  vec3 sea = mix(vec3(0.050, 0.300, 0.370), vec3(0.030, 0.150, 0.290), smoothstep(0.0, 0.30, d));
  sea = mix(sea, vec3(0.022, 0.070, 0.190), smoothstep(0.28, 0.55, d));
  sea = mix(sea, vec3(0.085, 0.030, 0.170), smoothstep(0.58, 0.80, d));
  sea *= 0.9 + 0.2 * n2;
  // Land is painted, not photographed: warm ochre and sienna highlands, deep green where it is wet, in the tropics and the temperate belts.
  vec3 ground = mix(vec3(0.400, 0.235, 0.110), vec3(0.720, 0.520, 0.250), smoothstep(0.28, 0.74, n));
  ground = mix(ground, vec3(0.130, 0.330, 0.190), smoothstep(0.42, 0.70, n2) * (1.0 - smoothstep(0.30, 0.80, abs(e.y))) * 0.80);
  ground = mix(ground, vec3(0.230, 0.400, 0.230), smoothstep(0.55, 0.80, 1.0 - n) * smoothstep(0.55, 0.75, abs(e.y)) * (1.0 - smoothstep(0.80, 0.92, abs(e.y))) * 0.6);
  ground = mix(ground, vec3(0.640, 0.690, 0.720), smoothstep(0.935, 0.985, abs(e.y) + 0.05 * n));
  ground *= 1.0 + 0.25 * (1.0 - smoothstep(0.0, 5.0, sd)); // a paler coastal fringe
  vec3 c = mix(sea, ground, land);
  c = mix(c, c + vec3(0.02, 0.10, 0.12), (1.0 - land) * (1.0 - smoothstep(0.0, 3.5, -sd)) * 0.9); // shelf glow against the ink line
  vec2 g = abs(fract(vec2(lon, lat) / (30.0 * 0.01745329) + 0.5) - 0.5) / (tpp * 6.2831853 / 2048.0 / (30.0 * 0.01745329) * vec2(1.0 / max(cos(lat), 0.05), 1.0));
  // Meridians stop short of the poles, where they would otherwise pinch into a star.
  float gm = (1.0 - smoothstep(0.4, 1.2, g.x)) * (1.0 - smoothstep(1.13, 1.31, abs(lat))), gp = (1.0 - smoothstep(0.4, 1.2, g.y)) * step(abs(lat), 1.4);
  c += vec3(0.25, 0.42, 0.50) * max(gm, gp) * 0.10;
  float nl = dot(p, normalize(LIGHT));
  c *= mix(0.30, 1.08, smoothstep(-0.45, 0.85, nl));
  vec3 hv = normalize(normalize(LIGHT) - rd);
  c += vec3(0.30, 0.42, 0.50) * pow(max(dot(p, hv), 0.0), 60.0) * (1.0 - land) * 0.35;
  float fres = pow(1.0 - max(dot(p, -rd), 0.0), 3.0);
  c = mix(c, vec3(0.16, 0.56, 0.74), fres * 0.55);
  return c;
}

// Screen-space widths are measured once, at the pixel centre, and reused by the extra samples taken at hard edges.
float gW = 1e-3, gWkm = 1.0, gPx = 1e-3; bool gReuse = false;

vec3 face(vec3 p, int kind) {
  // The cut faces carry a fixed painted texture: lookups into a tiling noise map, the second warped by the first.
  vec2 fp = kind == 2 ? p.xy : p.zy;
  float r = unwarp(length(p)), km = (1.0 - r) * ${EARTH_KM}.0, w = gReuse ? gW : (gW = min(fwidth(r) * 1.1 + 1e-5, gPx * 4.0)); // capped: a derivative taken across the join with the surface is not a width
  vec4 n0 = texture(uNoise, fp * 0.55 + 0.13);
  float n = texture(uNoise, fp * 0.8 + (n0.rg - 0.5) * 0.5).r, fine = texture(uNoise, fp * 6.0).b;
  vec3 c;
  if (r < 0.1917) c = mix(vec3(1.00, 0.86, 0.52), vec3(1.00, 0.96, 0.82), n) * (0.92 + 0.16 * fine);
  else if (r < 0.5462) { float s = texture(uNoise, fp * 1.3 + vec2(n0.g, n) * 0.7).g; c = mix(vec3(0.93, 0.36, 0.06), vec3(1.00, 0.70, 0.20), smoothstep(0.25, 0.75, s)); c = mix(c, vec3(1.0, 0.85, 0.45), smoothstep(0.26, 0.19, r) * 0.6); }
  else if (r < 0.8964) { float t = (r - 0.5462) / 0.3502; c = mix(vec3(0.60, 0.20, 0.06), vec3(0.36, 0.105, 0.07), pow(t, 0.7)); c *= 0.75 + 0.6 * n; c += vec3(0.70, 0.26, 0.04) * exp(-(r - 0.5462) * 22.0) * 0.6; }
  else if (r < 0.9356) { c = vec3(0.50, 0.185, 0.125) * (0.8 + 0.4 * n); }
  else { // upper mantle, then the crust band with an edge resolved from the screen-space width, not a hard test
    c = mix(vec3(0.185, 0.055, 0.105), vec3(0.26, 0.08, 0.125), n) * (0.85 + 0.4 * fine);
    c = mix(c, mix(vec3(0.46, 0.42, 0.36), vec3(0.62, 0.57, 0.48), fine), smoothstep(-w, w, r - 0.9945));
  }
  // Ink at the seismic discontinuities, then a thin warm highlight just inside each one.
  float ink = max(max(ring(r, 0.1917, w), ring(r, 0.5462, w)), max(max(ring(r, 0.8964, w), ring(r, 0.9356, w)), ring(r, 0.9945, w * 0.7)));
  c = mix(c, vec3(0.035, 0.018, 0.022), ink * 0.85);
  // Depth rings every 100 km through the upper 700 km, readable once zoomed in.
  float wkm = gReuse ? gWkm : (gWkm = min(fwidth(km), gPx * 4.0 * ${EARTH_KM}.0));
  float tick = abs(fract(km / 100.0 + 0.5) - 0.5) * 100.0 / (wkm + 1e-4);
  c += vec3(1.0, 0.8, 0.6) * (1.0 - smoothstep(0.3, 1.1, tick)) * step(km, 760.0) * step(40.0, km) * 0.07 * smoothstep(8.0, 1.5, wkm);
  // Form. Each shell is lit as a step in a carved block: a soft shadow lies on it just outside the shell below, and a
  // thin lit lip runs just inside its own outer boundary. The core's heat spills a long way into the lower mantle.
  float sh = 0.0, lip = 0.0;
  sh = max(sh, exp(-max(r - 0.1917, 0.0) / 0.020) * step(0.1917, r));
  sh = max(sh, exp(-max(r - 0.5462, 0.0) / 0.016) * step(0.5462, r) * 0.0); // the core boundary glows instead of shading
  sh = max(sh, exp(-max(r - 0.8964, 0.0) / 0.010) * step(0.8964, r));
  sh = max(sh, exp(-max(r - 0.9356, 0.0) / 0.010) * step(0.9356, r));
  lip = max(lip, exp(-max(0.5462 - r, 0.0) / 0.006) * step(r, 0.5462));
  lip = max(lip, exp(-max(0.8964 - r, 0.0) / 0.004) * step(r, 0.8964));
  lip = max(lip, exp(-max(0.9356 - r, 0.0) / 0.004) * step(r, 0.9356));
  lip = max(lip, exp(-max(0.9945 - r, 0.0) / 0.004) * step(r, 0.9945));
  c *= 1.0 - 0.26 * sh * (1.0 - ink);
  c += c * 0.30 * lip * (1.0 - ink);
  c += vec3(0.62, 0.20, 0.03) * exp(-max(r - 0.5462, 0.0) * 7.0) * step(0.5462, r) * 0.22;
  // The two faces are two planes of one block under one light: the lit face falls off gently away from the fold, the
  // other is in shade and deepens away from it, and the inside corner where they meet is darker on both.
  float away = kind == 2 ? abs(p.x) : abs(p.z);
  c *= kind == 3 ? mix(0.64, 0.42, smoothstep(0.0, 0.95, away)) : mix(1.05, 0.90, smoothstep(0.0, 0.95, away));
  c *= 1.0 - 0.16 * exp(-away / 0.030);
  c *= 0.82 + 0.18 * smoothstep(1.0, 0.90, r); // soft falloff into the rim
  return c;
}

// One sample of the picture at a position in pixels. edge is 1 where a hard geometric edge passes within a couple
// of pixels (the limb, the rim of a cut face, the join of a face with the surface or with the other face).
vec3 shade(vec2 fc, out float depth, out float edge) {
  vec2 ndc = fc / uRes * 2.0 - 1.0;
  vec4 f = uInvVP * vec4(ndc, 1.0, 1.0);
  vec3 rd = normalize(f.xyz / f.w - uEye), ro = uEye;
  int kind; float tEnter, tExit;
  float t = hitSolid(ro, rd, kind, tEnter, tExit);
  float b = dot(ro, rd), imp = sqrt(max(dot(ro, ro) - b * b, 0.0)); // impact parameter of the ray
  float wpx = uPx * max(t, length(ro) - 1.0); // the size of one pixel in world units at the hit
  vec3 c = mix(vec3(0.020, 0.024, 0.040), vec3(0.036, 0.046, 0.078), smoothstep(1.9, 0.6, imp));
  c += vec3(0.10, 0.42, 0.60) * exp(-max(imp - 1.0, 0.0) * 26.0) * 0.55 * step(1.0, imp);
  depth = 0.9999999; edge = abs(imp - 1.0) < 3.0 * wpx ? 1.0 : 0.0;
  if (t >= 0.0) {
    vec3 p = ro + rd * t;
    if (!gReuse) gPx = wpx;
    c = kind == 1 ? surface(p, rd, t) : face(p, kind);
    vec4 cp = uVP * vec4(p, 1.0); depth = cp.z / cp.w * 0.5 + 0.5;
    if (kind == 1) { if (uCut > 0.5 && min(p.z > -0.02 ? abs(p.x) : 9.0, p.x > -0.02 ? abs(p.z) : 9.0) < 4.0 * wpx) edge = 1.0; }
    else if (1.0 - length(p) < 5.0 * wpx || (kind == 2 ? abs(p.x) : abs(p.z)) < 4.0 * wpx) edge = 1.0;
  }
  if (t < 0.0 && uCut > 0.5 && tEnter >= 0.0) {
    // A ray that passes through the removed quadrant and meets nothing can still graze the outer edge of a cut face.
    // Without this the outside half of that edge would get no extra samples and the rim would step.
    float tx = -ro.x / rd.x, tz = -ro.z / rd.z;
    if ((tx > 0.0 && abs(length(ro + rd * tx) - 1.0) < 4.0 * uPx * tx) || (tz > 0.0 && abs(length(ro + rd * tz) - 1.0) < 4.0 * uPx * tz)) edge = 1.0;
  }
  if (tEnter >= 0.0 && kind != 1) {
    // Looking in through the removed quadrant: a faint glass shell where the surface used to be.
    vec3 p0 = ro + rd * tEnter; float fres = pow(1.0 - max(dot(p0, -rd), 0.0), 4.0);
    c += vec3(0.10, 0.42, 0.56) * (0.045 + fres * 0.5);
  }
  return c;
}

void main() {
  float depth, edge, d2, e2;
  vec3 c = shade(gl_FragCoord.xy, depth, edge);
  // Hard edges are resolved with eight samples inside the pixel, only where an edge passes, and averaged in linear
  // light: averaging the stored values instead makes a light edge against a dark ground look stepped.
  if (edge > 0.5) {
    gReuse = true; vec3 sum = vec3(0.0);
    const vec2 OFF[8] = vec2[8](vec2(-0.4375, -0.0625), vec2(-0.3125, 0.3125), vec2(-0.1875, -0.3125), vec2(-0.0625, 0.1875),
                                vec2(0.0625, -0.1875), vec2(0.1875, 0.4375), vec2(0.3125, -0.4375), vec2(0.4375, 0.0625));
    for (int i = 0; i < 8; i++) { vec3 s = shade(gl_FragCoord.xy + OFF[i], d2, e2); sum += pow(max(s, 0.0), vec3(2.2)); }
    c = pow(sum / 8.0, vec3(1.0 / 2.2));
  }
  c += (hash2(gl_FragCoord.xy) - 0.5) / 255.0;
  o = vec4(c, 1.0); gl_FragDepth = depth;
}`;

// An event counts as on a cut face while it is within this distance of one (in Earth radii: about 190 km).
export const OFF_FACE = '0.03';
const LINE_VS = COMMON + `
layout(location = 0) in vec2 aCorner; layout(location = 1) in vec3 aA; layout(location = 2) in vec3 aB; layout(location = 3) in float aKind;
out float vKind; out float vGhost; out float vAcross; out float vLimb;
void main() {
  vec3 a = uRot * aA * 1.0012, b = uRot * aB * 1.0012, m = (a + b) * 0.5;
  vec4 ca = uVP * vec4(a, 1.0), cb = uVP * vec4(b, 1.0);
  vec2 sa = ca.xy / ca.w * uRes, sb = cb.xy / cb.w * uRes, dir = normalize(sb - sa + 1e-6), nrm = vec2(-dir.y, dir.x);
  float width = (aKind < 0.5 ? 0.9 : aKind < 1.5 ? 1.4 : 1.2) * uPxRatio + 1.0;
  vec4 c = mix(ca, cb, aCorner.x);
  c.xy += (nrm * aCorner.y * width + dir * (aCorner.x - 0.5) * 1.0) / uRes * c.w;
  gl_Position = c; vKind = aKind; vAcross = aCorner.y * width;
  vGhost = (uCut > 0.5 && m.x > 0.0 && m.z > 0.0) ? 1.0 : 0.0;
  // Towards the limb the surface is seen edge on and map lines pile up into a dark scribble; they fade out there.
  vLimb = smoothstep(0.04, 0.30, dot(normalize(m), normalize(uEye - m)));
}`;
// Wave fronts: segments already in the drawn frame (turned, and on the depth scale in use), drawn at full size over the
// finished Earth every frame. They are lines, not part of the Earth's own picture, so a replay never has to redraw it.
const WAVE_VS = COMMON + `
layout(location = 0) in vec2 aCorner; layout(location = 1) in vec3 aA; layout(location = 2) in vec3 aB; layout(location = 3) in float aKind;
out float vKind; out float vAcross; out float vAlong;
void main() {
  vec4 ca = uVP * vec4(aA, 1.0), cb = uVP * vec4(aB, 1.0);
  vec2 sa = ca.xy / ca.w * uRes, sb = cb.xy / cb.w * uRes, dir = normalize(sb - sa + 1e-6), nrm = vec2(-dir.y, dir.x);
  float width = 9.0 * uPxRatio;
  vec4 c = mix(ca, cb, aCorner.x);
  c.xy += (nrm * aCorner.y * width + dir * (aCorner.x - 0.5) * 1.0) / uRes * c.w;
  c.z -= 0.0012 * c.w; // just in front of the face or the ground it lies on
  gl_Position = c; vKind = aKind; vAcross = aCorner.y * width; vAlong = length(sb - sa) * aCorner.x;
}`;
const WAVE_FS = `#version 300 es
precision highp float;
uniform float uPxRatio, uFade;
in float vKind; in float vAcross; in float vAlong; out vec4 o;
void main() {
  float d = abs(vAcross) * 0.5 / uPxRatio; // CSS pixels from the centre line
  // The whole part of vKind says what the line is (0 P front, 1 S front, 2 the line past which no direct S wave
  // arrives, 3 the hatching of that shadow); the fraction says how far it is faded (0 full strength, 0.4 gone).
  float kindOf = floor(vKind + 0.02), strength = clamp(1.0 - (vKind - kindOf) / 0.4, 0.0, 1.0);
  bool edge = kindOf > 1.5, hatch = kindOf > 2.5;
  float half_ = hatch ? 0.6 : edge ? 0.9 : 1.4;
  float core = 1.0 - smoothstep(half_ - 0.5, half_ + 0.5, d), glow = edge ? 0.0 : exp(-d / 2.0) * 0.38;
  vec3 c = kindOf < 0.5 ? vec3(1.0, 0.98, 0.92) : hatch ? vec3(0.05, 0.03, 0.06) : edge ? vec3(0.80, 0.74, 1.0) : vec3(0.73, 0.93, 0.42);
  float a = max(core * (hatch ? 0.5 : edge ? 0.92 : 0.96), glow) * uFade * strength;
  o = vec4(c * a, a);
}`;
const LINE_FS = `#version 300 es
precision highp float;
uniform float uPxRatio;
in float vKind; in float vGhost; in float vAcross; in float vLimb; out vec4 o;
void main() {
  float half_ = (vKind < 0.5 ? 0.9 : vKind < 1.5 ? 1.4 : 1.2) * uPxRatio * 0.5;
  float a = 1.0 - smoothstep(half_ - 0.5, half_ + 0.5, abs(vAcross) * 0.5);
  vec3 c; float alpha;
  // A section is solid: no map line is drawn across the removed wedge, so nothing reads as lying inside the mantle.
  if (vGhost > 0.5) discard;
  if (vKind < 0.5) { c = mix(vec3(0.016, 0.022, 0.030), vec3(0.56, 0.84, 0.92), vGhost); alpha = mix(0.62, 0.085, vGhost); }
  else if (vKind < 1.5) { c = vec3(0.90, 0.96, 1.00); alpha = mix(0.58, 0.30, vGhost); } // plate boundaries are drawn in a neutral, so no line borrows a colour that means depth
  else if (vKind < 2.5) { c = vec3(0.78, 0.90, 0.98); alpha = mix(0.62, 0.22, vGhost); }
  else if (vKind < 3.5) { c = vec3(0.86, 0.82, 0.72); alpha = mix(0.65, 0.20, vGhost); }
  else { c = vec3(0.70, 0.62, 0.56); alpha = mix(0.40, 0.10, vGhost); }
  alpha *= vLimb;
  o = vec4(c * alpha * a, alpha * a);
}`;

const POINT_VS = COMMON + `
uniform highp int uMode;
layout(location = 0) in vec2 aCorner; layout(location = 1) in vec3 aLLD; layout(location = 2) in float aMag; layout(location = 3) in float aState;
out vec2 vUv; out float vKm; out float vState; out float vSize; out float vGhost; out float vNear; out float vWeight; out float vOff;
void main() {
  // The row under the cursor is marked on the ground only: no dot at depth and no stalk. Those are kept for a row that has been sent there.
  float st = (uMode == 0 && aState > 0.5 && aState < 1.5) ? -1.0 : aState;
  vec3 e = vec3(cos(aLLD.y) * cos(aLLD.x), sin(aLLD.y), -cos(aLLD.y) * sin(aLLD.x));
  float r = uMode == 1 ? 1.0016 : warp(1.0 - aLLD.z / ${EARTH_KM}.0);
  vec3 w = uRot * (e * r);
  vec4 c = uVP * vec4(w, 1.0);
  vGhost = (uCut > 0.5 && w.x > 0.0 && w.z > 0.0) ? 1.0 : 0.0;
  // In the open quadrant, events within about 150 km of a cut face read as part of that section; the rest step back.
  vNear = vGhost > 0.5 ? max(1.0 - smoothstep(0.016, 0.034, w.z), 1.0 - smoothstep(0.016, 0.034, w.x)) : 1.0;
  if (st > 0.5) vNear = 1.0;
  // A selected event that hangs in the removed quadrant, clear of both faces, is not on the section the eye sees behind
  // it. It is drawn hollow, with a dashed leader, so it cannot be read as a depth on that face.
  vOff = 0.0;
  { vec3 hw = uRot * (e * warp(1.0 - aLLD.z / ${EARTH_KM}.0)); if (uCut > 0.5 && st > 0.5 && hw.x > ${OFF_FACE} && hw.z > ${OFF_FACE}) vOff = 1.0; }
  float size = (1.5 + pow(1.42, max(aMag, 0.0))) * uPxRatio * uDot * (st > 0.5 ? 1.3 : 1.0);
  // Away from both faces a dot would float in the removed quadrant, in front of whatever lies behind, and read as dust.
  if (uMode == 0) size *= mix(0.6, 1.0, vNear) * smoothstep(0.0, 0.25, vNear);
  if (uMode == 1) size += 1.0 * uPxRatio;
  size += 1.5;
  if (st < -0.5) size = 0.0;
  // One rule for every mark of a selected event: it is drawn only where the event lies on a cut face. Hanging in the
  // removed quarter it would be read against whatever face is behind it, which is a false depth, so nothing is drawn.
  if (vOff > 0.5) size = 0.0;
  // A dot at depth inside solid rock cannot be seen. Leaving it to the depth test let slivers of shallow dots show
  // through the surface as dark specks, so it is not drawn at all unless it is the selected event.
  if (uMode == 0 && vGhost < 0.5 && st < 0.5) size = 0.0;
  c.xy += aCorner * size * 2.0 / uRes * c.w;
  // On the surface a swarm of small events should read as a haze and the few large ones should stand out of it.
  vWeight = st > 0.5 ? 1.0 : smoothstep(1.0, 4.5, aMag);
  // A selected mark on or beside a cut face is drawn whole: a small bias toward the eye keeps the face from halving it.
  if (st > 0.5) c.z -= 0.004 * c.w;
  if (uMode == 1) {
    // A ring on the surface is flat to the screen while the surface under it curves toward the eye, so a depth test
    // against the sphere cut every ring in half. Whether it is in view is decided here instead: it faces the eye or it
    // does not, it shrinks to nothing at the limb, and it is drawn in front.
    float facing = dot(normalize(w), normalize(uEye - w));
    c.xy = (uVP * vec4(w, 1.0)).xy + aCorner * size * smoothstep(0.03, 0.22, facing) * 2.0 / uRes * c.w;
    c.z = -0.999 * c.w;
  }
  gl_Position = c; vUv = aCorner; vKm = aLLD.z; vState = st; vSize = size;
}`;
const POINT_FS = `#version 300 es
precision highp float;
uniform highp int uMode; uniform float uPxRatio; uniform float uDim;
in vec2 vUv; in float vKm; in float vState; in float vSize; in float vGhost; in float vNear; in float vWeight; in float vOff; out vec4 o;
${RAMP_GLSL}
void main() {
  float d = length(vUv) * vSize, edge = vSize - 1.5, aa = 1.0;
  vec3 col = depthRamp(vKm); float alpha;
  if (uMode == 0) {
    float body = 1.0 - smoothstep(edge - aa, edge, d);
    float inkW = 1.0 * uPxRatio, ink = smoothstep(edge - inkW - aa, edge - inkW, d);
    vec3 c = mix(col * (0.82 + 0.30 * (1.0 - d / vSize)), vec3(0.03, 0.02, 0.04), ink * 0.9);
    if (vState > 0.5) { float halo = smoothstep(edge - inkW - aa, edge - inkW, d); c = mix(c, vec3(1.0, 0.98, 0.92), halo); }
    if (vOff > 0.5) { float hole = 1.0 - smoothstep(edge - 2.6 * uPxRatio - aa, edge - 2.6 * uPxRatio, d); body *= 1.0 - hole * 0.86; c = mix(c, col, 0.5); }
    alpha = body * mix(0.34, 0.96, vNear) * (vState > 0.5 ? 1.0 : uDim);
    o = vec4(c * alpha, alpha);
  } else {
    float w = (vState > 0.5 ? 1.6 : 1.0) * uPxRatio;
    float ringA = (1.0 - smoothstep(edge - aa, edge, d)) * smoothstep(edge - w - aa, edge - w, d);
    float fillA = (1.0 - smoothstep(edge - aa, edge, d)) * 0.22;
    // Over the removed wedge only the epicentre of a selected or pinned event is drawn (its stalk explains it).
    if (vGhost > 0.5 && vState < 0.5) discard;
    alpha = max(ringA * mix(0.30, 1.0, vWeight), fillA * mix(0.5, 1.0, vWeight)) * mix(0.95, 0.55, vGhost) * (vState > 0.5 ? 1.0 : uDim);
    o = vec4(mix(col, vec3(1.0), vState > 0.5 ? 0.5 : 0.1) * alpha, alpha);
  }
}`;

const STALK_VS = COMMON + `
layout(location = 0) in vec2 aCorner; layout(location = 1) in vec3 aLLD; layout(location = 3) in float aState;
out float vKm; out float vAlong; out float vAcross; out float vOff; out float vLen;
void main() {
  vec3 e = uRot * vec3(cos(aLLD.y) * cos(aLLD.x), sin(aLLD.y), -cos(aLLD.y) * sin(aLLD.x));
  vec4 ca = uVP * vec4(e, 1.0), cb = uVP * vec4(e * warp(1.0 - aLLD.z / ${EARTH_KM}.0), 1.0);
  vec2 sa = ca.xy / ca.w * uRes, sb = cb.xy / cb.w * uRes, dir = normalize(sb - sa + 1e-6), nrm = vec2(-dir.y, dir.x);
  float width = 1.0 * uPxRatio + 1.0;
  vec4 c = mix(ca, cb, aCorner.x); c.xy += nrm * aCorner.y * width / uRes * c.w;
  if (aState < 1.5 || aLLD.z < 1.0) c = vec4(2.0, 2.0, 2.0, 1.0); // a stalk only for a row sent to depth, never for the row under the cursor
  gl_Position = c; vKm = aLLD.z * aCorner.x; vAlong = aCorner.x; vAcross = aCorner.y * width;
  vec3 h = e * warp(1.0 - aLLD.z / ${EARTH_KM}.0); vLen = length(sb - sa) * aCorner.x;
  vOff = (uCut > 0.5 && h.x > ${OFF_FACE} && h.z > ${OFF_FACE}) ? 1.0 : 0.0;
  if (vOff > 0.5) gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
}`;
const STALK_FS = `#version 300 es
precision highp float;
uniform float uPxRatio; in float vKm; in float vAlong; in float vAcross; in float vOff; in float vLen; out vec4 o;
${RAMP_GLSL}
void main() {
  float a = (1.0 - smoothstep(uPxRatio * 0.5 - 0.5, uPxRatio * 0.5 + 0.5, abs(vAcross) * 0.5)) * 0.9;
  if (vOff > 0.5 && fract(vLen / (9.0 * uPxRatio)) > 0.55) discard;
  o = vec4(depthRamp(vKm) * a, a);
}`;

// A screen-space rectangle textured with a live HTML element. With uOcclude the fragment is hidden
// wherever rock lies between the eye and the anchor point, using the same solid test as the Earth.
const HTML_VS = `#version 300 es
layout(location = 0) in vec2 aCorner; uniform vec4 uRect; uniform vec2 uView; out vec2 vUv; out vec2 vPx;
void main() { vec2 p = uRect.xy + aCorner * uRect.zw; vUv = aCorner; vPx = p; gl_Position = vec4(p.x / uView.x * 2.0 - 1.0, 1.0 - p.y / uView.y * 2.0, 0.0, 1.0); }`;
const HTML_FS = COMMON + `
uniform sampler2D uTex; uniform float uOcclude, uAlpha, uPlaneZ; uniform vec2 uUvScale;
in vec2 vUv; in vec2 vPx; out vec4 o;
${CUT_GLSL}
void main() {
  vec4 c = texture(uTex, vUv * uUvScale) * uAlpha;
  if (uOcclude > 0.5) {
    vec2 ndc = gl_FragCoord.xy / uRes * 2.0 - 1.0; vec4 f = uInvVP * vec4(ndc, 1.0, 1.0);
    // The card is treated as a plate parallel to the section face, at the depth of its hypocentre. Rock in front of that
    // plate hides it. The side face does not count: a card may lie across the fold between the two cut faces.
    vec3 rd = normalize(f.xyz / f.w - uEye);
    int kind; float a, b; float t = hitSolid(uEye, rd, kind, a, b), tCard = (uPlaneZ - uEye.z) / rd.z;
    // Hidden parts stay as a faint ghost so a card behind rock reads as behind it, not as cut off.
    if (t >= 0.0 && kind != 3 && t < tCard - 1e-4) c *= 0.16;
  }
  o = c;
}`;

function program(gl, vs, fs) {
  const p = gl.createProgram();
  for (const [type, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
    const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error('Shader: ' + gl.getShaderInfoLog(s) + '\n' + src.split('\n').map((l, i) => `${i + 1}: ${l}`).join('\n'));
    gl.attachShader(p, s);
  }
  gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error('Link: ' + gl.getProgramInfoLog(p));
  const u = {}; const n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
  for (let i = 0; i < n; i++) { const info = gl.getActiveUniform(p, i); u[info.name] = gl.getUniformLocation(p, info.name); }
  return { p, u };
}

export const CAM_DIR = (() => { const a = 26 * RAD, e = 13 * RAD; return [Math.sin(a) * Math.cos(e), Math.sin(e), Math.cos(a) * Math.cos(e)]; })();
const FOV = 30 * RAD;

export function createScene(canvas) {
  const real = canvas.getContext('webgl2', { antialias: false, alpha: false, depth: true, powerPreference: 'high-performance', preserveDrawingBuffer: false });
  // Without WebGL 2 the page still has to work as a list. Everything below then talks to a stand-in that draws nothing:
  // constants read as their own names, calls do nothing, and the few status questions are answered "fine". The camera
  // sums (project, worldOf, radius) are plain arithmetic and go on working, so nothing else in the page needs to know.
  const gl = real || new Proxy({}, { get: (t, k) => typeof k !== 'string' ? undefined : k === 'canvas' ? canvas : /^[A-Z][A-Z0-9_]*$/.test(k) ? k
    : k === 'getShaderParameter' ? () => true : k === 'getProgramParameter' ? (p, q) => q === 'ACTIVE_UNIFORMS' ? 0 : true : k === 'checkFramebufferStatus' ? () => 'FRAMEBUFFER_COMPLETE' : () => 0 });
  const earth = program(gl, EARTH_VS, EARTH_FS), line = program(gl, LINE_VS, LINE_FS), waveP = program(gl, WAVE_VS, WAVE_FS), point = program(gl, POINT_VS, POINT_FS), stalk = program(gl, STALK_VS, STALK_FS), html = program(gl, HTML_VS, HTML_FS);
  const quad = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, quad);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([0, -1, 1, -1, 0, 1, 1, 1, -1, -1, 1, -1, -1, 1, 1, 1, 0, 0, 1, 0, 0, 1, 1, 1]), gl.STATIC_DRAW);

  const ocean = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, ocean); gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, 1, 1, 0, gl.RED, gl.UNSIGNED_BYTE, new Uint8Array([120]));
  const map = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, map); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, 1, 1, 0, gl.RGB, gl.UNSIGNED_BYTE, new Uint8Array([90, 120, 0]));
  let small = null, pending = false; // the last small-scale picture, and whether a full-size base is still being built
  let mapReady = false, epoch = 0; // epoch changes whenever the base layer's inputs (map, lines) change

  // Lines: instanced segments.
  const lineSets = [0, 1, 2, 3].map(() => { // the fourth holds the wave fronts, rebuilt each frame of a replay
    const vao = gl.createVertexArray(), buf = gl.createBuffer(); gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, quad); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 28, 0); gl.vertexAttribDivisor(1, 1);
    gl.enableVertexAttribArray(2); gl.vertexAttribPointer(2, 3, gl.FLOAT, false, 28, 12); gl.vertexAttribDivisor(2, 1);
    gl.enableVertexAttribArray(3); gl.vertexAttribPointer(3, 1, gl.FLOAT, false, 28, 24); gl.vertexAttribDivisor(3, 1);
    return { vao, buf, count: 0 };
  });
  // A small tiling noise map, built once. R and G are smooth fields, B is fine grain.
  const noise = gl.createTexture();
  { const N = 256, data = new Uint8Array(N * N * 4);
    const lattice = (seed, period) => { const g = new Float32Array(period * period); let s = seed; for (let i = 0; i < g.length; i++) { s = (s * 1664525 + 1013904223) >>> 0; g[i] = s / 4294967296; }
      return (x, y) => { const fx = x * period / N, fy = y * period / N, x0 = Math.floor(fx) % period, y0 = Math.floor(fy) % period, x1 = (x0 + 1) % period, y1 = (y0 + 1) % period; let tx = fx - Math.floor(fx), ty = fy - Math.floor(fy); tx = tx * tx * (3 - 2 * tx); ty = ty * ty * (3 - 2 * ty);
        return (g[y0 * period + x0] * (1 - tx) + g[y0 * period + x1] * tx) * (1 - ty) + (g[y1 * period + x0] * (1 - tx) + g[y1 * period + x1] * tx) * ty; }; };
    const octaves = (seed, periods, weights) => { const o = periods.map((p, i) => lattice(seed + i * 977, p)); return (x, y) => o.reduce((t, f, i) => t + f(x, y) * weights[i], 0); };
    const r = octaves(11, [4, 8, 16, 32, 64], [0.5, 0.25, 0.125, 0.07, 0.055]), g = octaves(503, [4, 8, 16, 32, 64], [0.5, 0.25, 0.125, 0.07, 0.055]), bf = octaves(9001, [32, 64, 128], [0.5, 0.3, 0.2]);
    const st = v => Math.max(0, Math.min(255, Math.round(((v - 0.5) * 1.9 + 0.5) * 255)));
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const k = (y * N + x) * 4; data[k] = st(r(x, y)); data[k + 1] = st(g(x, y)); data[k + 2] = st(bf(x, y)); data[k + 3] = 255; }
    gl.bindTexture(gl.TEXTURE_2D, noise); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, N, N, 0, gl.RGBA, gl.UNSIGNED_BYTE, data); gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR); }

  // Points: instanced quads; state is a separate small buffer because it changes with hover and selection.
  const pointVao = gl.createVertexArray(), pointBuf = gl.createBuffer(), stateBuf = gl.createBuffer(); let pointCount = 0;
  gl.bindVertexArray(pointVao);
  gl.bindBuffer(gl.ARRAY_BUFFER, quad); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 32);
  gl.bindBuffer(gl.ARRAY_BUFFER, pointBuf);
  gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 16, 0); gl.vertexAttribDivisor(1, 1);
  gl.enableVertexAttribArray(2); gl.vertexAttribPointer(2, 1, gl.FLOAT, false, 16, 12); gl.vertexAttribDivisor(2, 1);
  gl.bindBuffer(gl.ARRAY_BUFFER, stateBuf);
  gl.enableVertexAttribArray(3); gl.vertexAttribPointer(3, 1, gl.FLOAT, false, 4, 0); gl.vertexAttribDivisor(3, 1);

  const stalkVao = gl.createVertexArray(); gl.bindVertexArray(stalkVao);
  gl.bindBuffer(gl.ARRAY_BUFFER, quad); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
  gl.bindBuffer(gl.ARRAY_BUFFER, pointBuf); gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 16, 0); gl.vertexAttribDivisor(1, 1);
  gl.bindBuffer(gl.ARRAY_BUFFER, stateBuf); gl.enableVertexAttribArray(3); gl.vertexAttribPointer(3, 1, gl.FLOAT, false, 4, 0); gl.vertexAttribDivisor(3, 1);

  const htmlVao = gl.createVertexArray(); gl.bindVertexArray(htmlVao);
  gl.bindBuffer(gl.ARRAY_BUFFER, quad); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 64);
  gl.bindVertexArray(null);

  const cam = { vp: null, inv: null, eye: [0, 0, 5], rot: qmat3([0, 0, 0, 1]), w: 1, h: 1, dpr: 1, cut: 1, dist: 5, stretch: 0 };

  // view: { cx, cy, radius } in CSS px for where the globe sits at zoom 0; zoom is in octaves; focus is a world point.
  function setCamera({ w, h, dpr, q, zoom, focus, view, cut, stretch = 0 }) {
    cam.stretch = stretch;
    cam.w = w; cam.h = h; cam.dpr = dpr; cam.cut = cut ? 1 : 0; cam.zoom = zoom; cam.radius = view.radius;
    const frac = view.radius / h, d0 = 1 / Math.sin(Math.atan(2 * frac * Math.tan(FOV / 2)));
    const dist = d0 * Math.pow(2, -zoom); cam.dist = dist;
    cam.eye = [focus[0] + CAM_DIR[0] * dist, focus[1] + CAM_DIR[1] * dist, focus[2] + CAM_DIR[2] * dist];
    const proj = perspective(FOV, w / h, Math.max(0.01, dist - 1.6), dist + 2.5), v = lookAt(cam.eye, focus, [0, 1, 0]);
    const ox = view.cx / w * 2 - 1, oy = 1 - view.cy / h * 2;
    const shift = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, ox, oy, 0, 1];
    cam.vp = mul(shift, mul(proj, v)); cam.inv = invert(cam.vp); cam.rot = qmat3(q);
    // World units covered by one device pixel at unit distance.
    cam.px = 2 * Math.tan(FOV / 2) / (h * dpr);
  }
  // World point to CSS pixels, plus distance from the eye.
  function project(world) {
    const c = transform(cam.vp, world);
    return { x: (c[0] * 0.5 + 0.5) * cam.w, y: (0.5 - c[1] * 0.5) * cam.h, dist: Math.hypot(world[0] - cam.eye[0], world[1] - cam.eye[1], world[2] - cam.eye[2]) };
  }
  const RIND = 700 / EARTH_KM, RIND3 = 3 * RIND;
  // Drawn radius for a depth in km; the same mapping as warp() in the shaders.
  let veilTex = null;
  let lastWave = null; // the wave lines last built: seven numbers a segment (two points and its kind), for the tests
  let dimOthers = 1; let waveState = null; // { lon, lat, km, t, field }: the earthquake whose wave fronts are drawn, seconds since it, and its arrival times
  // Where the fronts are, t seconds after the earthquake. `field` holds the first arrival time of each kind of wave at
  // every point of the Earth (rays.js: bent rays in a standard model). A front is the line on a cut face, or on the
  // ground, where that time equals t. Everything is measured in the true Earth and then placed on whatever depth scale
  // is on screen. Where no S wave arrives, the face is hatched once an S wave would have had time to get there; the
  // edge of that shadow is the path of the last S ray to clear the core, and a dashed line on the ground.
  const CORE = 3480 / EARTH_KM, SEG = 192, FR = 72, FP = 144;
  const grid = new Float32Array((FR + 1) * (FP + 1));
  function buildWave() {
    const w = waveState, F = w.field; if (!F) return 0;
    const axis = m3v(cam.rot, unit(w.lon, w.lat)), rs = 1 - w.km / EARTH_KM, out = [], t = w.t, flat = cam.stretch < 0.004;
    const drawn = (p, lift = 1) => { const r = Math.hypot(p[0], p[1], p[2]), k = radius((1 - r) * EARTH_KM) / Math.max(r, 1e-6) * lift; return [p[0] * k, p[1] * k, p[2] * k]; };
    // A dashed line is cut by length along it, so the dashes are the same size wherever the line runs.
    const ON = 0.022, OFF = 0.016;
    const run = (pts, kind, dash = 0) => { let prev = null, s = 0;
      for (const p of pts) {
        if (p && prev) {
          if (!dash) out.push(...prev, ...p, kind);
          else { const len = Math.hypot(p[0] - prev[0], p[1] - prev[1], p[2] - prev[2]), at = u => [prev[0] + (p[0] - prev[0]) * u, prev[1] + (p[1] - prev[1]) * u, prev[2] + (p[2] - prev[2]) * u]; let d = 0;
            while (d < len - 1e-9) { const m = s % (ON + OFF), on = m < ON, to = Math.min(len, d + Math.max(1e-6, on ? ON - m : ON + OFF - m)); if (on && to - d > 2e-6) out.push(...at(d / len), ...at(to / len), kind); s += to - d; d = to; } }
        } else if (!p) s = 0;
        prev = p; } };
    const e1 = norm(cross(axis, Math.abs(axis[1]) < 0.9 ? [0, 1, 0] : [1, 0, 0])), e2 = cross(axis, e1);
    const angle = p => { const r = Math.hypot(p[0], p[1], p[2]) || 1e-9; return Math.acos(Math.min(1, Math.max(-1, (p[0] * axis[0] + p[1] * axis[1] + p[2] * axis[2]) / r))); };
    const ground = (alpha, kind, dash) => { const ca = Math.cos(alpha), sa = Math.sin(alpha), pts = [];
      for (let i = 0; i <= SEG; i++) { const th = i / SEG * 6.2831853, c = Math.cos(th) * sa, d = Math.sin(th) * sa, q = [axis[0] * ca + e1[0] * c + e2[0] * d, axis[1] * ca + e1[1] * c + e2[1] * d, axis[2] * ca + e1[2] * c + e2[2] * d];
        pts.push(cam.cut > 0.5 && q[0] > 0 && q[2] > 0 ? null : drawn(q, 1.0015)); }
      run(pts, kind, dash); };
    const shadowOn = t > F.coreAt;
    if (cam.cut > 0.5) for (const keep of [2, 0]) { // the two cut faces: a point is [0, y, 0] with p[keep] = k, k > 0
      const at = (rho, phi) => { const p = [0, rho * Math.cos(phi), 0]; p[keep] = rho * Math.sin(phi); return p; };
      for (const kind of [0, 1]) {
        for (let i = 0; i <= FR; i++) for (let j = 0; j <= FP; j++) { const p = at(i / FR * 0.9995, j / FP * Math.PI); grid[i * (FP + 1) + j] = arrival(F, kind, i / FR * 0.9995, angle(p)) - t; }
        // The line where the arrival time equals t, cell by cell.
        for (let i = 0; i < FR; i++) for (let j = 0; j < FP; j++) {
          const k = i * (FP + 1) + j, a = grid[k], b = grid[k + 1], c = grid[k + FP + 2], d = grid[k + FP + 1];
          if (a === Infinity || b === Infinity || c === Infinity || d === Infinity) continue; // beside a shadow: no front
          const sa = a > 0, sb = b > 0, sc = c > 0, sd = d > 0; if (sa === sb && sb === sc && sc === sd) continue;
          const pts = [], r0 = i / FR * 0.9995, r1 = (i + 1) / FR * 0.9995, p0 = j / FP * Math.PI, p1 = (j + 1) / FP * Math.PI;
          if (sa !== sb) pts.push(at(r0, p0 + (p1 - p0) * a / (a - b))); if (sb !== sc) pts.push(at(r0 + (r1 - r0) * b / (b - c), p1));
          if (sc !== sd) pts.push(at(r1, p1 + (p0 - p1) * c / (c - d))); if (sd !== sa) pts.push(at(r1 + (r0 - r1) * d / (d - a), p0));
          // A P front ends where the core's shadow begins. It thins out over its last few cells so the end reads
          // as the wave running out, not as a line cut short.
          let fade = 0; const inCore = (i + 0.5) / FR * 0.9995 < CORE;
          if (kind === 0) { let near = 9; for (let di = -4; di <= 5 && near > 1; di++) for (let dj = -4; dj <= 5; dj++) { const i2 = i + di, j2 = j + dj; if (i2 < 0 || i2 > FR || j2 < 0 || j2 > FP) continue; if ((i2 / FR * 0.9995 < CORE) !== inCore) continue; /* a shadow across the core's edge is another region: the front runs right up to the edge */ if (grid[i2 * (FP + 1) + j2] === Infinity) { const dd = Math.max(Math.abs(di - 0.5), Math.abs(dj - 0.5)); if (dd < near) near = dd; } }
            if (near < 2) continue; // the very end of a front, or a crumb of one between two shadows: not drawn
            fade = near >= 4.5 ? 0 : 0.4 * (1 - Math.max(0, near - 1.5) / 3); }
          for (let n = 0; n + 1 < pts.length; n += 2) out.push(...drawn(pts[n]), ...drawn(pts[n + 1]), kind + fade);
        }
      }
      if (shadowOn) { // hatch where no S wave comes, as far as an S wave would have got by now
        const dark = (y, k) => { const r = Math.hypot(y, k); if (r >= CORE) return false; // only the core is hatched: the liquid no S wave crosses
          const p = [0, y, 0]; p[keep] = k; const a = angle(p);
          if (arrival(F, 1, r, a) !== Infinity) return false; const tp = arrival(F, 0, r, a); return (tp !== Infinity ? tp * 1.8 : Math.hypot(p[0] - axis[0] * rs, p[1] - axis[1] * rs, p[2] - axis[2] * rs) * EARTH_KM / 6) < t || t >= F.end - 1; };
        for (let c = -1.4; c < 1; c += 0.034) { let start = null, last = null;
          for (let k = 0.004; k <= 1.001; k += 0.008) { const y = c + k, on = k <= 1 && dark(y, k), p = [0, y, 0]; p[keep] = k;
            if (on) { if (!flat && last) out.push(...drawn(last), ...drawn(p), 3); if (!start) start = p; last = p; }
            else { if (flat && start && last !== start) out.push(...drawn(start), ...drawn(last), 3); start = last = null; } } }
        // the edge of the shadow: the last S ray to clear the core, from where it grazes the core to the ground
        const g = F.graze, pts = []; let deep = 0; for (let n = 0; n < g.length; n += 2) if (g[n] < g[deep]) deep = n;
        // On a face, the points at a given radius and a given angle from the hypocentre are at most two, one on each side.
        const ay = axis[1], ak = axis[keep], den = Math.hypot(ay, ak), base = Math.atan2(ak, ay);
        if (den > 1e-6) for (const sgn of [1, -1]) { pts.length = 0;
          for (let n = deep; n < g.length; n += 2) { const c0 = Math.cos(g[n + 1]) / den, ph = base + sgn * Math.acos(Math.min(1, Math.max(-1, c0))), q = [0, g[n] * Math.cos(ph), 0]; q[keep] = g[n] * Math.sin(ph);
            pts.push(Math.abs(c0) <= 1 && q[keep] > 0 && g[n] < 0.999 ? drawn(q) : null); }
          run(pts, 2, 1); }
      }
    }
    // On the ground: each place where the arrival time passes t is a circle about the epicentre.
    for (const kind of [0, 1]) { const T = F.T[kind], row = (RAY_NR - 1) * RAY_ND;
      for (let j = 0; j + 1 < RAY_ND; j++) { const a = T[row + j] - t, b = T[row + j + 1] - t; if (a === Infinity || b === Infinity || (a > 0) === (b > 0)) continue; ground((j + a / (a - b)) / (RAY_ND - 1) * Math.PI, kind, 0); } }
    if (shadowOn) { const edge = shadowEdge(F) * RAD; ground(edge, 2, 1);
      // The pay-off: as the last S waves come up, the ground no direct S wave reaches is hatched like the core.
      const k = Math.min(1, Math.max(0, (t - F.end * 0.86) / (F.end * 0.12)));
      if (k > 0 && edge < 3.1) { const ce = Math.cos(edge), kind = 3 + 0.4 * (1 - k);
        for (let c = -0.985; c < 1; c += 0.03) { const w = Math.sqrt(1 - c * c), pts = [];
          for (let n = 0; n <= 120; n++) { const th = n / 120 * 6.2831853, ca = Math.cos(th) * w, d = Math.sin(th) * w; if (ca > ce) { pts.push(null); continue; }
            const q = [axis[0] * ca + e1[0] * c + e2[0] * d, axis[1] * ca + e1[1] * c + e2[1] * d, axis[2] * ca + e1[2] * c + e2[2] * d]; pts.push(cam.cut > 0.5 && q[0] > 0 && q[2] > 0 ? null : drawn(q, 1.0012)); }
          run(pts, kind, 0); } } }
    lastWave = out; const n = out.length / 7; if (n) { gl.bindBuffer(gl.ARRAY_BUFFER, lineSets[3].buf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(out), gl.DYNAMIC_DRAW); }
    return n;
  }
  const radius = km => { const r = 1 - km / EARTH_KM, s = RIND + (RIND3 - RIND) * cam.stretch; return r > 1 - RIND ? 1 - (1 - r) / RIND * s : r / (1 - RIND) * (1 - s); };
  const worldOf = (lon, lat, km) => { const u = unit(lon, lat), r = radius(km); return m3v(cam.rot, [u[0] * r, u[1] * r, u[2] * r]); };
  // The world ray under a CSS pixel.
  function ray(x, y) {
    const f = transform(cam.inv, [x / cam.w * 2 - 1, 1 - y / cam.h * 2, 1]);
    const d = [f[0] - cam.eye[0], f[1] - cam.eye[1], f[2] - cam.eye[2]], l = Math.hypot(...d);
    return { ro: cam.eye, rd: [d[0] / l, d[1] / l, d[2] / l] };
  }

  // The world can be drawn into a smaller buffer while things move and at full size once they stop.
  const targets = new Map(); let rw = 1, rh = 1, rs = 1;
  // The full-size base target, with a second colour buffer that shares its depth buffer.
  function base() {
    const t = target(1);
    if (!t.over) {
      t.over = gl.createFramebuffer(); t.overTex = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, t.overTex); gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA8, t.w, t.h);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
      gl.bindFramebuffer(gl.FRAMEBUFFER, t.over); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t.overTex, 0); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, t.depth);
      t.valid = NaN;
    }
    return t;
  }
  function target(scale) {
    const w = Math.max(1, Math.round(canvas.width * scale)), h = Math.max(1, Math.round(canvas.height * scale)), key = w + 'x' + h;
    let t = targets.get(key);
    if (!t) {
      for (const old of targets.values()) if (old.cw !== canvas.width || old.ch !== canvas.height) { if (small && small.t === old) small = null; gl.deleteFramebuffer(old.fbo); gl.deleteTexture(old.tex); gl.deleteRenderbuffer(old.depth); if (old.over) { gl.deleteFramebuffer(old.over); gl.deleteTexture(old.overTex); } targets.delete(old.key); }
      const fbo = gl.createFramebuffer(), tex = gl.createTexture(), depth = gl.createRenderbuffer();
      gl.bindTexture(gl.TEXTURE_2D, tex); gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA8, w, h);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.bindRenderbuffer(gl.RENDERBUFFER, depth); gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT24, w, h);
      gl.bindFramebuffer(gl.FRAMEBUFFER, fbo); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, depth);
      targets.set(key, t = { key, fbo, tex, depth, w, h, cw: canvas.width, ch: canvas.height });
    }
    return t;
  }
  function common(pr) {
    gl.useProgram(pr.p);
    gl.uniformMatrix4fv(pr.u.uVP, false, cam.vp); gl.uniformMatrix4fv(pr.u.uInvVP, false, cam.inv);
    gl.uniformMatrix3fv(pr.u.uRot, false, cam.rot); gl.uniform3fv(pr.u.uEye, cam.eye);
    gl.uniform2f(pr.u.uRes, rw, rh); gl.uniform1f(pr.u.uCut, cam.cut); if (pr.u.uStretch) gl.uniform1f(pr.u.uStretch, cam.stretch); gl.uniform1f(pr.u.uPx, cam.px / rs);
    if (pr.u.uPxRatio) gl.uniform1f(pr.u.uPxRatio, cam.dpr * rs);
    if (pr.u.uDim) gl.uniform1f(pr.u.uDim, dimOthers);
    if (pr.u.uDot) gl.uniform1f(pr.u.uDot, Math.min(1, Math.max(0.62, cam.radius / 400)) * (1 + 0.18 * cam.zoom));
  }

  return {
    gl, cam, setCamera, project, worldOf, radius, ray, get waveLines() { return lastWave; },
    waveHas() { const n = [0, 0, 0, 0]; if (lastWave && waveState) for (let i = 6; i < lastWave.length; i += 7) n[Math.min(3, Math.floor(lastWave[i]))]++; return n; }, // how many pieces of each kind of mark the last picture of the waves held
    get mapReady() { return mapReady; },
    // The coast distance field and lakes are exact (lossless); ocean depth is a smooth field kept apart at half size.
    setMap(image, oceanImage) {
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
      gl.bindTexture(gl.TEXTURE_2D, ocean); gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, gl.RED, gl.UNSIGNED_BYTE, oceanImage); gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      gl.bindTexture(gl.TEXTURE_2D, map);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB8, gl.RGB, gl.UNSIGNED_BYTE, image); gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      mapReady = true; epoch++;
    },
    setLines(buffer) {
      epoch++;
      const dv = new DataView(buffer), n = dv.getUint32(4, true), k = Math.PI / 32767, fine = [], coarse = [], light = []; let o = 8 + n * 4;
      const vec = j => { const lo = dv.getInt16(o + j * 4, true) * k, la = dv.getInt16(o + j * 4 + 2, true) * k; return [Math.cos(la) * Math.cos(lo), Math.sin(la), -Math.cos(la) * Math.sin(lo)]; };
      for (let i = 0; i < n; i++) {
        const kind = dv.getUint8(8 + i * 4), cnt = dv.getUint16(10 + i * 4, true);
        for (let j = 0; j < cnt - 1; j++) fine.push(...vec(j), ...vec(j + 1), kind);
        // Whole-Earth set: every fourth coast vertex, and coast rings too small to see are dropped.
        const stride = kind === 0 ? 4 : 2;
        if (!(kind === 0 && cnt < 12)) for (let j = 0; j < cnt - 1; j += stride) coarse.push(...vec(j), ...vec(Math.min(cnt - 1, j + stride)), kind);
        // Lightest set, used only while the governor has the world at a small scale: plate boundaries and long coasts.
        const far = kind === 0 ? 12 : 3;
        if (!(kind === 0 && cnt < 60)) for (let j = 0; j < cnt - 1; j += far) light.push(...vec(j), ...vec(Math.min(cnt - 1, j + far)), kind);
        o += cnt * 4;
      }
      [fine, coarse, light].forEach((d, i) => { lineSets[i].count = d.length / 7; gl.bindBuffer(gl.ARRAY_BUFFER, lineSets[i].buf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(d), gl.STATIC_DRAW); });
    },
    setPoints(lon, lat, depth, mag) {
      pointCount = lon.length; const a = new Float32Array(pointCount * 4);
      for (let i = 0; i < pointCount; i++) { a[i * 4] = lon[i] * RAD; a[i * 4 + 1] = lat[i] * RAD; a[i * 4 + 2] = depth[i]; a[i * 4 + 3] = Number.isFinite(mag[i]) ? mag[i] : 0; }
      gl.bindBuffer(gl.ARRAY_BUFFER, pointBuf); gl.bufferData(gl.ARRAY_BUFFER, a, gl.STATIC_DRAW);
    },
    setStates(states) { gl.bindBuffer(gl.ARRAY_BUFFER, stateBuf); gl.bufferData(gl.ARRAY_BUFFER, states, gl.DYNAMIC_DRAW); },
    createTexture() { const t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE); return t; },
    // The world is drawn in two layers. The base (ray-cast Earth and map lines) depends only on the camera, so at full
    // size it is kept and reused until `key` changes; events are drawn over a copy of it every frame. A frame in which
    // only the selection changed therefore costs two copies and the points, not a new Earth.
    // On a slow renderer a new full-size base is drawn in `strips` horizontal bands, one per frame, over the last
    // small-scale picture, so no single frame has to wait for the whole Earth. Returns true while bands remain.
    setWave(w) { waveState = w; },
    setDim(v) { dimOthers = v; },
    drawWorld(scale = 1, key = NaN, strips = 1) {
      key = key * 4 + epoch % 4; // NaN (no key given) never matches, so the base is redrawn
      const full = scale >= 0.999, t = full ? base() : target(scale);
      const drawBase = () => {
        gl.disable(gl.BLEND); gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.ALWAYS); gl.depthMask(true);
        common(earth); gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, noise); gl.uniform1i(earth.u.uNoise, 1);
        gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, ocean); gl.uniform1i(earth.u.uOcean, 2);
        gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, map); gl.uniform1i(earth.u.uMap, 0);
        gl.bindVertexArray(null); gl.drawArrays(gl.TRIANGLES, 0, 3);
        gl.depthFunc(gl.LEQUAL); gl.depthMask(false); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
        const ls = lineSets[rs < 0.5 ? 2 : cam.zoom > 1.2 ? 0 : 1];
        if (ls.count) { common(line); gl.bindVertexArray(ls.vao); gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, ls.count); }
      };
      const drawPoints = () => {
        gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); gl.depthMask(false); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
        if (pointCount) {
          common(stalk); gl.bindVertexArray(stalkVao); gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, pointCount);
          common(point); gl.bindVertexArray(pointVao);
          gl.uniform1i(point.u.uMode, 1); gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, pointCount);
          gl.uniform1i(point.u.uMode, 0); gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, pointCount);
        }
        if (waveState) { const n = buildWave(); if (n) { common(waveP); gl.uniform1f(waveP.u.uFade, Math.min(1, 0.45 + waveState.t / 40)); gl.bindVertexArray(lineSets[3].vao); gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, n); } }
        gl.bindVertexArray(null); gl.depthMask(true);
      };
      const use = (fbo, w, h, sc) => { rw = w; rh = h; rs = sc; gl.bindFramebuffer(gl.FRAMEBUFFER, fbo); gl.viewport(0, 0, w, h); };
      const present = (fbo, w, h, filter) => {
        // The browser empties the canvas at the first draw or clear of a frame, and a copy does not count as either: a
        // frame made only of copies (no earthquakes loaded, nothing moving) was emptied after the picture was put on it.
        // So the canvas is cleared here, before the copy.
        gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.disable(gl.SCISSOR_TEST); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
        gl.bindFramebuffer(gl.READ_FRAMEBUFFER, fbo); gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, null);
        gl.blitFramebuffer(0, 0, w, h, 0, 0, canvas.width, canvas.height, gl.COLOR_BUFFER_BIT, filter);
        gl.bindFramebuffer(gl.FRAMEBUFFER, null); rw = canvas.width; rh = canvas.height; rs = 1; gl.viewport(0, 0, rw, rh);
      };
      if (!full) { // a moving frame: everything at the small size, stretched to the canvas
        use(t.fbo, t.w, t.h, scale); drawBase(); drawPoints(); small = { t, key };
        present(t.fbo, t.w, t.h, gl.LINEAR); pending = false; return false;
      }
      let done = t.h;
      if (t.valid !== key) {
        if (strips <= 1) { use(t.fbo, t.w, t.h, 1); drawBase(); t.valid = key; t.sharpAt = 0; }
        else {
          if (t.progKey !== key) {
            t.progKey = key; t.rows = 0; t.sharpAt = 0;
            if (!small || small.key !== key) { // nothing to stand on yet: a quick small picture first
              const st = target(0.32); use(st.fbo, st.w, st.h, 0.32); drawBase(); small = { t: st, key };
            }
          }
          const y0 = t.rows, y1 = Math.min(t.h, y0 + Math.ceil(t.h / strips));
          use(t.fbo, t.w, t.h, 1); gl.enable(gl.SCISSOR_TEST); gl.scissor(0, y0, t.w, y1 - y0); drawBase(); gl.disable(gl.SCISSOR_TEST);
          t.rows = done = y1; if (y1 >= t.h) { t.valid = key; t.progKey = NaN; t.sharpAt = performance.now(); }
        }
      }
      // Compose: the small picture until the base is whole, then the base; events over either.
      gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, t.over);
      // A sharp picture built over several frames is laid over the soft one a little at a time (about a fifth of a second),
      // so the Earth comes into focus and never changes in a single frame. A picture drawn whole in one frame needs none of this.
      if (t.sharpAt && t.sharpFor !== t.sharpAt) { t.sharpFor = t.sharpAt; t.sharpV = 0; t.sharpL = t.sharpAt; } if (t.sharpAt) { const nw = performance.now(); t.sharpV += Math.min(55, Math.max(0, nw - t.sharpL)) / 220; t.sharpL = nw; } /* on its own clock, which a slow frame moves on by 55 ms at most, a quarter of the change: one late frame never brings half of it by itself, and a machine drawing 15 frames a second still ends it in four */
      const sm = t.sharpAt && small && small.key === key ? Math.min(1, t.sharpV) : 1, mix = sm * sm * (3 - 2 * sm); if (sm >= 1) t.sharpAt = 0;
      if (done < t.h || mix < 1) { gl.bindFramebuffer(gl.READ_FRAMEBUFFER, small.t.fbo); gl.blitFramebuffer(0, 0, small.t.w, small.t.h, 0, 0, t.w, t.h, gl.COLOR_BUFFER_BIT, gl.LINEAR); }
      // The sharp picture replaces the soft one only once it is whole: a picture that is sharp below a line and soft
      // above it reads as broken, where a soft picture that then sharpens reads as arriving.
      if (done >= t.h && mix >= 1) { gl.bindFramebuffer(gl.READ_FRAMEBUFFER, t.fbo); gl.blitFramebuffer(0, 0, t.w, t.h, 0, 0, t.w, t.h, gl.COLOR_BUFFER_BIT, gl.NEAREST); }
      use(t.over, t.w, t.h, 1);
      if (done >= t.h && mix < 1) {
        gl.disable(gl.DEPTH_TEST); gl.enable(gl.BLEND); gl.blendColor(0, 0, 0, mix); gl.blendFunc(gl.CONSTANT_ALPHA, gl.ONE_MINUS_CONSTANT_ALPHA);
        common(html); gl.bindVertexArray(htmlVao); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, t.tex); gl.uniform1i(html.u.uTex, 0);
        gl.uniform4f(html.u.uRect, 0, cam.h, cam.w, -cam.h); gl.uniform2f(html.u.uView, cam.w, cam.h); // upside down: a picture drawn here has its first row at the bottom
        gl.uniform1f(html.u.uAlpha, 1); gl.uniform1f(html.u.uOcclude, 0); gl.uniform1f(html.u.uPlaneZ, 0); gl.uniform2f(html.u.uUvScale, 1, 1);
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); gl.bindVertexArray(null);
      }
      drawPoints();
      present(t.over, t.w, t.h, gl.NEAREST);
      pending = done < t.h || mix < 1; return pending;
    },
    get pending() { return pending; },
    get live() { return !!real; },
    // rect in CSS px; uv scale lets a texture larger than the element be reused.
    // Everything outside the picture is cleared, so the Earth never shows round the edges of a panel.
    mat(r) {
      gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.enable(gl.SCISSOR_TEST); gl.clearColor(0, 0, 0, 0);
      const d = cam.dpr, W = canvas.width, H = canvas.height, x0 = Math.round(r.x * d), x1 = Math.round((r.x + r.w) * d), y0 = Math.round((cam.h - r.y - r.h) * d), y1 = Math.round((cam.h - r.y) * d);
      for (const [x, y, w, h] of [[0, 0, x0, H], [x1, 0, W - x1, H], [x0, 0, x1 - x0, y0], [x0, y1, x1 - x0, H - y1]]) if (w > 0 && h > 0) { gl.scissor(x, y, w, h); gl.clear(gl.COLOR_BUFFER_BIT); }
      gl.disable(gl.SCISSOR_TEST);
    },
    // A flat sheet of one colour over part of the picture: the page background, drawn over the Earth while it is not yet whole.
    veil(rect, alpha, rgb) {
      if (!veilTex) { veilTex = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, veilTex); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([rgb[0], rgb[1], rgb[2], 255]));
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE); }
      this.drawHtml(veilTex, rect, { alpha });
    },
    drawHtml(texture, rect, { alpha = 1, planeZ = null, uvScale = [1, 1], clip = null } = {}) {
      if (clip) { gl.enable(gl.SCISSOR_TEST); gl.scissor(Math.round(clip.x * cam.dpr), Math.round((cam.h - clip.y - clip.h) * cam.dpr), Math.max(0, Math.round(clip.w * cam.dpr)), Math.max(0, Math.round(clip.h * cam.dpr))); }
      gl.disable(gl.DEPTH_TEST); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      common(html); gl.bindVertexArray(htmlVao);
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, texture); gl.uniform1i(html.u.uTex, 0);
      gl.uniform4f(html.u.uRect, rect.x, rect.y, rect.w, rect.h); gl.uniform2f(html.u.uView, cam.w, cam.h);
      gl.uniform1f(html.u.uAlpha, alpha); gl.uniform1f(html.u.uOcclude, planeZ == null ? 0 : 1); gl.uniform1f(html.u.uPlaneZ, planeZ ?? 0);
      gl.uniform2f(html.u.uUvScale, uvScale[0], uvScale[1]);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); gl.bindVertexArray(null);
      if (clip) gl.disable(gl.SCISSOR_TEST);
    },
  };
}
