import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';

/**
 * Streams world chunks (400 m, full detail), base tiles (1600 m: water, far roads) and the
 * low-detail city (1600 m `lod` tiles) around a focus point, the way open-world games do:
 *  - the cheap low-detail tiles load first and cover the whole map;
 *  - full-detail chunks load only near the focus, the ones in front of the camera first;
 *  - each chunk's low-detail copy is hidden while its full detail is on screen (onLoaded/onUnloaded).
 *
 * World coordinates are national-grid metres (x = east, z = south), which reach
 * ~1,000 km across Pakistan. GPUs only have float32, so we keep a floating origin:
 * `origin` is the absolute grid position that maps to scene (0, 0, 0), and every
 * loaded piece is placed at (absolute - origin). Call `rebase()` to move it.
 */
export class WorldStreamer {
  constructor(scene, manifest, baseUrl, opts = {}) {
    this.scene = scene;
    this.m = manifest;
    this.base = baseUrl;
    this.chunkRadius = opts.chunkRadius ?? 1400;
    this.tileRadius = opts.tileRadius ?? 14000;
    this.maxParallel = opts.maxParallel ?? 6;
    this.origin = new THREE.Vector2(0, 0);
    this.root = new THREE.Group();
    scene.add(this.root);
    this.loader = new GLTFLoader();
    this.loader.setMeshoptDecoder(MeshoptDecoder); // set pieces are meshopt-compressed
    this.setpieces = manifest.setpieces ?? [];
    // landmarks (Mazar-e-Quaid, ...): loaded once, visible from anywhere, like a skyline
    this.landmarkGroups = [];
    for (const sp of this.setpieces) if (sp.landmark) this._loadLandmark(sp);
    this.loaded = new Map(); // key -> { obj, entry, kind }
    this.pending = new Set();
    this.queue = [];
    this.inflight = 0;
    this.onMaterial = opts.onMaterial ?? (() => {});
    this.onLoaded = opts.onLoaded ?? (() => {});
    this.onUnloaded = opts.onUnloaded ?? (() => {});
    this.chunkSize = manifest.grid.chunkSize;
    this.tileSize = manifest.grid.tileSize;
    this.chunkIndex = new Map(manifest.chunks.map((c) => [`c${c.x}_${c.z}`, c]));
    this.tiles = manifest.tiles;
    this.lods = manifest.lods ?? [];
    this.lodRadius = opts.lodRadius ?? 40000;
  }

  /** Move the floating origin to absolute grid position (x, z). */
  rebase(x, z) {
    this.origin.set(x, z);
    for (const { obj, entry, kind } of this.loaded.values()) this._place(obj, entry, kind);
    for (const g of this.landmarkGroups) g.position.set(g.userData.lm.x - x, g.userData.lm.y, g.userData.lm.z - z);
  }

  _loadLandmark(sp) {
    const lm = sp.landmark;
    this.loader.load(`${this.base}/${sp.file}`, (g) => {
      const grp = new THREE.Group();
      grp.name = `landmark:${sp.id}`;
      grp.userData.lm = lm;
      grp.position.set(lm.x - this.origin.x, lm.y, lm.z - this.origin.y);
      grp.rotation.y = lm.yaw;
      grp.scale.setScalar(lm.scale);
      g.scene.position.set(-lm.anchor[0], -lm.anchor[1], -lm.anchor[2]);
      g.scene.traverse((o) => {
        if (!o.isMesh) return;
        o.castShadow = true;
        o.receiveShadow = true;
        o.userData.kind = 'setpiece';
        for (const m of [].concat(o.material)) { m.name = 'setpiece'; m.metalness = 0; m.roughness = 0.8; }
      });
      grp.add(g.scene);
      this.root.add(grp);
      this.landmarkGroups.push(grp);
    }, undefined, (err) => console.warn('landmark failed', sp.file, err));
  }

  _place(obj, entry, kind) {
    const s = kind === 'chunk' ? this.chunkSize : this.tileSize;
    obj.position.set(entry.x * s - this.origin.x, 0, entry.z * s - this.origin.y);
  }

  /** Update what should be loaded given the focus point in scene coordinates. */
  update(focusScene, camera = null) {
    const fx = focusScene.x + this.origin.x;
    const fz = focusScene.z + this.origin.y;
    // view direction (horizontal) and camera position, to load what is on screen first
    let vx = 0, vz = 0, cxa = fx, cza = fz;
    if (camera) {
      cxa = camera.position.x + this.origin.x;
      cza = camera.position.z + this.origin.y;
      vx = fx - cxa; vz = fz - cza;
      const l = Math.hypot(vx, vz);
      if (l > 1) { vx /= l; vz /= l; } else { vx = vz = 0; }
    }
    const behind = (px, pz) => {
      const dx = px - cxa, dz = pz - cza, l = Math.hypot(dx, dz);
      if (l < 1 || (vx === 0 && vz === 0)) return 1;
      return 1 + 1.5 * (1 - (dx * vx + dz * vz) / l) / 2; // 1 straight ahead .. 2.5 behind
    };
    const want = new Map();
    const cs = this.chunkSize;
    const r = Math.ceil(this.chunkRadius / cs);
    const ccx = Math.floor(fx / cs), ccz = Math.floor(fz / cs);
    for (let dx = -r; dx <= r; dx++) {
      for (let dz = -r; dz <= r; dz++) {
        const e = this.chunkIndex.get(`c${ccx + dx}_${ccz + dz}`);
        if (!e) continue;
        const d = Math.hypot((e.x + 0.5) * cs - fx, (e.z + 0.5) * cs - fz);
        if (d <= this.chunkRadius) want.set(`c${e.x}_${e.z}`, { entry: e, kind: 'chunk', d: d * behind((e.x + 0.5) * cs, (e.z + 0.5) * cs) });
      }
    }
    const ts = this.tileSize;
    for (const t of this.tiles) {
      const d = Math.hypot((t.x + 0.5) * ts - fx, (t.z + 0.5) * ts - fz);
      if (d <= this.tileRadius) want.set(`t${t.x}_${t.z}`, { entry: t, kind: 'tile', d: d * 0.25 });
    }
    for (const t of this.lods) {
      const d = Math.hypot((t.x + 0.5) * ts - fx, (t.z + 0.5) * ts - fz);
      if (d <= this.lodRadius) want.set(`l${t.x}_${t.z}`, { entry: t, kind: 'lod', d: -1e6 + d }); // always first
    }
    // unload what is far away (with some hysteresis)
    for (const [key, v] of this.loaded) {
      if (want.has(key)) continue;
      const s = v.kind === 'chunk' ? cs : ts;
      const lim = (v.kind === 'tile' ? this.tileRadius : v.kind === 'lod' ? this.lodRadius : this.chunkRadius) + s * 2;
      const d = Math.hypot((v.entry.x + 0.5) * s - fx, (v.entry.z + 0.5) * s - fz);
      if (d > lim) this._unload(key);
    }
    this.queue = [...want.entries()]
      .filter(([k]) => !this.loaded.has(k) && !this.pending.has(k))
      .sort((a, b) => a[1].d - b[1].d);
    this._pump();
  }

  _pump() {
    while (this.inflight < this.maxParallel && this.queue.length) {
      const [key, { entry, kind }] = this.queue.shift();
      this.pending.add(key);
      this.inflight++;
      const instP = entry.inst ? fetch(`${this.base}/${entry.inst}`).then((r) => r.json()).catch(() => null) : Promise.resolve(null);
      const glbP = entry.file
        ? new Promise((res, rej) => this.loader.load(`${this.base}/${entry.file}`, res, undefined, rej))
        : Promise.resolve({ scene: new THREE.Group() });
      Promise.all([glbP, instP]).then(
        ([gltf, inst]) => {
          this.inflight--;
          this.pending.delete(key);
          const obj = gltf.scene;
          obj.traverse((o) => {
            if (o.isMesh) {
              o.castShadow = kind === 'chunk';
              o.userData.kind = kind;
              o.receiveShadow = true;
              this.onMaterial(o);
            }
          });
          obj.matrixAutoUpdate = true;
          this._place(obj, entry, kind);
          this.root.add(obj);
          this.loaded.set(key, { obj, entry, kind });
          if (inst?.setpieces?.length) this._loadSetpieces(obj, inst.setpieces);
          this.onLoaded(key, entry, inst, kind);
          this._pump();
        },
        (err) => {
          console.warn('chunk failed', entry.file, err);
          this.inflight--;
          this.pending.delete(key);
          this._pump();
        },
      );
    }
  }

  /** Hand-placed hero models standing in this chunk (world/setpieces.json), children of the chunk. */
  _loadSetpieces(obj, list) {
    for (const [x, z, y, yaw, s, ax, ay, az, idx] of list) {
      const sp = this.setpieces[idx];
      if (!sp) continue;
      this.loader.load(`${this.base}/${sp.file}`, (g) => {
        if (!obj.parent) return; // chunk unloaded meanwhile
        const grp = new THREE.Group();
        grp.name = `setpiece:${sp.id}`;
        grp.position.set(x, y, z);
        grp.rotation.y = yaw;
        grp.scale.setScalar(s);
        g.scene.position.set(-ax, -ay, -az);
        g.scene.traverse((o) => {
          if (!o.isMesh) return;
          o.castShadow = true;
          o.receiveShadow = true;
          o.userData.kind = 'setpiece';
          for (const m of [].concat(o.material)) { m.name = 'setpiece'; m.metalness = 0; m.roughness = 0.85; }
        });
        grp.add(g.scene);
        obj.add(grp);
      }, undefined, (err) => console.warn('set piece failed', sp.file, err));
    }
  }

  _unload(key) {
    const v = this.loaded.get(key);
    if (!v) return;
    this.root.remove(v.obj);
    v.obj.traverse((o) => {
      if (o.isMesh) {
        o.geometry.dispose();
        for (const m of [].concat(o.material)) {
          if (m.userData.shared) continue; // owned by the viewer, reused by other chunks
          if (m.map) m.map.dispose();
          m.dispose();
        }
      }
    });
    this.loaded.delete(key);
    this.onUnloaded(key, v.entry, v.kind);
  }

  stats() {
    let chunks = 0, tiles = 0, lods = 0, tris = 0;
    for (const v of this.loaded.values()) {
      if (v.kind === 'tile') tiles++;
      else if (v.kind === 'lod') lods++;
      else chunks++;
      tris += v.entry.tris || 0;
    }
    return { chunks, tiles, lods, tris, queued: this.queue.length + this.inflight };
  }
}
