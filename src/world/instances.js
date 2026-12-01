import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';

/**
 * Trees, palms, streetlights and roof tanks from the per-chunk instance files, drawn as a few large
 * InstancedMeshes (one per part) that are re-filled whenever the loaded chunk set or
 * the floating origin changes. ~100k instances cost ~12 draw calls.
 */

function colorize(geo, rgb) {
  const n = geo.attributes.position.count;
  const c = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) c.set(rgb, i * 3);
  geo.setAttribute('color', new THREE.BufferAttribute(c, 3));
  return geo;
}

function part(geo, rgb, x = 0, y = 0, z = 0) {
  const g = geo.index ? geo.toNonIndexed() : geo;
  g.translate(x, y, z);
  if (!g.attributes.uv) g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(g.attributes.position.count * 2), 2));
  return colorize(g, rgb);
}

/** Broadleaf tree (neem / peepal look): lumpy canopy of leaf-textured blobs. Unit height ~1. */
function treeGeometries() {
  const trunk = new THREE.CylinderGeometry(0.035, 0.06, 0.5, 6);
  trunk.translate(0, 0.25, 0);
  const blobs = [];
  const rnd = mulberry(7);
  const spots = [[0, 0.64, 0, 0.34], [0.2, 0.56, 0.06, 0.25], [-0.18, 0.58, -0.09, 0.26], [0.05, 0.8, -0.13, 0.23], [-0.06, 0.78, 0.17, 0.23], [0.14, 0.72, -0.19, 0.21], [-0.2, 0.68, 0.14, 0.2]];
  for (const [x, y, z, r] of spots) {
    const g = new THREE.IcosahedronGeometry(r, 1);
    const p = g.attributes.position;
    for (let i = 0; i < p.count; i++) {
      const v = new THREE.Vector3().fromBufferAttribute(p, i);
      v.multiplyScalar(0.85 + rnd() * 0.3);
      p.setXYZ(i, v.x + x, v.y + y, v.z + z);
    }
    g.computeVertexNormals();
    // spherical leaf-card UVs, repeated
    const uv = new Float32Array(p.count * 2);
    for (let i = 0; i < p.count; i++) {
      const v = new THREE.Vector3().fromBufferAttribute(p, i).sub(new THREE.Vector3(x, y, z)).normalize();
      uv[i * 2] = (Math.atan2(v.z, v.x) / Math.PI + 1) * 1.5;
      uv[i * 2 + 1] = v.y * 1.5 + 1.5;
    }
    g.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
    blobs.push(g.index ? g.toNonIndexed() : g);
  }
  return { trunk, canopy: mergeGeometries(blobs) };
}

/** Coconut / date palm: curved trunk and drooping frond cards. Unit height ~1. */
function palmGeometries() {
  const pts = [];
  for (let i = 0; i <= 8; i++) {
    const t = i / 8;
    pts.push(new THREE.Vector3(Math.sin(t * 1.4) * 0.08, t * 0.92, 0));
  }
  const trunk = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 8, 0.025, 6, false);
  const top = pts[pts.length - 1];
  const fronds = [];
  const N = 11;
  for (let f = 0; f < N; f++) {
    const a = (f / N) * Math.PI * 2 + (f % 2) * 0.2;
    const len = 0.42 + (f % 3) * 0.04;
    const segs = 6;
    const pos = [], uv = [], idx = [];
    for (let s = 0; s <= segs; s++) {
      const t = s / segs;
      const r = t * len;
      const y = top.y + 0.06 * Math.sin(t * Math.PI) * 2 - t * t * 0.28;
      const w = 0.075 * Math.sin(Math.PI * Math.min(1, t * 1.1 + 0.05));
      const cx = top.x + Math.cos(a) * r, cz = Math.sin(a) * r;
      const px = -Math.sin(a) * w, pz = Math.cos(a) * w;
      pos.push(cx - px, y, cz - pz, cx + px, y, cz + pz);
      uv.push(0, t, 1, t);
      if (s < segs) {
        const b = s * 2;
        idx.push(b, b + 1, b + 2, b + 1, b + 3, b + 2);
      }
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
    g.setIndex(idx);
    g.computeVertexNormals();
    fronds.push(g.index ? g.toNonIndexed() : g);
  }
  return { trunk, fronds: mergeGeometries(fronds) };
}

function mulberry(a) {
  return () => {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Street light: pole + arm (metal) and lamp head, +x points over the road. */
function lightGeometries() {
  const pole = new THREE.CylinderGeometry(0.07, 0.11, 9, 6);
  pole.translate(0, 4.5, 0);
  const arm = new THREE.BoxGeometry(1.9, 0.09, 0.09);
  arm.translate(0.95, 8.8, 0);
  const head = new THREE.BoxGeometry(0.7, 0.16, 0.28);
  head.translate(1.75, 8.68, 0);
  return { pole: mergeGeometries([pole.toNonIndexed(), arm.toNonIndexed()]), head };
}

function poolTexture() {
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const g = c.getContext('2d');
  const grd = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  grd.addColorStop(0, 'rgba(255,200,140,0.9)');
  grd.addColorStop(0.4, 'rgba(255,170,100,0.35)');
  grd.addColorStop(1, 'rgba(255,150,80,0)');
  g.fillStyle = grd;
  g.fillRect(0, 0, 128, 128);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

const TANK_COLORS = [0x1c1c1e, 0x284c8a, 0xdedcd6].map((c) => new THREE.Color(c));

// ---------------------------------------------------------------- facade details
// All models: +x points out of the wall, the wall plane is x = 0, width runs along z.
const C_CONCRETE = [0.72, 0.69, 0.64], C_RAIL = [0.1, 0.1, 0.11], C_WHITE = [0.86, 0.86, 0.84];
const C_GRILLE = [0.35, 0.36, 0.37], C_FRAME = [0.55, 0.52, 0.48], C_PAINT = [1, 1, 1];
function bx(w, h, d, x, y, z, rgb) {
  // w along x (depth), h along y, d along z
  return colorizeBox(new THREE.BoxGeometry(w, h, d), rgb, x, y, z);
}
function colorizeBox(g, rgb, x, y, z) {
  const ng = g.toNonIndexed();
  ng.translate(x, y, z);
  const n = ng.attributes.position.count;
  const c = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) c.set(rgb, i * 3);
  ng.setAttribute('color', new THREE.BufferAttribute(c, 3));
  return ng;
}
function detailGeometries() {
  const balcony = [bx(1.15, 0.14, 2.6, 0.575, 0.07, 0, C_CONCRETE), bx(1.15, 0.06, 2.6, 0.575, -0.03, 0, [0.6, 0.57, 0.53])];
  balcony.push(bx(0.05, 0.05, 2.6, 1.12, 1.02, 0, C_RAIL), bx(0.05, 0.04, 2.6, 1.12, 0.3, 0, C_RAIL));
  for (const z of [-1.27, 1.27]) balcony.push(bx(1.1, 0.05, 0.05, 0.57, 1.02, z, C_RAIL), bx(0.05, 0.9, 0.05, 1.12, 0.6, z, C_RAIL));
  for (let i = 1; i < 8; i++) balcony.push(bx(0.025, 0.72, 0.025, 1.12, 0.66, -1.27 + i * 0.3175, C_RAIL));
  const ac = [bx(0.3, 0.56, 0.86, 0.17, 0.28, 0, C_WHITE), bx(0.02, 0.4, 0.5, 0.33, 0.28, -0.12, C_GRILLE),
    bx(0.36, 0.04, 0.04, 0.18, -0.02, -0.38, C_RAIL), bx(0.36, 0.04, 0.04, 0.18, -0.02, 0.38, C_RAIL)];
  const door = [
    bx(0.1, 2.5, 0.14, 0.05, 1.25, -0.72, C_FRAME), bx(0.1, 2.5, 0.14, 0.05, 1.25, 0.72, C_FRAME),
    bx(0.1, 0.16, 1.58, 0.05, 2.42, 0, C_FRAME),
    bx(0.04, 2.3, 1.3, 0.02, 1.15, 0, C_PAINT),                       // painted door, tinted per instance
    bx(0.03, 0.05, 0.05, 0.05, 1.05, 0.45, [0.75, 0.62, 0.3]),         // handle
    bx(0.7, 0.16, 1.9, 0.35, 0.08, 0, C_CONCRETE),                     // step
    bx(0.75, 0.1, 2.1, 0.375, 2.75, 0, C_CONCRETE),                    // little canopy (chajja)
  ];
  const gate = [bx(0.5, 2.6, 0.5, 0.25, 1.3, -1.9, C_CONCRETE), bx(0.5, 2.6, 0.5, 0.25, 1.3, 1.9, C_CONCRETE),
    bx(0.06, 0.08, 3.3, 0.2, 2.15, 0, C_PAINT), bx(0.06, 0.08, 3.3, 0.2, 0.15, 0, C_PAINT)];
  for (let i = 0; i < 16; i++) gate.push(bx(0.04, 2.0, 0.04, 0.2, 1.15, -1.6 + i * (3.2 / 15), C_PAINT));
  return [balcony, ac, door, gate].map((parts) => mergeGeometries(parts));
}
// TRELLIS versions of the facade details (approved models in props/), fitted to the same anchor as the
// box versions: wall face at x = 0, +X out of the wall, centred on z, standing on y = 0.
const DETAIL_MODELS = {
  balcony: { file: 'balcony', width: 2.6, x0: 0, y0: -0.06 },
  ac: { file: 'ac-unit', height: 0.75, x0: 0, y0: -0.12 },
  door: { file: 'door', height: 2.35, x0: -0.03, y0: 0 },
  'door-wood': { file: 'door-wood', height: 2.35, x0: -0.03, y0: 0 },
  'door-carved': { file: 'door-carved', height: 2.7, x0: -0.03, y0: 0 },
  'door-steel': { file: 'door-steel', height: 2.25, x0: -0.03, y0: 0 },
  gate: { file: 'gate', height: 2.6, x0: 0, y0: 0 },
};
function fitDetail(geo, spec) {
  geo.rotateY(Math.PI / 2);                     // TRELLIS front (+Z) -> out of the wall (+X)
  geo.computeBoundingBox();
  let b = geo.boundingBox;
  const k = spec.height ? spec.height / (b.max.y - b.min.y) : spec.width / (b.max.z - b.min.z);
  geo.scale(k, k, k);
  geo.computeBoundingBox();
  b = geo.boundingBox;
  geo.translate(spec.x0 - b.min.x, spec.y0 - b.min.y, -(b.min.z + b.max.z) / 2);
  geo.computeVertexNormals();
  return geo;
}
const WHITE = new THREE.Color(1, 1, 1);
// door styles: [model, weight] for ordinary buildings; old stone buildings prefer the carved door
const DOOR_MIX = [['door-wood', 5], ['door-steel', 2], ['door', 2], ['door-carved', 1]];
const STONE_FAMILY = 1;   // index of "stone" in the facade atlas families
function pickDoor(it, ready) {
  if (it[4] === STONE_FAMILY && ready.has('door-carved')) return 'door-carved';
  const opts = DOOR_MIX.filter(([n]) => ready.has(n));
  if (!opts.length) return null;
  let r = (Math.abs(Math.sin(it[0] * 12.9898 + it[1] * 78.233) * 43758.5453) % 1) * opts.reduce((a, [, w]) => a + w, 0);
  for (const [n, w] of opts) if ((r -= w) < 0) return n;
  return opts[0][0];
}
// TRELLIS details are heavy (1-3k triangles, thousands per district): use them near the camera
// focus only, the box versions further out where the difference doesn't show
export const DETAIL_NEAR = 150;
const DOOR_PAINT = [0x5a3a22, 0x2f5a46, 0x2b4a73, 0x6b2a24, 0x3b3b3b, 0x7a6a4a].map((c) => new THREE.Color(c));
const GATE_PAINT = [0x1e1e20, 0x2f4a3a, 0x3a3f4a, 0x5b4630].map((c) => new THREE.Color(c));

// Real-world size of each TRELLIS prop: the model is scaled so this dimension matches (metres).
const PROP_SPECS = {
  'chai-stall': { height: 1.35, turn: Math.PI / 2 }, charpai: { length: 1.9 }, 'dish-antenna': { height: 1.3 },
  'food-cart': { height: 1.7 }, 'pmt-transformer': { height: 9.0 }, 'plastic-chair': { height: 0.82, turn: Math.PI / 2 }, 'plastic-table': { height: 0.72 },
  'tomb-panel': { height: 1.1 }, 'street-light': { height: 9.0 },
};

/** Load a TRELLIS GLB (meshopt / quantized) as one float geometry + one material. */
function loadPropModel(loader, url, onDone) {
  loader.load(url, (g) => {
    const meshes = [];
    g.scene.updateMatrixWorld(true);
    g.scene.traverse((o) => { if (o.isMesh) meshes.push(o); });
    if (!meshes.length) return;
    const geos = meshes.map((m) => {
      const gg = m.geometry.clone();
      for (const k of Object.keys(gg.attributes)) {
        if (!['position', 'normal', 'uv'].includes(k)) { gg.deleteAttribute(k); continue; }
        const a = gg.attributes[k];
        if (!(a.array instanceof Float32Array) || a.isInterleavedBufferAttribute) {
          const f = new Float32Array(a.count * a.itemSize);
          for (let i = 0; i < a.count; i++) for (let c = 0; c < a.itemSize; c++) f[i * a.itemSize + c] = a.getComponent(i, c);
          gg.setAttribute(k, new THREE.BufferAttribute(f, a.itemSize));
        }
      }
      gg.applyMatrix4(m.matrixWorld);
      return gg.index ? gg.toNonIndexed() : gg;
    });
    const mat = meshes[0].material.clone();
    mat.side = THREE.FrontSide;
    mat.metalness = Math.min(mat.metalness, 0.2);
    mat.metalnessMap = null;   // TRELLIS metal maps are noisy
    mat.roughnessMap = null;
    mat.roughness = 0.7;
    onDone(mergeGeometries(geos), mat);
  }, undefined, () => onDone(null, null));
}

/** Stand a prop on y = 0, centred, scaled to its real height or length. */
function normalizeProp(geo, spec) {
  // TRELLIS models face +Z; placements point +X at what the prop should face (e.g. the road)
  if (spec.turn) geo.rotateY(spec.turn);
  geo.computeBoundingBox();
  const b = geo.boundingBox, c = new THREE.Vector3();
  b.getCenter(c);
  geo.translate(-c.x, -b.min.y, -c.z);
  const h = b.max.y - b.min.y, l = Math.max(b.max.x - b.min.x, b.max.z - b.min.z);
  const k = spec.height ? spec.height / h : spec.length / l;
  geo.scale(k, k, k);
  geo.computeVertexNormals();
  return geo;
}

/** Move a loaded prop so it stands on y = 0, centred, with unit radius and unit height. */
function normalizeUnit(geo) {
  geo.computeBoundingBox();
  const b = geo.boundingBox;
  const c = new THREE.Vector3();
  b.getCenter(c);
  geo.translate(-c.x, -b.min.y, -c.z);
  const r = Math.max(b.max.x - b.min.x, b.max.z - b.min.z) / 2;
  geo.scale(1 / r, 1 / (b.max.y - b.min.y), 1 / r);
  return geo;
}

export class InstanceLayer {
  constructor(scene, base, chunkSize, propKinds = []) {
    this.scene = scene;
    this.base = base;
    this.propKinds = propKinds;
    this.chunkSize = chunkSize;
    this.data = new Map(); // chunk key -> { x, z, inst }
    this.dirty = false;
    const tl = new THREE.TextureLoader();
    const leaves = tl.load(`${base}/textures/leaves.png`);
    leaves.colorSpace = THREE.SRGBColorSpace;
    leaves.wrapS = leaves.wrapT = THREE.RepeatWrapping;
    const frond = tl.load(`${base}/textures/frond.png`);
    frond.colorSpace = THREE.SRGBColorSpace;

    const bark = new THREE.MeshStandardMaterial({ color: 0x5a4632, roughness: 1 });
    const leaf = new THREE.MeshStandardMaterial({ map: leaves, roughness: 0.9 });
    const palmLeaf = new THREE.MeshStandardMaterial({ map: frond, alphaTest: 0.4, side: THREE.DoubleSide, roughness: 0.8 });
    const palmBark = new THREE.MeshStandardMaterial({ color: 0x7a6650, roughness: 1 });
    this.materials = [bark, leaf, palmLeaf, palmBark];

    const tree = treeGeometries();
    const palm = palmGeometries();
    this.parts = {
      treeTrunk: this._mesh(tree.trunk, bark, true),
      treeCanopy: this._mesh(tree.canopy, leaf, true),
      palmTrunk: this._mesh(palm.trunk, palmBark, true),
      palmFronds: this._mesh(palm.fronds, palmLeaf, true),
    };

    const metal = new THREE.MeshStandardMaterial({ color: 0x7c8084, roughness: 0.45, metalness: 0.6 });
    this.lampMat = new THREE.MeshStandardMaterial({ color: 0xf2efe6, emissive: 0xffc27a, emissiveIntensity: 0, roughness: 0.4 });
    const tankMat = new THREE.MeshStandardMaterial({ roughness: 0.55 });
    const lg = lightGeometries();
    this.parts.pole = this._mesh(lg.pole, metal, true);
    this.parts.head = this._mesh(lg.head, this.lampMat, false);
    const tank = new THREE.CylinderGeometry(1, 1, 1, 9);
    tank.translate(0, 0.5, 0);
    this.parts.tank = this._mesh(tank, tankMat, true);
    const pool = new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2);
    this.poolMat = new THREE.MeshBasicMaterial({ map: poolTexture(), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4 });
    this.parts.pool = this._mesh(pool, this.poolMat, false);
    this.parts.pool.receiveShadow = false;
    this.parts.pool.renderOrder = 2;

    const detailMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.7, metalness: 0.05 });
    const [bal, ac, door, gate] = detailGeometries();
    this.parts.balcony = this._mesh(bal, detailMat, true);
    this.parts.ac = this._mesh(ac, detailMat, true);
    this.parts.door = this._mesh(door, detailMat, false);
    this.parts.gate = this._mesh(gate, detailMat, true);
    this.parts.sign = this._signMesh(base);

    // TRELLIS-generated water tank (assets/game/props/water_tank.glb), used for the black tanks
    this.parts.tankModel = this._mesh(new THREE.BufferGeometry(), new THREE.MeshStandardMaterial(), true);
    const gl = new GLTFLoader();
    gl.setMeshoptDecoder(MeshoptDecoder);
    gl.load(`${base}/props/water_tank.glb`, (g) => {
      const meshes = [];
      g.scene.updateMatrixWorld(true);
      g.scene.traverse((o) => { if (o.isMesh) meshes.push(o); });
      if (!meshes.length) return;
      const geos = meshes.map((m) => {
        const gg = m.geometry.clone();
        for (const k of Object.keys(gg.attributes)) {
          if (!['position', 'normal', 'uv'].includes(k)) { gg.deleteAttribute(k); continue; }
          // gltfpack quantizes to int16/uint16: expand to float before transforming
          const a = gg.attributes[k];
          if (!(a.array instanceof Float32Array) || a.isInterleavedBufferAttribute) {
            const f = new Float32Array(a.count * a.itemSize);
            for (let i = 0; i < a.count; i++) for (let c = 0; c < a.itemSize; c++) f[i * a.itemSize + c] = a.getComponent(i, c);
            gg.setAttribute(k, new THREE.BufferAttribute(f, a.itemSize));
          }
        }
        gg.applyMatrix4(m.matrixWorld);
        return gg.index ? gg.toNonIndexed() : gg;
      });
      const geo = normalizeUnit(mergeGeometries(geos));
      const mat = meshes[0].material.clone();
      mat.side = THREE.FrontSide;
      // TRELLIS bakes noisy metal/roughness maps; a water tank is matte plastic
      mat.metalness = 0.0;
      mat.metalnessMap = null;
      mat.roughnessMap = null;
      mat.roughness = 0.62;
      this.parts.tankModel.geometry = geo;
      this.parts.tankModel.material = mat;
      this.dirty = true;
      this.hasTankModel = true;
    }, undefined, () => {});
    // TRELLIS props: one instanced pool per kind, filled once its model exists
    this.propLoader = gl;
    this.props = {};
    for (const name of [...propKinds, 'street-light']) {
      this.props[name] = { mesh: name === 'street-light' ? null : this._mesh(new THREE.BufferGeometry(), new THREE.MeshStandardMaterial(), true), ready: false, tried: 0 };
    }
    this.details = Object.fromEntries(Object.keys(DETAIL_MODELS).map((k) => [k, { ready: false }]));
    this.loadProps();
    this._propTimer = setInterval(() => this.loadProps(), 60000); // pick up props as the TRELLIS queue finishes them
    this.setNight(0);
  }

  loadProps() {
    this.loadDetails();
    for (const [name, p] of Object.entries(this.props)) {
      if (p.ready || p.loading) continue;
      p.loading = true;
      loadPropModel(this.propLoader, `${this.base}/props/${name}.glb?v=${Date.now()}`, (geo, mat) => {
        p.loading = false;
        if (!geo) return;
        geo = normalizeProp(geo, PROP_SPECS[name] ?? { height: 1 });
        if (name === 'street-light') {
          this.parts.pole.geometry = geo;
          this.parts.pole.material = mat;
          this.parts.head.visible = false;
        } else {
          p.mesh.geometry = geo;
          p.mesh.material = mat;
        }
        p.ready = true;
        this.dirty = true;
        console.info(`[props] ${name} loaded (${geo.attributes.position.count / 3} tris)`);
      });
    }
  }

  loadDetails() {
    for (const [part, d] of Object.entries(this.details)) {
      if (d.ready || d.loading) continue;
      d.loading = true;
      const spec = DETAIL_MODELS[part];
      loadPropModel(this.propLoader, `${this.base}/props/${spec.file}.glb?v=${Date.now()}`, (geo, mat) => {
        d.loading = false;
        if (!geo) return;
        d.mesh = this._mesh(fitDetail(geo, spec), mat, (this.parts[part] ?? this.parts.door).castShadow);
        d.ready = true;
        this.dirty = true;
        console.info(`[props] ${spec.file} replaces ${part} boxes within ${DETAIL_NEAR} m (${geo.attributes.position.count / 3} tris)`);
      });
    }
  }

  readyProps() {
    return Object.entries(this.props).filter(([, p]) => p.ready).map(([n]) => n);
  }

  /** Shop signboards: one instanced plane, each instance picks its sign from the atlas (4 x 16 cells). */
  _signMesh(base) {
    const tex = new THREE.TextureLoader().load(`${base}/textures/signs.jpg`);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = 8;
    const geo = new THREE.PlaneGeometry(1, 1);
    geo.rotateY(Math.PI / 2); // faces +X = out of the wall, text reads left to right from the street
    const mat = new THREE.MeshStandardMaterial({ map: tex, emissiveMap: tex, emissive: 0xffffff, emissiveIntensity: 0, roughness: 0.55 });
    mat.onBeforeCompile = (s) => {
      s.vertexShader = s.vertexShader
        .replace('#include <common>', '#include <common>\nattribute vec2 aCell;')
        .replace('#include <uv_vertex>', `#include <uv_vertex>
          #ifdef USE_MAP
          vMapUv = (vMapUv + aCell) / vec2(4.0, 16.0);
          #endif
          #ifdef USE_EMISSIVEMAP
          vEmissiveMapUv = (vEmissiveMapUv + aCell) / vec2(4.0, 16.0);
          #endif`);
    };
    this.signMat = mat;
    const m = this._mesh(geo, mat, false);
    geo.setAttribute('aCell', new THREE.InstancedBufferAttribute(new Float32Array(2), 2));
    return m;
  }

  setNight(n) {
    this.night = n;
    if (this.signMat) this.signMat.emissiveIntensity = n * 0.9; // lit signboards after dark
    this.lampMat.emissiveIntensity = n * 8;
    this.parts.pool.visible = n > 0;
  }

  _mesh(geo, mat, shadow) {
    const m = new THREE.InstancedMesh(geo, mat, 1);
    m.count = 0;
    m.castShadow = shadow;
    m.receiveShadow = true;
    m.frustumCulled = false;
    this.scene.add(m);
    return m;
  }

  add(key, entry, inst) {
    this.data.set(key, { x: entry.x, z: entry.z, inst });
    this.dirty = true;
  }

  remove(key) {
    if (this.data.delete(key)) this.dirty = true;
  }

  /** Rebuild every pool; origin = floating origin (grid metres), focus/radius limit what is drawn. */
  rebuild(origin, focus, radius, detailRadius = 700) {
    this.dirty = false;
    const cs = this.chunkSize;
    const trees = [], palms = [], lights = [], tanks = [];
    const dets = [[], [], [], [], []]; // balcony, ac, door, gate, sign
    const props = this.propKinds.map(() => []);
    for (const { x, z, inst } of this.data.values()) {
      const ox = x * cs - origin.x, oz = z * cs - origin.y;
      const dist = Math.hypot(ox + cs / 2 - focus.x, oz + cs / 2 - focus.z);
      if (dist > radius) continue;
      if (dist < detailRadius + cs) {
        for (const d of inst.details || []) dets[d[4]]?.push([d[0] + ox, d[1] + oz, d[2], d[3], d[5], d[6]]);
        for (const d of inst.props || []) props[d[4]]?.push([d[0] + ox, d[1] + oz, d[2], d[3]]);
      }
      for (const t of inst.trees) (t[3] === 1 ? palms : trees).push([t[0] + ox, t[1] + oz, t[2], t[4]]);
      for (const l of inst.lights || []) lights.push([l[0] + ox, l[1] + oz, l[2]]);
      for (const k of inst.tanks || []) tanks.push([k[0] + ox, k[1] + oz, k[2], k[3], k[4], k[5]]);
    }
    const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), s = new THREE.Vector3(), p = new THREE.Vector3();
    const up = new THREE.Vector3(0, 1, 0);
    const col = new THREE.Color();
    const fill = (meshes, list, setter) => {
      for (const mesh of meshes) {
        if (mesh.instanceMatrix.count < list.length) {
          mesh.instanceMatrix = new THREE.InstancedBufferAttribute(new Float32Array(Math.ceil(list.length * 1.3) * 16), 16);
          mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
          mesh.instanceColor = null;
        }
        mesh.count = list.length;
      }
      list.forEach((it, i) => {
        setter(it, i);
        for (const mesh of meshes) mesh.setMatrixAt(i, m4);
      });
      for (const mesh of meshes) mesh.instanceMatrix.needsUpdate = true;
    };
    const setColor = (mesh, i, c) => {
      if (!mesh.instanceColor || mesh.instanceColor.count < mesh.instanceMatrix.count) {
        mesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(mesh.instanceMatrix.count * 3), 3);
      }
      mesh.setColorAt(i, c);
    };
    const { treeTrunk, treeCanopy, palmTrunk, palmFronds } = this.parts;
    fill([treeTrunk, treeCanopy], trees, ([x, z, h, seed], i) => {
      q.setFromAxisAngle(up, seed * 6.283);
      const w = h * (1.15 + (seed * 7.3 % 1) * 0.45);
      m4.compose(p.set(x, 0, z), q, s.set(w, h, w));
      const g = 0.95 + (seed * 13.7 % 1) * 0.4;
      const dry = (seed * 29.3) % 1; // some trees dustier / yellower, as in Karachi
      setColor(treeCanopy, i, col.setRGB(g * (1.0 + dry * 0.25), g, g * (0.9 - dry * 0.2)));
    });
    fill([palmTrunk, palmFronds], palms, ([x, z, h, seed], i) => {
      q.setFromAxisAngle(up, seed * 6.283);
      m4.compose(p.set(x, 0, z), q, s.set(h, h, h));
      const g = 0.8 + (seed * 11.1 % 1) * 0.3;
      setColor(palmFronds, i, col.setRGB(0.85 * g, 0.95 * g, 0.7 * g));
    });
    const { pole, head, tank, pool } = this.parts;
    fill([pole, head], lights, ([x, z, yaw]) => {
      q.setFromAxisAngle(up, yaw);
      m4.compose(p.set(x, 0, z), q, s.set(1, 1, 1));
    });
    fill([pool], lights, ([x, z, yaw]) => {
      q.identity();
      m4.compose(p.set(x + Math.cos(yaw) * 2.2, 0.2, z - Math.sin(yaw) * 2.2), q, s.set(20, 1, 20));
    });
    // black tanks use the TRELLIS model once it has loaded, the rest stay simple cylinders
    const model = this.hasTankModel ? tanks.filter((t) => t[5] === 0) : [];
    const plain = this.hasTankModel ? tanks.filter((t) => t[5] !== 0) : tanks;
    fill([tank], plain, ([x, z, y, r, h, c], i) => {
      q.identity();
      m4.compose(p.set(x, y, z), q, s.set(r, h, r));
      setColor(tank, i, TANK_COLORS[c] ?? TANK_COLORS[0]);
    });
    fill([this.parts.tankModel], model, ([x, z, y, r, h], i) => {
      q.setFromAxisAngle(up, (x * 7.13 + z * 3.7) % 6.283);
      m4.compose(p.set(x, y, z), q, s.set(r, h, r));
    });
    const { balcony, ac, door, gate } = this.parts;
    const yawQ = (yaw) => q.setFromAxisAngle(up, yaw);
    const place = ([x, z, y, yaw]) => { yawQ(yaw); m4.compose(p.set(x, y, z), q, s.set(1, 1, 1)); };
    // split each detail list: TRELLIS model near the focus (once approved), boxes beyond
    const near2 = DETAIL_NEAR * DETAIL_NEAR;
    const split = (part, list) => {
      const d = this.details[part];
      if (!d.ready) return [[], list];
      const n = [], f = [];
      for (const it of list) ((it[0] - focus.x) ** 2 + (it[1] - focus.z) ** 2 < near2 ? n : f).push(it);
      fill([d.mesh], n, place);
      return [n, f];
    };
    fill([balcony], split('balcony', dets[0])[1], place);
    fill([ac], split('ac', dets[1])[1], place);
    // doors near the focus: one TRELLIS style per doorway (all that are approved), boxes beyond
    const readyDoors = new Set(Object.keys(this.details).filter((k) => k.startsWith('door') && this.details[k].ready));
    const doorNear = Object.fromEntries([...readyDoors].map((k) => [k, []]));
    const doorFar = [];
    for (const it of dets[2]) {
      const style = (it[0] - focus.x) ** 2 + (it[1] - focus.z) ** 2 < near2 ? pickDoor(it, readyDoors) : null;
      (style ? doorNear[style] : doorFar).push(it);
    }
    for (const [k, list] of Object.entries(doorNear)) fill([this.details[k].mesh], list, place);
    for (const k of Object.keys(this.details)) if (k.startsWith('door') && !readyDoors.has(k) && this.details[k].mesh) this.details[k].mesh.count = 0;
    fill([door], doorFar, (it, i) => {
      place(it);
      setColor(door, i, DOOR_PAINT[Math.abs(Math.floor(it[0] * 3 + it[1] * 7)) % DOOR_PAINT.length]);
    });
    fill([gate], split('gate', dets[3])[1], (it, i) => {
      place(it);
      setColor(gate, i, GATE_PAINT[Math.abs(Math.floor(it[0] * 5 + it[1] * 3)) % GATE_PAINT.length]);
    });
    // signboards: size per instance (width w, 4:1), atlas cell per instance
    {
      const sign = this.parts.sign, list = dets[4];
      fill([sign], list, ([x, z, y, yaw, , w]) => { yawQ(yaw); m4.compose(p.set(x, y, z), q, s.set(1, w / 4, w)); });
      let cell = sign.geometry.getAttribute('aCell');
      if (cell.count < sign.instanceMatrix.count) {
        cell = new THREE.InstancedBufferAttribute(new Float32Array(sign.instanceMatrix.count * 2), 2);
        sign.geometry.setAttribute('aCell', cell);
      }
      list.forEach((it, i) => { const k = it[4] | 0; cell.setXY(i, k % 4, 15 - Math.floor(k / 4)); });
      cell.needsUpdate = true;
    }
    this.propKinds.forEach((name, i) => {
      const pr = this.props[name];
      if (!pr?.ready) { if (pr?.mesh) pr.mesh.count = 0; return; }
      fill([pr.mesh], props[i], ([x, z, y, yaw]) => { yawQ(yaw); m4.compose(p.set(x, y, z), q, s.set(1, 1, 1)); });
    });
    for (const m of [treeCanopy, palmFronds, tank, door, gate]) if (m.instanceColor) m.instanceColor.needsUpdate = true;
    return { trees: trees.length, palms: palms.length, lights: lights.length, details: dets.reduce((a, l) => a + l.length, 0),
      props: props.reduce((a, l) => a + l.length, 0) };
  }
}
