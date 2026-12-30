// The cutaway solid, in world space: a unit sphere with the quadrant x > 0, z > 0 removed.
// The same test runs in the shaders (see CUT_GLSL) and here, so occlusion of an HTML card is decided
// by one rule whether the card is drawn in WebGL or placed as an ordinary element.
export const CUT_GLSL = `
// Returns the distance along the ray to the first solid point, or -1. kind: 1 surface, 2 section face (z = 0), 3 side face (x = 0).
float hitSolid(vec3 ro, vec3 rd, out int kind, out float tEnter, out float tExit) {
  kind = 0; tEnter = -1.0; tExit = -1.0;
  float b = dot(ro, rd), c = dot(ro, ro) - 1.0, h = b * b - c;
  if (h < 0.0) return -1.0;
  h = sqrt(h); float t0 = -b - h, t1 = -b + h;
  if (t1 < 0.0) return -1.0;
  tEnter = max(t0, 0.0); tExit = t1;
  vec3 p = ro + rd * tEnter;
  if (uCut < 0.5 || !(p.x > 0.0 && p.z > 0.0)) { kind = 1; return tEnter; }
  float best = -1.0;
  if (rd.z < 0.0) { float t = -ro.z / rd.z; vec3 q = ro + rd * t; if (t > tEnter && t < t1 && q.x > 0.0) { best = t; kind = 2; } }
  if (rd.x < 0.0) { float t = -ro.x / rd.x; vec3 q = ro + rd * t; if (t > tEnter && t < t1 && q.z > 0.0 && (best < 0.0 || t < best)) { best = t; kind = 3; } }
  return best;
}`;

// True when the world point p is hidden from the camera at ro by rock.
export function occluded(ro, p, cut = true) {
  const d = [p[0] - ro[0], p[1] - ro[1], p[2] - ro[2]], L = Math.hypot(d[0], d[1], d[2]);
  const rd = [d[0] / L, d[1] / L, d[2] / L];
  const b = ro[0] * rd[0] + ro[1] * rd[1] + ro[2] * rd[2], c = ro[0] * ro[0] + ro[1] * ro[1] + ro[2] * ro[2] - 1;
  let h = b * b - c; if (h < 0) return false; h = Math.sqrt(h);
  const t0 = Math.max(-b - h, 0), t1 = -b + h; if (t1 < 0) return false;
  const at = t => [ro[0] + rd[0] * t, ro[1] + rd[1] * t, ro[2] + rd[2] * t];
  const e = at(t0);
  let hit = -1;
  if (!cut || !(e[0] > 0 && e[2] > 0)) hit = t0;
  else {
    if (rd[2] < 0) { const t = -ro[2] / rd[2], q = at(t); if (t > t0 && t < t1 && q[0] > 0) hit = t; }
    if (rd[0] < 0) { const t = -ro[0] / rd[0], q = at(t); if (t > t0 && t < t1 && q[2] > 0 && (hit < 0 || t < hit)) hit = t; }
  }
  return hit >= 0 && hit < L - 1e-3;
}
