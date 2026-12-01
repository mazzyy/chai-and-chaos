import * as THREE from 'three';

/**
 * A stand-in player: a low-poly man in shalwar kameez with a procedural walk / run cycle.
 * Built from simple shapes in a joint hierarchy (no skinning), ~1.75 m tall, faces +z.
 * Swap for a rigged model later; the Walker only uses position, rotation and setMotion().
 */
export class Character extends THREE.Group {
  constructor({ shirt = 0xe9e4d8, skin = 0xa8734f, hair = 0x161210 } = {}) {
    super();
    const mat = (color, rough = 0.85) => new THREE.MeshStandardMaterial({ color, roughness: rough });
    const cloth = mat(shirt), skinM = mat(skin, 0.6), hairM = mat(hair, 0.7), shoe = mat(0x3a2618, 0.7);
    const trouser = mat(new THREE.Color(shirt).multiplyScalar(0.94));
    const mesh = (geo, m, parent, x = 0, y = 0, z = 0) => {
      const o = new THREE.Mesh(geo, m);
      o.position.set(x, y, z);
      o.castShadow = true;
      o.receiveShadow = true;
      parent.add(o);
      return o;
    };
    const joint = (parent, x, y, z) => {
      const j = new THREE.Group();
      j.position.set(x, y, z);
      parent.add(j);
      return j;
    };
    const capsule = (r, len) => new THREE.CapsuleGeometry(r, len, 4, 10);

    this.hips = joint(this, 0, 0.94, 0);
    // legs: loose shalwar, sandals
    this.legs = [-1, 1].map((s) => {
      const hip = joint(this.hips, 0.1 * s, 0, 0);
      mesh(new THREE.CylinderGeometry(0.085, 0.07, 0.44, 10), trouser, hip, 0, -0.22, 0);
      const knee = joint(hip, 0, -0.44, 0);
      mesh(new THREE.CylinderGeometry(0.068, 0.05, 0.42, 10), trouser, knee, 0, -0.21, 0);
      mesh(new THREE.SphereGeometry(0.045, 8, 6), skinM, knee, 0, -0.44, 0.0);
      const foot = mesh(new THREE.BoxGeometry(0.09, 0.05, 0.24), shoe, knee, 0, -0.475, 0.05);
      foot.castShadow = true;
      return { hip, knee };
    });
    // torso + long kameez that flares over the hips
    this.spine = joint(this.hips, 0, 0.02, 0);
    mesh(new THREE.CylinderGeometry(0.2, 0.27, 0.62, 14, 1, true), cloth, this.spine, 0, -0.16, 0).material.side = THREE.DoubleSide;
    this.kameez = this.spine.children[this.spine.children.length - 1];
    mesh(capsule(0.17, 0.3), cloth, this.spine, 0, 0.3, 0).scale.set(1, 1, 0.72);
    const neck = joint(this.spine, 0, 0.55, 0);
    mesh(new THREE.CylinderGeometry(0.045, 0.05, 0.1, 8), skinM, neck, 0, 0.02, 0);
    this.head = joint(neck, 0, 0.14, 0);
    mesh(new THREE.SphereGeometry(0.105, 16, 12), skinM, this.head, 0, 0, 0).scale.set(0.92, 1.08, 1);
    const hairCap = mesh(new THREE.SphereGeometry(0.112, 16, 8, 0, Math.PI * 2, 0, Math.PI * 0.55), hairM, this.head, 0, 0.012, -0.01);
    hairCap.scale.set(0.95, 1.05, 1.02);
    mesh(new THREE.SphereGeometry(0.02, 6, 4), skinM, this.head, 0, -0.01, 0.1); // nose
    // arms: long kameez sleeves
    this.arms = [-1, 1].map((s) => {
      const shoulder = joint(this.spine, 0.215 * s, 0.44, 0);
      mesh(capsule(0.052, 0.22), cloth, shoulder, 0, -0.15, 0);
      const elbow = joint(shoulder, 0, -0.3, 0);
      mesh(capsule(0.047, 0.2), cloth, elbow, 0, -0.13, 0);
      mesh(new THREE.SphereGeometry(0.048, 8, 6), skinM, elbow, 0, -0.3, 0.01);
      return { shoulder, elbow, side: s };
    });
    this.phase = 0;
    this.speed = 0;
  }

  /** speed in m/s (0 idle, ~1.5 walk, ~5 run); call every frame. */
  setMotion(speed, dt) {
    this.speed += (speed - this.speed) * Math.min(1, dt * 8);
    const v = this.speed;
    const run = THREE.MathUtils.smoothstep(v, 2.2, 4.5);
    const amp = Math.min(1, v / 1.4);
    // stride frequency grows with speed (~1.9 Hz walking, ~2.8 Hz running)
    this.phase += dt * (v > 0.05 ? 2 * Math.PI * (1.6 + 0.4 * v - 0.02 * v * v) * Math.min(1, v * 2) : 0);
    const p = this.phase;
    const swing = (0.42 + 0.35 * run) * amp;
    this.legs.forEach(({ hip, knee }, i) => {
      const ph = p + (i ? Math.PI : 0);
      hip.rotation.x = -Math.sin(ph) * swing;
      knee.rotation.x = Math.max(0, Math.sin(ph - 1.2)) * (0.75 + 0.7 * run) * amp;
    });
    this.arms.forEach(({ shoulder, elbow, side }, i) => {
      const ph = p + (i ? 0 : Math.PI);
      shoulder.rotation.x = -Math.sin(ph) * (0.35 + 0.45 * run) * amp;
      shoulder.rotation.z = side * (0.06 + 0.05 * run);
      elbow.rotation.x = -(0.15 + 0.9 * run) - Math.max(0, Math.sin(ph)) * 0.2 * amp;
    });
    const breathe = Math.sin(performance.now() * 0.002) * 0.006 * (1 - amp);
    this.hips.position.y = 0.94 + Math.abs(Math.cos(p)) * 0.035 * amp - 0.03 * run + breathe;
    this.spine.rotation.x = 0.04 * amp + 0.2 * run;
    this.spine.rotation.y = Math.sin(p) * 0.07 * amp;
    this.head.rotation.x = -0.12 * run;
    // kameez hem sways with the legs
    this.kameez.rotation.x = Math.sin(p * 2) * 0.03 * amp - 0.05 * run;
    this.kameez.scale.x = 1 + Math.abs(Math.sin(p)) * 0.06 * amp;
  }
}
