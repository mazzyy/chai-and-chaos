import * as THREE from 'three';
import { MapControls } from 'three/examples/jsm/controls/MapControls.js';
import { Sky } from 'three/examples/jsm/objects/Sky.js';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { GTAOPass } from 'three/examples/jsm/postprocessing/GTAOPass.js';
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';
import { ShaderPass } from 'three/examples/jsm/postprocessing/ShaderPass.js';
import { WorldStreamer } from './world/WorldStreamer.js';
import { LodLayer } from './world/lod.js';
import { createMaterials } from './world/materials.js';
import { InstanceLayer } from './world/instances.js';
import { Walker } from './game/Walker.js';

const BASE = '';
const WORLD_URL = `${BASE}/world`;
const canvas = document.getElementById('view');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.info.autoReset = false;

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(50, window.innerWidth / window.innerHeight, 0.5, 60000);
const controls = new MapControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.maxPolarAngle = Math.PI * 0.495;
controls.minDistance = 3;
controls.maxDistance = 16000;

let instDirty = true;
const shared = {
  uNight: { value: 0 }, uTime: { value: 0 }, uOrigin: { value: new THREE.Vector2() },
  // underpass trenches near the focus (ground plane opens over them)
  uTrench: { value: Array.from({ length: 48 }, () => new THREE.Vector4()) },
  uTrenchR: { value: new Array(48).fill(0) }, uTrenchN: { value: 0 },
};

// -------------------------------------------------------------- sky + sun
const sky = new Sky();
sky.scale.setScalar(45000);
scene.add(sky);
const skyU = sky.material.uniforms;
const envScene = new THREE.Scene();
const envSky = new Sky();
envSky.scale.setScalar(1000);
envScene.add(envSky);
const pmrem = new THREE.PMREMGenerator(renderer);
let envRT = null;

const hemi = new THREE.HemisphereLight(0xcfe0ff, 0xb39a74, 0.35);
const sun = new THREE.DirectionalLight(0xffe2b8, 3.2);
sun.castShadow = true;
sun.shadow.mapSize.set(4096, 4096);
sun.shadow.bias = -0.0004;
sun.shadow.normalBias = 0.6;
scene.add(hemi, sun, sun.target);
const sunDir = new THREE.Vector3();

// azimuth: degrees clockwise from north; elevation: degrees above horizon
const TIMES = {
  golden: { label: 'Golden hour', az: 248, el: 28, sun: 4.2, sunColor: 0xffd7a6, hemi: 0.22, env: 0.5, exposure: 0.72,
    turbidity: 5, rayleigh: 1.4, mie: 0.006, fog: 0xcbb699, fogDensity: 0.00011, night: 0 },
  noon: { label: 'Noon', az: 170, el: 66, sun: 4.4, sunColor: 0xfff3e0, hemi: 0.3, env: 0.6, exposure: 0.66,
    turbidity: 4, rayleigh: 1.0, mie: 0.004, fog: 0xcfd2cc, fogDensity: 0.0001, night: 0 },
  night: { label: 'Night', az: 120, el: 30, sun: 0.35, sunColor: 0x8ea8ff, hemi: 0.12, env: 0.1, exposure: 1.1,
    turbidity: 2, rayleigh: 0.2, mie: 0.002, fog: 0x0c1220, fogDensity: 0.0006, night: 1, skyEl: -6 },
};
const ORDER = ['golden', 'noon', 'night'];
let timeKey = 'golden';

function applyTime() {
  const t = TIMES[timeKey];
  const az = THREE.MathUtils.degToRad(t.az), el = THREE.MathUtils.degToRad(t.el);
  sunDir.set(Math.sin(az) * Math.cos(el), Math.sin(el), -Math.cos(az) * Math.cos(el));
  const skyEl = THREE.MathUtils.degToRad(t.skyEl ?? t.el);
  const skyDir = new THREE.Vector3(Math.sin(az) * Math.cos(skyEl), Math.sin(skyEl), -Math.cos(az) * Math.cos(skyEl));
  for (const u of [skyU, envSky.material.uniforms]) {
    u.turbidity.value = t.turbidity;
    u.rayleigh.value = t.rayleigh;
    u.mieCoefficient.value = t.mie;
    u.mieDirectionalG.value = 0.82;
    u.sunPosition.value.copy(skyDir);
  }
  sun.color.set(t.sunColor);
  sun.intensity = t.sun;
  hemi.intensity = t.hemi;
  renderer.toneMappingExposure = t.exposure;
  scene.fog = new THREE.FogExp2(t.fog, t.fogDensity);
  if (envRT) envRT.dispose();
  envRT = pmrem.fromScene(envScene, 0, 0.1, 2000);
  scene.environment = envRT.texture;
  scene.environmentIntensity = t.env;
  shared.uNight.value = t.night;
  if (instances) instances.setNight(t.night);
  bloom.enabled = t.night > 0;
  sky.visible = t.night === 0;
  scene.background = t.night ? new THREE.Color(0x070b16) : null;
  const next = ORDER[(ORDER.indexOf(timeKey) + 1) % ORDER.length];
  document.getElementById('time').textContent = TIMES[next].label;
}

// ------------------------------------------------------------ post stack
const size = new THREE.Vector2();
renderer.getDrawingBufferSize(size);
const rt = new THREE.WebGLRenderTarget(size.x, size.y, { type: THREE.HalfFloatType, samples: 4 });
const composer = new EffectComposer(renderer, rt);
composer.addPass(new RenderPass(scene, camera));
const gtao = new GTAOPass(scene, camera, size.x, size.y);
gtao.output = GTAOPass.OUTPUT.Default;
gtao.blendIntensity = 0.85;
gtao.updateGtaoMaterial({ radius: 6, distanceExponent: 1.4, thickness: 3, scale: 1.4, samples: 12 });
composer.addPass(gtao);
// the far, low-detail city stays out of ambient occlusion: GTAO redraws the scene with its own
// material (which ignores the low-detail hiding and has no normals to work with)
const lodMeshes = new Set();
{
  const render = gtao.render.bind(gtao);
  gtao.render = (...args) => {
    for (const m of lodMeshes) if (m.parent) m.visible = false; else lodMeshes.delete(m);
    render(...args);
    for (const m of lodMeshes) m.visible = true;
  };
}
const bloom = new UnrealBloomPass(new THREE.Vector2(size.x, size.y), 0.7, 0.5, 0.82);
composer.addPass(bloom);
composer.addPass(new OutputPass());
const grade = new ShaderPass({
  uniforms: { tDiffuse: { value: null }, sat: { value: 1.2 }, warm: { value: 0.025 }, vig: { value: 0.3 } },
  vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
  fragmentShader: `uniform sampler2D tDiffuse; uniform float sat, warm, vig; varying vec2 vUv;
    void main(){
      vec4 c = texture2D(tDiffuse, vUv);
      float l = dot(c.rgb, vec3(0.299, 0.587, 0.114));
      c.rgb = mix(vec3(l), c.rgb, sat);
      c.rgb += vec3(warm, warm * 0.4, -warm * 0.6) * (1.0 - l);
      c.rgb = (c.rgb - 0.5) * 1.08 + 0.5;
      vec2 d = vUv - 0.5;
      c.rgb *= 1.0 - vig * dot(d, d) * 1.6;
      gl_FragColor = c;
    }`,
});
composer.addPass(grade);

// ------------------------------------------------------------------ world
const manifest = await (await fetch(`${WORLD_URL}/manifest.json`)).json();
const mats = await createMaterials(BASE, shared);
let instances = null;
applyTime();

const ground = new THREE.Mesh(new THREE.PlaneGeometry(80000, 80000), mats.groundPlane);
ground.rotation.x = -Math.PI / 2;
ground.position.y = -0.05;
ground.receiveShadow = true;
scene.add(ground);

instances = new InstanceLayer(scene, BASE, manifest.grid.chunkSize, manifest.propKinds ?? []);
instances.setNight(TIMES[timeKey].night);
if (import.meta.env.DEV) window.__world = { scene, camera, controls, instances, world: null };
// ?nolod = the old behaviour (full detail everywhere, no far city), for comparison
const NO_LOD = new URLSearchParams(location.search).has('nolod');
if (NO_LOD) manifest.lods = [];
const lodLayer = manifest.lodGrid && !NO_LOD ? new LodLayer(manifest.lodGrid) : null;
const world = new WorldStreamer(scene, manifest, WORLD_URL, {
  onMaterial(mesh) {
    if (mesh.userData.kind === 'lod' && lodLayer) {
      for (const m of [].concat(mesh.material)) m.dispose();
      mesh.material = lodLayer.material;
      mesh.castShadow = false;
      mesh.receiveShadow = false; // no normals stored: shadow lookups would read every face as shadowed
      lodMeshes.add(mesh);
      return;
    }
    const swap = (m) => mats.byName[m.name] ?? m;
    const old = [].concat(mesh.material);
    mesh.material = Array.isArray(mesh.material) ? mesh.material.map(swap) : swap(mesh.material);
    for (const m of old) if (!m.userData.shared) { if (m.map) m.map.dispose(); m.dispose(); }
    const name = [].concat(mesh.material)[0].name;
    if (['water', 'surf', 'marking', 'asphalt', 'paving', 'grass', 'sand', 'dirt', 'gravel'].includes(name)) mesh.castShadow = false;
    if (name === 'surf') mesh.renderOrder = 1;
  },
  onLoaded(key, entry, inst, kind) {
    if (inst) instances.add(key, entry, inst);
    if (kind === 'chunk') lodLayer?.setDetailed(entry, true);
  },
  onUnloaded(key, entry, kind) {
    instances.remove(key);
    if (kind === 'chunk') lodLayer?.setDetailed(entry, false);
  },
});

if (import.meta.env.DEV) Object.assign(window.__world, { world, lod: lodLayer, renderer });
if (import.meta.env.DEV) window.__world.t0 = performance.now();

// region picker grouped by province / city
const sel = document.getElementById('region');
const groups = new Map();
for (const r of manifest.regions) {
  const label = `${r.provinceName} · ${r.cityName}`;
  if (!groups.has(label)) {
    const og = document.createElement('optgroup');
    og.label = label;
    sel.appendChild(og);
    groups.set(label, og);
  }
  const o = document.createElement('option');
  o.value = r.id;
  o.textContent = r.name;
  groups.get(label).appendChild(o);
}
const oo = document.createElement('option');
oo.value = '__overview';
oo.textContent = 'Whole map (overview)';
sel.prepend(oo);

function setOrigin(x, z) {
  world.rebase(x, z);
  shared.uOrigin.value.set(((x % 800) + 800) % 800, ((z % 800) + 800) % 800);
  instDirty = true;
}

function goTo(id) {
  let cx, cz, dist;
  if (id === '__overview') {
    const full = manifest.regions.filter((r) => r.detail === 'full');
    const b = full.reduce((a, r) => [Math.min(a[0], r.bounds[0]), Math.min(a[1], r.bounds[1]), Math.max(a[2], r.bounds[2]), Math.max(a[3], r.bounds[3])], [Infinity, Infinity, -Infinity, -Infinity]);
    cx = (b[0] + b[2]) / 2; cz = (b[1] + b[3]) / 2; dist = Math.max(b[2] - b[0], b[3] - b[1]) * 0.75;
  } else {
    const r = manifest.regions.find((x) => x.id === id);
    [cx, cz] = r.center;
    dist = Math.max(r.bounds[2] - r.bounds[0], r.bounds[3] - r.bounds[1]) * 0.45;
  }
  setOrigin(cx, cz);
  controls.target.set(0, 0, 0);
  camera.position.set(-dist * 0.35, dist * 0.62, dist * 0.62);
  controls.update();
}
sel.addEventListener('change', () => goTo(sel.value));
const first = manifest.regions.find((r) => r.id === 'karachi-saddar') ?? manifest.regions[0];
sel.value = first.id;
goTo(first.id);

document.getElementById('time').onclick = () => {
  timeKey = ORDER[(ORDER.indexOf(timeKey) + 1) % ORDER.length];
  applyTime();
};
document.getElementById('street').onclick = () => {
  const t = controls.target;
  camera.position.set(t.x - 25, 1.7, t.z + 35);
  controls.update();
};
// Quality presets: resolution, ambient occlusion, shadow resolution, how far trees / details are drawn.
const QUALITY = {
  fast: { label: 'Quality: fast', ratio: 1, ao: false, shadow: 1024, inst: 0.6, detail: 350 },
  balanced: { label: 'Quality: balanced', ratio: 1, ao: true, shadow: 2048, inst: 1, detail: 600 },
  high: { label: 'Quality: high', ratio: Math.min(window.devicePixelRatio, 1.5), ao: true, shadow: 4096, inst: 1.3, detail: 900 },
};
const QORDER = ['fast', 'balanced', 'high'];
let quality = 'balanced';
function applyQuality() {
  const q = QUALITY[quality];
  gtao.enabled = q.ao;
  renderer.setPixelRatio(q.ratio);
  if (sun.shadow.mapSize.x !== q.shadow) {
    sun.shadow.mapSize.set(q.shadow, q.shadow);
    sun.shadow.map?.dispose();
    sun.shadow.map = null;
  }
  onResize();
  instDirty = true;
  document.getElementById('quality').textContent = q.label;
}
document.getElementById('quality').onclick = () => {
  quality = QORDER[(QORDER.indexOf(quality) + 1) % QORDER.length];
  applyQuality();
};

// ------------------------------------------------------------- walk mode
const walkBtn = document.getElementById('walk');
const walker = new Walker({
  scene, camera, dom: renderer.domElement, world,
  onExit() {
    controls.enabled = true;
    const p = walker.position;
    controls.target.set(p.x, 0, p.z);
    camera.position.set(p.x - 60, 70, p.z + 90);
    controls.update();
    walkBtn.textContent = 'Walk';
    instDirty = true;
  },
});
walkBtn.onclick = () => {
  if (walker.active) return walker.stop();
  controls.enabled = false;
  walker.start(controls.target, camera.position);
  walkBtn.textContent = 'Stop walking';
  instDirty = true;
};
if (import.meta.env.DEV) window.__world.walker = walker;

// WASD / arrows move the view target across the map
const keys = new Set();
addEventListener('keydown', (e) => { if (e.target.tagName !== 'SELECT') keys.add(e.code); });
addEventListener('keyup', (e) => keys.delete(e.code));
function moveKeys(dt) {
  if (walker.active) return;
  const f = (keys.has('KeyW') || keys.has('ArrowUp') ? 1 : 0) - (keys.has('KeyS') || keys.has('ArrowDown') ? 1 : 0);
  const s = (keys.has('KeyD') || keys.has('ArrowRight') ? 1 : 0) - (keys.has('KeyA') || keys.has('ArrowLeft') ? 1 : 0);
  if (!f && !s) return;
  const speed = Math.max(12, camera.position.distanceTo(controls.target)) * (keys.has('ShiftLeft') ? 3 : 1);
  const fwd = new THREE.Vector3().subVectors(controls.target, camera.position).setY(0).normalize();
  const right = new THREE.Vector3().crossVectors(fwd, THREE.Object3D.DEFAULT_UP);
  const mv = fwd.multiplyScalar(f).add(right.multiplyScalar(s)).multiplyScalar(speed * dt);
  camera.position.add(mv);
  controls.target.add(mv);
}

// keep the camera near the scene origin (float32 precision across ~1000 km)
function maybeRebase() {
  const t = walker.active ? walker.position : controls.target;
  if (Math.hypot(t.x, t.z) < 3000) return;
  const dx = Math.round(t.x / 200) * 200, dz = Math.round(t.z / 200) * 200;
  setOrigin(world.origin.x + dx, world.origin.y + dz);
  camera.position.x -= dx; camera.position.z -= dz;
  controls.target.x -= dx; controls.target.z -= dz;
  walker.shift(dx, dz);
}

function onResize() {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.getDrawingBufferSize(size);
  composer.setSize(window.innerWidth, window.innerHeight);
  composer.setPixelRatio(renderer.getPixelRatio());
}
addEventListener('resize', onResize);

applyQuality();
const statsEl = document.getElementById('stats');
const clock = new THREE.Clock();
let acc = 0, frames = 0, fps = 0, instInfo = { trees: 0, palms: 0, lights: 0 };
const lastInstFocus = new THREE.Vector3(1e9, 0, 0);
const streamFocus = new THREE.Vector3();
renderer.setAnimationLoop(() => {
  const dt = Math.min(clock.getDelta(), 0.1);
  shared.uTime.value += dt;
  moveKeys(dt);
  if (walker.active) walker.update(dt);
  else controls.update();
  maybeRebase();
  const t = walker.active ? walker.position : controls.target;
  const h = walker.active ? 40 : camera.position.distanceTo(t);
  // depth precision: near/far follow the zoom level
  camera.near = THREE.MathUtils.clamp(h * 0.004, 0.3, 60);
  camera.far = Math.max(30000, h * 8);
  camera.updateProjectionMatrix();
  sky.position.copy(camera.position);
  ground.position.x = t.x; ground.position.z = t.z;
  // shadow box sized to what is on screen
  const ext = walker.active ? 70 : THREE.MathUtils.clamp(h * 1.1, 120, 3500);
  const sc = sun.shadow.camera;
  if (Math.abs(sc.right - ext) > ext * 0.1) {
    sc.left = -ext; sc.right = ext; sc.top = ext; sc.bottom = -ext;
    sc.near = 1; sc.far = ext * 6;
    sc.updateProjectionMatrix();
  }
  sun.position.copy(t).addScaledVector(sunDir, ext * 3);
  sun.target.position.copy(t);
  scene.fog.density = TIMES[timeKey].fogDensity * Math.min(1, Math.max(0.05, 1000 / h));
  frames++;
  acc += dt;
  if (acc > 0.5) {
    fps = Math.round(frames / acc);
    frames = 0; acc = 0;
    const q = QUALITY[quality];
    // full detail only near the focus; the low-detail city covers everything further out
    world.chunkRadius = walker.active ? 1000
      : NO_LOD ? Math.min(9000, Math.max(1200, h * 1.4))
        : h > 7000 ? 0 : Math.min(1600, Math.max(1000, h * 0.9));
    // stream around what the viewer is near: the camera's ground spot, nudged up to 250 m towards the
    // target (looking down a long street puts the target far away, but the buildings beside the camera matter)
    const fp = streamFocus.set(camera.position.x, 0, camera.position.z);
    if (walker.active) fp.copy(t);
    else {
      const dx = t.x - fp.x, dz = t.z - fp.z, d = Math.hypot(dx, dz);
      if (d > 1) fp.x += (dx / d) * Math.min(d, 250), fp.z += (dz / d) * Math.min(d, 250);
    }
    world.update(fp, camera);
    {   // nearest underpass segments -> ground plane holes
      const segs = [];
      for (const tr of manifest.trenches ?? []) {
        for (let i = 0; i + 1 < tr.pts.length; i++) {
          const [x0, z0] = tr.pts[i], [x1, z1] = tr.pts[i + 1];
          const d = Math.hypot((x0 + x1) / 2 - world.origin.x - fp.x, (z0 + z1) / 2 - world.origin.y - fp.z);
          if (d < 2500) segs.push([d, x0 - world.origin.x, z0 - world.origin.y, x1 - world.origin.x, z1 - world.origin.y, tr.r]);
        }
      }
      segs.sort((a, b) => a[0] - b[0]);
      const n = Math.min(48, segs.length);
      for (let i = 0; i < n; i++) { shared.uTrench.value[i].set(segs[i][1], segs[i][2], segs[i][3], segs[i][4]); shared.uTrenchR.value[i] = segs[i][5]; }
      shared.uTrenchN.value = n;
    }
    const instR = (walker.active ? 900 : Math.min(8000, Math.max(1500, h * 1.6))) * q.inst;
    const detR = walker.active ? q.detail * 0.6 : (h < 2500 ? q.detail : 0);
    if (instances.dirty || instDirty || lastInstFocus.distanceTo(fp) > (walker.active ? 60 : Math.min(instR * 0.25, h < 400 ? 60 : Infinity))) {
      instInfo = instances.rebuild(world.origin, fp, instR, detR);
      instDirty = false;
      lastInstFocus.copy(fp);
    }
    const s = world.stats();
    statsEl.textContent =
      `${fps} fps   draws ${renderer.info.render.calls}\n` +
      `chunks ${s.chunks}  far tiles ${s.lods}  base ${s.tiles}  queued ${s.queued}\n` +
      `trees ${(instInfo.trees + instInfo.palms).toLocaleString()}  details ${(instInfo.details ?? 0).toLocaleString()}  props ${(instInfo.props ?? 0).toLocaleString()} (${instances.readyProps().length} models)`;
  }
  renderer.info.reset();
  composer.render();
});
