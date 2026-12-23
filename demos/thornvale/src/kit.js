// Loads the Blender kit and texture sets and builds the browser materials:
// textured PBR stone, plaster, timber and roofs; wind-blown leaf cards;
// window glass and lanterns that light up at night.
import * as THREE from '../../_shared/three-r187/build/three.webgpu.js';
import { GLTFLoader } from '../../_shared/three-r187/addons/loaders/GLTFLoader.js';
import {
  Fn, vec2, vec3, float, uniform, texture, uv, positionWorld, positionLocal, positionGeometry, normalMap, clamp, mix, step, hash, floor,
  sin, instancedBufferAttribute, attribute, smoothstep, fract, dot, vec4, cameraPosition, normalize, pow, max, mx_noise_float,
} from '../../_shared/three-r187/build/three.tsl.js';

export const env = {
  time: uniform(0), // seconds, for wind and flicker
  night: uniform(0), // 0 day .. 1 night
  wet: uniform(0), // 0 dry .. 1 soaked
  wind: uniform(1),
  sunDir: uniform(new THREE.Vector3(0, 1, 0)), // towards the sun
  sunCol: uniform(new THREE.Color(0, 0, 0)), // sun colour times strength (0 at night, dim in cloud)
};

const SETS = ['ashlar', 'rubble', 'plaster', 'timber', 'roofclay', 'roofslate', 'cobbles', 'flagstone', 'grass', 'dirt', 'rock', 'bark', 'planks'];

export async function loadTextures(base, onProgress) {
  const loader = new THREE.TextureLoader();
  const tex = {};
  const jobs = [];
  for (const n of SETS) for (const k of ['color', 'orm', 'normal']) jobs.push([n, k]);
  let done = 0;
  // scans.json records each scanned material: the metres one repeat covers and,
  // for kit meshes, the UV scale that shows it at true size
  const scans = await fetch(`${base}/scans.json`).then((r) => r.json());
  await Promise.all([
    ...jobs.map(async ([n, k]) => {
      const t = await loader.loadAsync(`${base}/${n}_${k}.webp`);
      t.wrapS = t.wrapT = THREE.RepeatWrapping;
      t.flipY = false;
      t.colorSpace = k === 'color' ? THREE.SRGBColorSpace : THREE.NoColorSpace;
      t.anisotropy = 8;
      (tex[n] = tex[n] || {})[k] = t;
      onProgress?.(++done / (jobs.length + 1));
    }),
    loader.loadAsync(`${base}/leaves.webp`).then((t) => {
      t.flipY = false;
      t.colorSpace = THREE.SRGBColorSpace;
      t.anisotropy = 8;
      tex.leaves = t;
      onProgress?.(++done / (jobs.length + 1));
    }),
  ]);
  for (const n of SETS) Object.assign(tex[n], { metres: scans[n].metres, uvScale: scans[n].uvScale ?? 1 });
  return tex;
}

// PBR from a texture set on the mesh UVs, darkened and glossier when wet.
// `weather` adds what a wall picks up over decades: damp and dirt where it meets
// the ground, and slow value drift across large faces so no two bays match.
export function pbr(set, { tint = [1, 1, 1], uvScale = set.uvScale, normalScale = 1, porous = 0.6, weather = 0 } = {}) {
  const m = new THREE.MeshStandardNodeMaterial();
  const u = uv().mul(uvScale);
  const orm = texture(set.orm, u);
  const wetDarken = mix(float(1), float(1 - porous * 0.45), env.wet);
  let base = texture(set.color, u).rgb.mul(vec3(...tint));
  let grime = float(0);
  if (weather > 0) {
    const macro = mx_noise_float(positionWorld.mul(0.11)).mul(0.5).add(0.5);
    const blotch = mx_noise_float(positionWorld.mul(vec3(0.9, 0.35, 0.9))).mul(0.5).add(0.5);
    // height above the piece's own base: the template geometry, before instancing
    // (positionLocal is already the placed position here, so it never reached the ground band)
    grime = smoothstep(0.0, 1.4, positionGeometry.y.sub(blotch.mul(0.9))).oneMinus().mul(weather);
    base = base.mul(mix(float(0.86), float(1.1), macro));
    base = mix(base, base.mul(vec3(0.5, 0.52, 0.42)), grime.mul(0.75));
  }
  m.colorNode = base.mul(wetDarken);
  m.roughnessNode = clamp(mix(orm.g, orm.g.mul(0.55), env.wet).add(grime.mul(0.1)), 0.05, 1);
  m.metalnessNode = orm.b;
  m.aoNode = orm.r.mul(0.55).add(0.45); // screen-space AO is applied as well; full scan AO on top crushed the shade
  // textures load with flipY = false, so image-up is decreasing v: flip green to match
  m.normalNode = normalMap(texture(set.normal, u), vec2(normalScale, -normalScale));
  return m;
}

const TEXTURED = {
  Ashlar: ['ashlar', { tint: [1.12, 1.1, 1.06], weather: 1 }],
  Rubble: ['rubble', { weather: 1 }],
  Plaster: ['plaster', { tint: [1.12, 1.08, 0.98], porous: 0.3, weather: 0.8 }],
  Plaster2: ['plaster', { tint: [1.14, 1.0, 0.76], porous: 0.3, weather: 0.8 }],
  Plaster3: ['plaster', { tint: [1.12, 0.93, 0.83], porous: 0.3, weather: 0.8 }],
  Timber: ['timber', { tint: [0.5, 0.37, 0.27] }], // the scan is weathered grey oak; frames were tarred dark
  RoofClay: ['roofclay', { porous: 0.3 }],
  RoofSlate: ['roofslate', { porous: 0.2 }],
  Cobbles: ['cobbles', {}],
  Flagstone: ['flagstone', { tint: [0.74, 0.74, 0.74] }],
  Planks: ['planks', {}],
  Bark: ['bark', {}],
};

// Leaf cards: alpha-tested atlas, per-instance colour cell, wind sway, and a
// little light let through from behind.
// cellAttr: 'geometry' reads a per-instance 'cell' attribute from the mesh's own
// geometry, so one material serves every tree batch; an attribute object binds
// that attribute; nothing means green.
export function leafMaterial(atlas, cellAttr) {
  const m = new THREE.MeshStandardNodeMaterial({ side: THREE.DoubleSide, alphaTest: 0.5, transparent: false });
  const cell = cellAttr === 'geometry' ? attribute('cell', 'float') : cellAttr ? instancedBufferAttribute(cellAttr) : float(0);
  // 0 green (no shift), 1 autumn orange (+u), 2 golden yellow (+v)
  const off = vec2(step(0.5, cell).mul(step(cell, 1.5)).mul(0.5), step(1.5, cell).mul(0.5));
  const isFir = step(0.5, uv().x).mul(step(0.5, uv().y)); // the fir cell never shifts
  const u = uv().add(off.mul(float(1).sub(isFir)));
  const c = texture(atlas, u);
  m.colorNode = c.rgb.mul(0.72);
  m.opacityNode = c.a;
  m.roughnessNode = float(0.75);
  m.metalnessNode = float(0);
  // wind: sway grows with height above the trunk base
  const h = positionGeometry.y.max(0); // template height, so sway does not grow with the hill the tree stands on
  const w = env.wind.mul(h.mul(0.012));
  const ph = positionWorld.x.mul(0.05).add(positionWorld.z.mul(0.04));
  const sway = vec3(sin(env.time.mul(1.3).add(ph)).mul(w), 0, sin(env.time.mul(1.1).add(ph.mul(1.3))).mul(w.mul(0.7)));
  const flutter = sin(env.time.mul(7).add(positionLocal.x.mul(3).add(positionLocal.z.mul(3)))).mul(0.03).mul(env.wind);
  m.positionNode = positionLocal.add(sway).add(vec3(flutter, flutter.mul(0.5), 0));
  // translucency: a faint glow all day, and a strong forward-scatter glow when
  // looking towards the sun through the leaves (backlit foliage)
  const toFrag = normalize(positionWorld.sub(cameraPosition));
  const scatter = pow(max(dot(toFrag, env.sunDir), 0), 6);
  m.emissiveNode = c.rgb.mul(float(0.06).mul(float(1).sub(env.night)).add(scatter.mul(env.sunCol).mul(0.09)));
  return m;
}

function glassMaterial() {
  const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.06, metalness: 0.0 });
  m.colorNode = vec3(0.02, 0.025, 0.03);
  const cell = floor(positionWorld.mul(1.2));
  const r = hash(cell.x.add(cell.y.mul(31.0)).add(cell.z.mul(57.0)));
  const lit = step(0.45, r);
  const warm = mix(vec3(1.0, 0.62, 0.28), vec3(1.0, 0.8, 0.5), hash(r.add(3.0)));
  const flick = sin(env.time.mul(3.0).add(r.mul(40.0))).mul(0.06).add(0.94);
  m.emissiveNode = warm.mul(lit).mul(env.night).mul(flick).mul(2.2);
  return m;
}

function lanternMaterial() {
  const m = new THREE.MeshStandardNodeMaterial({ color: 0x9a7a4a, roughness: 0.4 });
  const flick = sin(env.time.mul(11.0).add(positionWorld.x)).mul(sin(env.time.mul(7.3).add(positionWorld.z))).mul(0.12).add(0.9);
  m.emissiveNode = vec3(1.0, 0.62, 0.25).mul(mix(float(0.15), float(6.0), env.night)).mul(flick);
  return m;
}

function waterMaterial() {
  const m = new THREE.MeshStandardNodeMaterial({ color: 0x0a1512, roughness: 0.05, metalness: 0.0 });
  m.aoNode = float(0.3); // occlusion also scales the sky reflection; envMapIntensity has no effect with scene.environment
  // drifting noise ripples (a product of two sines tiled into a visible checkerboard)
  const p = positionWorld.xz.mul(2.2);
  const t = env.time.mul(0.7);
  const nx = mx_noise_float(vec3(p.x, p.y, t)).add(mx_noise_float(vec3(p.x.mul(2.3), p.y.mul(2.3), t.mul(1.6))).mul(0.5));
  const ny = mx_noise_float(vec3(p.x.add(17.0), p.y.sub(9.0), t)).add(mx_noise_float(vec3(p.x.mul(2.3).add(5.0), p.y.mul(2.3), t.mul(1.6))).mul(0.5));
  m.normalNode = normalMap(vec3(nx.mul(0.035).add(0.5), ny.mul(0.035).add(0.5), 1.0));
  return m;
}

function templatesFrom(gltf) {
  const kit = new Map();
  gltf.scene.updateMatrixWorld(true);
  for (const node of gltf.scene.children) {
    const parts = [];
    node.traverse((o) => {
      if (o.isMesh) parts.push({ geometry: o.geometry, material: o.material, matName: o.material.name, matrix: o.matrixWorld.clone() });
    });
    const box = new THREE.Box3();
    for (const p of parts) {
      p.geometry.computeBoundingBox();
      box.union(p.geometry.boundingBox.clone().applyMatrix4(p.matrix));
    }
    kit.set(node.name, { name: node.name, parts, box });
  }
  return kit;
}

export async function loadKit(base, onProgress) {
  const loader = new GLTFLoader();
  let pk = 0;
  let pt = 0;
  const report = () => onProgress?.(pk * 0.6 + pt * 0.4);
  const [gltf, foot, tex] = await Promise.all([
    loader.loadAsync(`${base}/thornvale-kit.glb`, (e) => { if (e.total) { pk = e.loaded / e.total; report(); } }),
    fetch(`${base}/thornvale-kit.json`).then((r) => r.json()),
    loadTextures(`${base}/tex`, (f) => { pt = f; report(); }),
  ]);
  const kit = templatesFrom(gltf);
  const shared = new Map();
  for (const [name, [set, opts]] of Object.entries(TEXTURED)) shared.set(name, pbr(tex[set], opts));
  shared.set('Glass', glassMaterial());
  shared.set('Lantern', lanternMaterial());
  shared.set('Water', waterMaterial());
  const fix = (mat) => {
    if (shared.has(mat.name)) return shared.get(mat.name);
    const m = new THREE.MeshStandardNodeMaterial();
    m.color.copy(mat.color);
    m.roughness = mat.roughness;
    m.metalness = mat.metalness;
    m.name = mat.name;
    shared.set(mat.name, m);
    return m;
  };
  for (const t of kit.values()) for (const p of t.parts) if (p.matName !== 'Leaves') p.material = fix(p.material);
  return { kit, foot, tex, mats: Object.fromEntries(shared) };
}

// One batch of instances of a template: one InstancedMesh per part.
// A geometry that shares the template's buffers and adds per-instance attributes.
function shareGeometry(src, attrs) {
  const g = new THREE.BufferGeometry();
  g.setIndex(src.index);
  for (const [k, a] of Object.entries(src.attributes)) g.setAttribute(k, a);
  for (const [k, a] of Object.entries(attrs)) g.setAttribute(k, a);
  if (!src.boundingSphere) src.computeBoundingSphere();
  if (!src.boundingBox) src.computeBoundingBox();
  g.boundingSphere = src.boundingSphere;
  g.boundingBox = src.boundingBox;
  return g;
}

export class Batch {
  constructor(template, capacity, scene, { attrs = [], geomAttrs = false, materialFor = null, dynamic = false, shadows = true } = {}) {
    this.count = 0;
    this.capacity = Math.max(1, capacity);
    this.attrs = {};
    for (const a of attrs) this.attrs[a] = new THREE.InstancedBufferAttribute(new Float32Array(this.capacity), 1);
    this.meshes = template.parts.map((p) => {
      const mat = (materialFor && materialFor(p, this.attrs)) || p.material;
      const geo = geomAttrs ? shareGeometry(p.geometry, this.attrs) : p.geometry;
      const m = new THREE.InstancedMesh(geo, mat, this.capacity);
      m.count = 0;
      m.userData.local = p.matrix;
      m.castShadow = shadows;
      m.receiveShadow = true;
      if (dynamic) {
        m.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
        m.frustumCulled = false;
      }
      scene.add(m);
      return m;
    });
    this.tmp = new THREE.Matrix4();
  }

  add(matrix, values = {}) {
    if (this.count >= this.capacity) return -1;
    const i = this.count++;
    for (const m of this.meshes) {
      this.tmp.multiplyMatrices(matrix, m.userData.local);
      m.setMatrixAt(i, this.tmp);
      m.count = this.count;
    }
    for (const [k, v] of Object.entries(values)) this.attrs[k]?.setX(i, v);
    return i;
  }

  setVisible(v) {
    for (const m of this.meshes) m.visible = v;
  }

  setShadow(v) {
    for (const m of this.meshes) m.castShadow = v;
  }

  commit() {
    for (const m of this.meshes) {
      m.instanceMatrix.needsUpdate = true;
      if (m.frustumCulled) {
        m.computeBoundingSphere();
        m.computeBoundingBox();
      }
    }
    for (const a of Object.values(this.attrs)) a.needsUpdate = true;
  }
}
