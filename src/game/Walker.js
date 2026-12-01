import * as THREE from 'three';
import { computeBoundsTree, acceleratedRaycast } from 'three-mesh-bvh';
import { Character } from './Character.js';

THREE.BufferGeometry.prototype.computeBoundsTree = computeBoundsTree;
THREE.Mesh.prototype.raycast = acceleratedRaycast;

const WALLS = new Set(['facade', 'roof', 'trim', 'setpiece']);
const NO_GROUND = new Set(['water', 'surf', 'wire']);
const RADIUS = 0.35, STEP = 0.45, WALK = 1.6, RUN = 5.2;

/**
 * Third-person street walking. WASD / arrows move relative to the camera, Shift runs,
 * drag to look around, scroll to zoom, Esc leaves. Collides with buildings, steps onto pavements.
 */
export class Walker {
  constructor({ scene, camera, dom, world, onExit }) {
    this.scene = scene;
    this.camera = camera;
    this.dom = dom;
    this.world = world;
    this.onExit = onExit;
    this.character = new Character();
    this.character.visible = false;
    scene.add(this.character);
    this.position = this.character.position;
    this.active = false;
    this.keys = new Set();
    this.camYaw = 0;
    this.camPitch = 0.28;
    this.camDist = 5.5;
    this.ray = new THREE.Raycaster();
    this.ray.firstHitOnly = true;
    this._near = [];
    this._nearAt = new THREE.Vector3(1e9, 0, 0);
    this._bind();
  }

  _bind() {
    let drag = null;
    this._down = (e) => { if (this.active) drag = { x: e.clientX, y: e.clientY }; };
    this._move = (e) => {
      if (!this.active || !drag) return;
      this.camYaw -= (e.clientX - drag.x) * 0.005;
      this.camPitch = THREE.MathUtils.clamp(this.camPitch + (e.clientY - drag.y) * 0.004, -0.2, 1.25);
      drag = { x: e.clientX, y: e.clientY };
    };
    this._up = () => { drag = null; };
    this._wheel = (e) => {
      if (!this.active) return;
      e.preventDefault();
      this.camDist = THREE.MathUtils.clamp(this.camDist * (1 + e.deltaY * 0.001), 2.2, 16);
    };
    this._key = (e) => {
      if (!this.active || e.target.tagName === 'SELECT') return;
      if (e.type === 'keydown') {
        if (e.code === 'Escape') return this.stop();
        this.keys.add(e.code);
      } else this.keys.delete(e.code);
    };
    this.dom.addEventListener('pointerdown', this._down);
    addEventListener('pointermove', this._move);
    addEventListener('pointerup', this._up);
    this.dom.addEventListener('wheel', this._wheel, { passive: false });
    addEventListener('keydown', this._key);
    addEventListener('keyup', this._key);
  }

  start(at, lookFrom) {
    this.active = true;
    this.character.visible = true;
    this.position.set(at.x, 0, at.z);
    this._nearAt.set(1e9, 0, 0);
    this.position.y = this._groundAt(this.position, 50) ?? 0;
    this.camYaw = Math.atan2(lookFrom.x - at.x, lookFrom.z - at.z);
    this.character.rotation.y = this.camYaw + Math.PI;
    this.keys.clear();
  }

  stop() {
    if (!this.active) return;
    this.active = false;
    this.character.visible = false;
    this.keys.clear();
    this.onExit?.();
  }

  /** Building / ground meshes from chunks within ~250 m, with a BVH built on first use. */
  _collidables() {
    if (this._nearAt.distanceTo(this.position) < 60) return this._near;
    this._nearAt.copy(this.position);
    const out = [];
    const p = this.position;
    for (const obj of [...[...this.world.loaded.values()].map((v) => v.obj), ...(this.world.landmarkGroups ?? [])]) {
      obj.traverse((o) => {
        if (!o.isMesh || o.isInstancedMesh) return;
        if (o.userData.kind === 'lod') return; // the far city copies are hidden near you, not solid
        if (!o.geometry.boundingSphere) o.geometry.computeBoundingSphere();
        const c = o.geometry.boundingSphere.center.clone().applyMatrix4(o.matrixWorld);
        if (c.distanceTo(p) - o.geometry.boundingSphere.radius > 250) return;
        const name = [].concat(o.material)[0].name;
        if (NO_GROUND.has(name)) return;
        if (!o.geometry.boundsTree) o.geometry.computeBoundsTree();
        out.push({ mesh: o, wall: WALLS.has(name) });
      });
    }
    this._near = out;
    return out;
  }

  _groundAt(p, from = STEP + 0.2) {
    const list = this._collidables().map((c) => c.mesh);
    this.ray.set(new THREE.Vector3(p.x, p.y + from, p.z), new THREE.Vector3(0, -1, 0));
    this.ray.far = from + 3;
    const hits = this.ray.intersectObjects(list, false);
    return hits.length ? Math.max(hits[0].point.y, -0.05) : null;
  }

  /** Slide the move vector along walls hit at knee and chest height. */
  _collide(move) {
    const walls = this._collidables().filter((c) => c.wall).map((c) => c.mesh);
    const len = move.length();
    if (len < 1e-5) return move;
    for (const h of [0.55, 1.3]) {
      const dir = move.clone().normalize();
      const origin = new THREE.Vector3(this.position.x, this.position.y + h, this.position.z);
      this.ray.set(origin, dir);
      this.ray.far = len + RADIUS;
      const hit = this.ray.intersectObjects(walls, false)[0];
      if (hit && hit.face) {
        const n = hit.face.normal.clone().transformDirection(hit.object.matrixWorld).setY(0).normalize();
        const into = move.dot(n);
        if (into < 0) move.addScaledVector(n, -into);
        // keep a small gap from the wall
        const gap = hit.distance - RADIUS;
        if (gap < 0) move.addScaledVector(n, -gap);
      }
    }
    return move;
  }

  update(dt) {
    if (!this.active) return;
    const k = this.keys;
    const f = (k.has('KeyW') || k.has('ArrowUp') ? 1 : 0) - (k.has('KeyS') || k.has('ArrowDown') ? 1 : 0);
    const s = (k.has('KeyD') || k.has('ArrowRight') ? 1 : 0) - (k.has('KeyA') || k.has('ArrowLeft') ? 1 : 0);
    const run = k.has('ShiftLeft') || k.has('ShiftRight');
    const fwd = new THREE.Vector3(-Math.sin(this.camYaw), 0, -Math.cos(this.camYaw));
    const right = new THREE.Vector3(Math.cos(this.camYaw), 0, -Math.sin(this.camYaw));
    const want = fwd.multiplyScalar(f).add(right.multiplyScalar(s));
    let speed = 0;
    if (want.lengthSq() > 0) {
      want.normalize();
      speed = run ? RUN : WALK;
      // turn towards the movement direction
      const target = Math.atan2(want.x, want.z);
      let d = target - this.character.rotation.y;
      d = Math.atan2(Math.sin(d), Math.cos(d));
      this.character.rotation.y += d * Math.min(1, dt * 10);
      const move = this._collide(want.multiplyScalar(speed * dt));
      const next = this.position.clone().add(move);
      const g = this._groundAt(next);
      if (g === null || g - this.position.y <= STEP) {
        this.position.copy(next);
        const gy = g ?? 0;
        this.position.y += (gy - this.position.y) * Math.min(1, dt * 14);
      }
    } else {
      const g = this._groundAt(this.position);
      if (g !== null) this.position.y += (g - this.position.y) * Math.min(1, dt * 14);
    }
    this.character.setMotion(speed, dt);
    this._camera();
  }

  _camera() {
    const head = this.position.clone().add(new THREE.Vector3(0, 1.6, 0));
    const dir = new THREE.Vector3(
      Math.sin(this.camYaw) * Math.cos(this.camPitch),
      Math.sin(this.camPitch),
      Math.cos(this.camYaw) * Math.cos(this.camPitch),
    );
    let dist = this.camDist;
    // keep the camera out of walls
    this.ray.set(head, dir);
    this.ray.far = dist;
    const hit = this.ray.intersectObjects(this._collidables().filter((c) => c.wall).map((c) => c.mesh), false)[0];
    if (hit) dist = Math.max(0.6, hit.distance - 0.3);
    this.camera.position.copy(head).addScaledVector(dir, dist);
    this.camera.position.y = Math.max(this.camera.position.y, this.position.y + 0.4);
    this.camera.lookAt(head.x, head.y - 0.15, head.z);
  }

  /** Floating-origin shift. */
  shift(dx, dz) {
    this.position.x -= dx;
    this.position.z -= dz;
    this._nearAt.set(1e9, 0, 0);
  }
}
