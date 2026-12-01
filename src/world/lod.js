import * as THREE from 'three';

/**
 * The low-detail (far) city: one mesh per 1600 m tile with every chunk's building blocks, main roads
 * and parks (tools/map/lod.py). Each vertex carries its chunk id; a mask texture marks the chunks whose
 * full detail is on screen, and the vertex shader collapses their low-detail copy so the two never
 * overlap. Windows are painted from world position, faces are flat-shaded (no normals or UVs stored).
 */
export class LodLayer {
  constructor(grid) {
    this.grid = grid; // { cx0, cz0, nx, nz }
    this.mask = new Uint8Array(Math.max(1, grid.nx * grid.nz));
    this.tex = new THREE.DataTexture(this.mask, grid.nx, grid.nz, THREE.RedFormat, THREE.UnsignedByteType);
    this.tex.needsUpdate = true;
    this.material = new THREE.MeshStandardMaterial({
      vertexColors: true, roughness: 0.9, metalness: 0, flatShading: true, side: THREE.DoubleSide, name: 'lod',
    });
    this.material.userData.shared = true;
    const tex = this.tex, nx = grid.nx;
    this.material.onBeforeCompile = (s) => {
      s.uniforms.chunkMask = { value: tex };
      s.vertexShader = s.vertexShader
        .replace('#include <common>', `#include <common>
          attribute float _chunk;
          uniform sampler2D chunkMask;
          varying vec3 vLodWorld;
          varying float vLodCode;`)
        .replace('#include <project_vertex>', `#include <project_vertex>
          int cid = int(_chunk + 0.5);
          if (texelFetch(chunkMask, ivec2(cid % ${nx}, cid / ${nx}), 0).r > 0.5) gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
          vLodWorld = (modelMatrix * vec4(transformed, 1.0)).xyz;
          vLodCode = color.a * 255.0;`);
      s.fragmentShader = s.fragmentShader
        .replace('#include <common>', `#include <common>
          varying vec3 vLodWorld;
          varying float vLodCode;`)
        .replace('#include <color_fragment>', `#include <color_fragment>
          diffuseColor.a = 1.0;
          vec3 fn = normalize(cross(dFdx(vLodWorld), dFdy(vLodWorld)));
          if (vLodCode > 0.5 && abs(fn.y) < 0.5) {
            // walls: rows of windows (one per 3 m bay, one per 3.2 m storey), glass bands on towers
            vec2 t = normalize(vec2(-fn.z, fn.x));
            float u = fract(dot(vLodWorld.xz, t) / 3.0);
            float v = fract(vLodWorld.y / 3.2);
            bool tower = abs(vLodCode - 4.0) < 0.5;
            float win = tower ? step(0.25, v) : step(0.22, u) * step(u, 0.78) * step(0.3, v) * step(v, 0.78);
            // windows smaller than ~2 px shimmer: blend to their average coverage instead
            float fw = max(fwidth(dot(vLodWorld.xz, t)) / 3.0, fwidth(vLodWorld.y) / 3.2);
            float avg = tower ? 0.75 : 0.56 * 0.48;
            win = mix(win, avg, smoothstep(0.15, 0.5, fw));
            win *= step(3.0, vLodWorld.y);
            vec3 glass = tower ? vec3(0.16, 0.24, 0.30) : vec3(0.10, 0.11, 0.12);
            diffuseColor.rgb = mix(diffuseColor.rgb, glass, win * 0.7);
          }`);
    };
  }

  _id(entry) {
    const g = this.grid;
    const ix = entry.x - g.cx0, iz = entry.z - g.cz0;
    if (ix < 0 || iz < 0 || ix >= g.nx || iz >= g.nz) return -1;
    return ix + iz * g.nx;
  }

  /** Full detail of this chunk is (not) on screen: hide (show) its low-detail copy. */
  setDetailed(entry, on) {
    const i = this._id(entry);
    if (i < 0) return;
    this.mask[i] = on ? 255 : 0;
    this.tex.needsUpdate = true;
  }
}
