import * as THREE from 'three';

/**
 * Shared materials for every world chunk. Chunk GLBs only carry material *names*
 * (facade, roof, asphalt, grass, ...) plus vertex-colour tints; this module swaps
 * each name for one shared PBR material with CC0 textures, so ~1500 chunks cost a
 * handful of GPU materials.
 */

const NOISE_GLSL = /* glsl */ `
float wHash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float wNoise(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  return mix(mix(wHash(i), wHash(i + vec2(1, 0)), f.x), mix(wHash(i + vec2(0, 1)), wHash(i + vec2(1, 1)), f.x), f.y);
}
float wFbm(vec2 p) { return 0.5 * wNoise(p) + 0.3 * wNoise(p * 2.1 + 3.7) + 0.2 * wNoise(p * 4.3 + 9.1); }
`;

// world position varying, added to any material's vertex shader
function withWorldPos(shader) {
  shader.vertexShader = shader.vertexShader
    .replace('#include <common>', '#include <common>\nvarying vec3 vWPos;')
    .replace('#include <fog_vertex>', '#include <fog_vertex>\nvWPos = (modelMatrix * vec4(transformed, 1.0)).xyz;');
  shader.fragmentShader = shader.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 vWPos;\n${NOISE_GLSL}`);
}

export async function createMaterials(base, shared) {
  const loader = new THREE.TextureLoader();
  const tex = (name, srgb = false, repeat = true) =>
    new Promise((res) =>
      loader.load(`${base}/textures/${name}`, (t) => {
        if (srgb) t.colorSpace = THREE.SRGBColorSpace;
        if (repeat) t.wrapS = t.wrapT = THREE.RepeatWrapping;
        t.anisotropy = 8;
        res(t);
      }),
    );

  const uniforms = shared; // { uNight, uTime } objects shared by all shaders

  async function pbr(name, { roughness = 1, normalScale = 1, macro = 0.25 } = {}) {
    const [map, normalMap, roughnessMap] = await Promise.all([tex(`${name}_c.jpg`, true), tex(`${name}_n.jpg`), tex(`${name}_r.jpg`)]);
    const m = new THREE.MeshStandardMaterial({
      map, normalMap, roughnessMap, roughness, vertexColors: true,
      normalScale: new THREE.Vector2(normalScale, normalScale),
    });
    // large-scale variation so repeating textures don't read as tiles from the air
    m.onBeforeCompile = (s) => {
      withWorldPos(s);
      s.fragmentShader = s.fragmentShader.replace(
        '#include <map_fragment>',
        `#include <map_fragment>
         float wm = wFbm(vWPos.xz * 0.018);
         diffuseColor.rgb *= 1.0 - ${macro.toFixed(3)} * 0.5 + ${macro.toFixed(3)} * wm;`,
      );
    };
    m.customProgramCacheKey = () => `pbr-${macro}`;
    return m;
  }

  const [asphalt, concrete, paving, grass, sand, dirt, gravel] = await Promise.all([
    pbr('asphalt', { normalScale: 0.6, macro: 0.3 }),
    pbr('concrete', { normalScale: 0.5, macro: 0.3 }),
    pbr('paving', { normalScale: 0.8, macro: 0.25 }),
    pbr('grass', { normalScale: 0.8, macro: 0.45 }),
    pbr('sand', { normalScale: 0.6, macro: 0.2 }),
    pbr('dirt', { normalScale: 0.8, macro: 0.35 }),
    pbr('gravel', { normalScale: 1.0, macro: 0.2 }),
  ]);
  const roof = concrete.clone();
  roof.onBeforeCompile = concrete.onBeforeCompile;
  roof.customProgramCacheKey = concrete.customProgramCacheKey;
  const trim = roof;

  // ---------------------------------------------------------------- facades
  const meta = await (await fetch(`${base}/textures/facades.json`)).json();
  const raw = new Uint8Array(await (await fetch(`${base}/textures/facades.bin`)).arrayBuffer());
  const facadeTex = new THREE.DataArrayTexture(raw, meta.size, meta.size, meta.layers);
  facadeTex.format = THREE.RGBAFormat;
  facadeTex.colorSpace = THREE.SRGBColorSpace;
  facadeTex.wrapS = facadeTex.wrapT = THREE.RepeatWrapping;
  facadeTex.generateMipmaps = true;
  facadeTex.minFilter = THREE.LinearMipmapLinearFilter;
  facadeTex.magFilter = THREE.LinearFilter;
  facadeTex.anisotropy = 8;
  facadeTex.needsUpdate = true;
  const fams = Object.values(meta.families).sort((a, b) => a.index - b.index);
  const famBase = fams.map((f) => f.base);
  const famCount = fams.map((f) => f.count);

  const facade = new THREE.MeshStandardMaterial({ roughness: 0.88, metalness: 0, vertexColors: true });
  facade.defines = { USE_UV: '' };
  facade.onBeforeCompile = (s) => {
    withWorldPos(s);
    s.vertexShader = s.vertexShader
      .replace('#include <common>', '#include <common>\nattribute vec4 _facade;\nvarying vec3 vFacade;\nvarying float vDoorBay;')
      // uint8 attribute: family, ground family + 1, seed * 255
      .replace('#include <fog_vertex>', '#include <fog_vertex>\nvFacade = vec3(_facade.x, _facade.y - 1.0, _facade.z / 255.0);\nvDoorBay = _facade.w - 1.0;');
    s.uniforms.facadeTex = { value: facadeTex };
    s.uniforms.famBase = { value: famBase };
    s.uniforms.famCount = { value: famCount };
    s.uniforms.uNight = uniforms.uNight;
    s.fragmentShader = s.fragmentShader
      .replace(
        '#include <common>',
        `#include <common>
         precision highp sampler2DArray;
         uniform sampler2DArray facadeTex;
         uniform float famBase[${fams.length}];
         uniform float famCount[${fams.length}];
         uniform float uNight;
         varying vec3 vFacade;
         varying float vDoorBay;`,
      )
      .replace(
        '#include <map_fragment>',
        `vec2 fcell = floor(vUv);
         bool fGround = vUv.y < 1.0 && vFacade.y > -0.5;
         int fi = int((fGround ? vFacade.y : vFacade.x) + 0.5);
         float fh = wHash(fcell + vFacade.z * 61.7);
         float flayer = famBase[fi] + min(famCount[fi] - 1.0, floor(fh * famCount[fi]));
         vec4 ftex = textureGrad(facadeTex, vec3(fract(vUv), flayer), dFdx(vUv), dFdy(vUv));
         float fm = ftex.a;
         // the bay with the front door: plain wall on the ground floor (no window behind the door)
         if (vDoorBay > -0.5 && fcell.y < 0.5 && abs(fcell.x - vDoorBay) < 0.5) {
           ftex = textureGrad(facadeTex, vec3(0.3 + fract(vUv.x) * 0.4, 0.07 + fract(vUv.y) * 0.12, flayer), dFdx(vUv) * 0.4, dFdy(vUv) * 0.12);
           fm = 0.0;
         }
         float fWall = 1.0 - step(0.17, fm);
         float fGlass = step(0.83, fm);
         float fSign = step(0.5, fm) * (1.0 - fGlass);
         float fDetail = max(0.0, 1.0 - fWall - fSign - fGlass);
         vec3 signCol = 0.25 + 0.75 * vec3(wHash(fcell + vFacade.z * 3.1), wHash(fcell.yx + 7.0 + vFacade.z), wHash(fcell + 13.0));
         vec3 falb = ftex.rgb * (fWall * vColor.rgb + fDetail + fSign * signCol + fGlass);
         // fake window depth: shift the lookup along the view direction in wall space; where the
         // shifted sample leaves the glass we are looking at the shadowed reveal of a recessed window
         if (fGlass > 0.5) {
           vec3 wn = normalize(cross(dFdx(vWPos), dFdy(vWPos)));
           vec3 wt = normalize(vec3(-wn.z, 0.0, wn.x));      // horizontal along the wall
           // sign of +u along wt, from screen-space derivatives
           float su = sign(dot(dFdx(vWPos), wt) * dFdx(vUv).x + dot(dFdy(vWPos), wt) * dFdy(vUv).x + 1e-6);
           vec3 V = normalize(cameraPosition - vWPos);
           float vz = max(abs(dot(V, wn)), 0.25);
           // ~0.22 m recess, in texture units (bay = 3 m wide, storey = 3.2 m high)
           vec2 shift = vec2(dot(V, wt) * su / 3.0, -V.y / 3.2) * (0.22 / vz);
           vec4 t2 = textureGrad(facadeTex, vec3(fract(vUv - shift), flayer), dFdx(vUv), dFdy(vUv));
           if (t2.a < 0.83) {
             // reveal: the wall / frame next to the window, in shadow
             float t2wall = 1.0 - step(0.17, t2.a);
             falb = t2.rgb * mix(vec3(1.0), vColor.rgb, t2wall) * 0.45;
             fGlass = 0.0;
           } else {
             falb *= 0.85;                                      // glass sits in shade inside the recess
           }
         }
         // weathering: rain streaks, grime near the street, blotchy sun-bleaching
         float streak = wNoise(vec2((vWPos.x + vWPos.z) * 0.8, vWPos.y * 0.05));
         float grime = mix(0.72, 1.0, smoothstep(0.0, 2.8, vWPos.y));
         float blotch = wFbm(vWPos.xz * 0.04 + vWPos.y * 0.02);
         float weather = (1.0 - 0.25 * smoothstep(0.5, 1.0, streak)) * grime * (0.84 + 0.18 * blotch);
         falb *= mix(1.0, weather, fWall + fDetail * 0.6);
         diffuseColor.rgb *= falb;`,
      )
      .replace('#include <color_fragment>', '')
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = mix(roughness, 0.05, fGlass);')
      .replace(
        '#include <emissivemap_fragment>',
        `#include <emissivemap_fragment>
         float lit = step(0.68, wHash(fcell * 1.37 + vFacade.z * 17.0)) * (0.5 + 0.5 * wHash(fcell + 2.3));
         vec3 warm = mix(vec3(1.0, 0.7, 0.4), vec3(0.8, 0.9, 1.0), step(0.82, wHash(fcell + 5.0)));
         totalEmissiveRadiance += uNight * (fGlass * lit * warm * (fGround ? 2.0 : 1.1) + fSign * signCol * (fGround ? 1.2 : 0.0));`,
      );
  };
  facade.customProgramCacheKey = () => 'facade-v4';

  // ------------------------------------------------------------------ water
  const waterN = await tex('water_n.jpg');
  const water = new THREE.MeshStandardMaterial({
    color: 0x0f4c63, roughness: 0.08, metalness: 0.0, normalMap: waterN,
    normalScale: new THREE.Vector2(0.35, 0.35), envMapIntensity: 1.2,
  });
  water.onBeforeCompile = (s) => {
    withWorldPos(s);
    s.uniforms.uTime = uniforms.uTime;
    s.fragmentShader = s.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform float uTime;')
      .replace(
        '#include <normal_fragment_maps>',
        `vec2 wuv = vWPos.xz;
         vec3 n1 = texture2D(normalMap, wuv / 38.0 + vec2(uTime * 0.012, uTime * 0.007)).xyz * 2.0 - 1.0;
         vec3 n2 = texture2D(normalMap, wuv / 13.0 - vec2(uTime * 0.018, -uTime * 0.011)).xyz * 2.0 - 1.0;
         vec3 mapN = normalize(vec3((n1.xy + n2.xy) * normalScale, 1.0));
         normal = normalize(tbn * mapN);`,
      )
      .replace(
        '#include <color_fragment>',
        `#include <color_fragment>
         diffuseColor.rgb *= 0.85 + 0.3 * wFbm(vWPos.xz * 0.004 + uTime * 0.002);`,
      );
  };
  water.customProgramCacheKey = () => 'water-v1';

  const surf = new THREE.MeshStandardMaterial({ roughness: 0.3, transparent: true, depthWrite: false });
  surf.defines = { USE_UV: '' };
  surf.onBeforeCompile = (s) => {
    withWorldPos(s);
    s.uniforms.uTime = uniforms.uTime;
    s.fragmentShader = s.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform float uTime;')
      .replace(
        '#include <color_fragment>',
        `float d = vUv.x;
         float n = wFbm(vWPos.xz * 0.06);
         float wave = sin(d * 0.32 + uTime * 1.3 + n * 7.0);
         float foam = smoothstep(0.75, 1.0, wave) * (1.0 - smoothstep(3.0, 26.0, d)) * (0.6 + 0.4 * wNoise(vWPos.xz * 0.6 + uTime * 0.3));
         foam = max(foam, (1.0 - smoothstep(0.0, 3.0 + 2.0 * n, d)) * 0.9);
         vec3 shallow = vec3(0.12, 0.47, 0.47);
         diffuseColor.rgb = mix(shallow, vec3(0.92, 0.94, 0.92), foam);
         diffuseColor.a = (1.0 - smoothstep(8.0, 36.0, d)) * 0.8 + foam * 0.2;`,
      );
  };
  surf.customProgramCacheKey = () => 'surf-v1';

  // --------------------------------------------------------------- the rest
  const marking = new THREE.MeshStandardMaterial({ roughness: 0.7, vertexColors: true, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
  const prop = new THREE.MeshStandardMaterial({ roughness: 0.6, vertexColors: true });
  const metal = new THREE.MeshStandardMaterial({ roughness: 0.45, metalness: 0.6, vertexColors: true });
  const lamp = new THREE.MeshStandardMaterial({ roughness: 0.4, vertexColors: true, emissive: 0xffc98a, emissiveIntensity: 0 });

  // dusty land under everything, textured in world space
  const groundPlane = dirt.clone();
  groundPlane.onBeforeCompile = (s) => {
    withWorldPos(s);
    s.uniforms.uOrigin = uniforms.uOrigin;
    s.uniforms.grassMap = { value: grass.map };
    s.uniforms.uTrench = uniforms.uTrench;
    s.uniforms.uTrenchR = uniforms.uTrenchR;
    s.uniforms.uTrenchN = uniforms.uTrenchN;
    s.vertexShader = s.vertexShader
      .replace('#include <common>', '#include <common>\nuniform vec2 uOrigin;')
      .replace(
        '#include <fog_vertex>',
        `#include <fog_vertex>
         vec2 guv = (vWPos.xz + uOrigin) / 8.0;
         vMapUv = guv; vNormalMapUv = guv; vRoughnessMapUv = guv;`,
      );
    s.fragmentShader = s.fragmentShader
      .replace('#include <common>', `#include <common>
         uniform sampler2D grassMap;
         uniform vec4 uTrench[48];
         uniform float uTrenchR[48];
         uniform int uTrenchN;`)
      .replace('void main() {', `void main() {
         // open the ground over underpass trenches (segments in scene coords: x0, z0, x1, z1)
         for (int i = 0; i < 48; i++) {
           if (i >= uTrenchN) break;
           vec2 a = uTrench[i].xy, b = uTrench[i].zw, p = vWPos.xz;
           vec2 ab = b - a;
           float t = clamp(dot(p - a, ab) / max(dot(ab, ab), 1e-4), 0.0, 1.0);
           if (length(p - a - ab * t) < uTrenchR[i]) discard;
         }`)
      .replace(
        '#include <map_fragment>',
        `#include <map_fragment>
         float gm = wFbm(vWPos.xz * 0.01);
         diffuseColor.rgb *= 0.82 + 0.3 * gm;
         // patchy dry grass / scrub over open land
         float veg = smoothstep(0.52, 0.7, wFbm(vWPos.xz * 0.035 + 17.0)) * (0.5 + 0.5 * wNoise(vWPos.xz * 0.25));
         vec3 g = texture2D(grassMap, vMapUv * 1.6).rgb * vec3(1.05, 1.0, 0.75);
         diffuseColor.rgb = mix(diffuseColor.rgb, g, veg * 0.55);`,
      );
  };
  groundPlane.customProgramCacheKey = () => 'ground-plane-v4';
  groundPlane.vertexColors = false;

  // overhead cables: thin dark ribbons from the map builder
  const wire = new THREE.MeshStandardMaterial({ color: 0x1b1b1d, roughness: 0.6, metalness: 0.3, side: THREE.DoubleSide });
  const byName = { facade, roof, trim, asphalt, concrete, paving, grass, sand, dirt, gravel, water, surf, marking, prop, metal, lamp, wire };
  for (const [k, m] of Object.entries(byName)) { m.userData.shared = true; if (!m.name) m.name = k; }
  groundPlane.userData.shared = true;
  return { byName, groundPlane, lamp, water };
}
