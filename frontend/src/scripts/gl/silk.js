import * as THREE from "three";
import { createRenderer, visibilityLoop, prefersReducedMotion } from "./stipple.js";
import { createAsciiPass, rampGlsl, rampUniforms } from "./ascii.js";

const RIPPLES = 6;

const vertex = /* glsl */ `
  uniform float uTime;
  uniform vec3 uPointer;
  uniform vec4 uRipples[${RIPPLES}];
  uniform float uAmp;
  varying vec3 vN;
  varying vec2 vUv;
  varying float vH;

  float field(vec2 p, vec2 uv) {
    float t = uTime;
    float free = 1.0 - uv.y;
    float h = sin(p.x * 0.85 + t * 0.5 + p.y * 0.4) * 0.42;
    h += sin(p.x * 1.9 - t * 0.38 + p.y * 1.2) * 0.13;
    h += sin(p.y * 1.4 + t * 0.31 - p.x * 0.5) * 0.2;
    h += sin(p.x * 3.1 + t * 0.9) * 0.05 * free;
    h *= mix(0.5, 1.0, free) * uAmp;
    h += pow(free, 3.0) * 0.55 * sin(p.x * 0.7 - t * 0.6);
    vec2 dp = p - uPointer.xy;
    h += uPointer.z * 0.55 * exp(-dot(dp, dp) * 0.9);
    for (int i = 0; i < ${RIPPLES}; i++) {
      vec4 r = uRipples[i];
      float age = t - r.z;
      if (age > 0.0 && age < 5.0) {
        float dist = length(p - r.xy);
        float ring = sin(dist * 5.0 - age * 6.0) * exp(-age * 1.1) * exp(-dist * 0.55);
        h += ring * r.w * smoothstep(0.0, 0.25, age);
      }
    }
    return h;
  }

  void main() {
    vec2 p = position.xy;
    float e = 0.04;
    float h = field(p, uv);
    float hx = field(p + vec2(e, 0.0), uv);
    float hy = field(p + vec2(0.0, e), uv);
    vN = normalize(normalMatrix * normalize(vec3(-(hx - h) / e, -(hy - h) / e, 1.0)));
    vUv = uv;
    vH = h;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(p, h, 1.0);
  }
`;

const fragment = /* glsl */ `
  precision highp float;
  ${rampGlsl}
  uniform float uTime;
  uniform float uDrop;
  uniform float uFlood;
  uniform vec3 uLight;
  varying vec3 vN;
  varying vec2 vUv;
  varying float vH;

  void main() {
    vec3 n = normalize(vN);
    n = gl_FrontFacing ? n : -n;
    float diff = pow(dot(n, normalize(uLight)) * 0.5 + 0.5, 1.4);
    float rim = pow(1.0 - abs(n.z), 2.0);
    float depth = 1.0 - vUv.y;
    float t = -0.08 + diff * 0.5 + depth * 0.56 + vH * 0.1 + rim * 0.08;
    t += uFlood * 0.36;
    vec3 col = ramp(t);
    float lead = 1.0 - abs(vUv.x - 0.5) * 2.0;
    float front = uDrop * 1.35 - 0.3 + lead * 0.22 * (1.0 - uDrop);
    front += sin(vUv.x * 14.0 + uTime * 1.6) * 0.015;
    float cov = 1.0 - smoothstep(front - 0.06, front + 0.02, depth);
    gl_FragColor = vec4(col * cov, cov);
  }
`;

// Hero curtain: a gradient silk sheet, shown through the ASCII pass.
export function createSilk(canvas, options = {}) {
  const reduced = prefersReducedMotion();
  const renderer = createRenderer(canvas);
  const pass = createAsciiPass(renderer, {
    cell: options.cell ?? (window.innerWidth < 700 ? 11 : 14),
    quality: 4,
    ascii: 0.42,
    base: 1,
    dust: 0.08,
    opaque: true,
  });
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(35, 1, 0.1, 50);
  camera.position.set(0, 0, 7.5);

  const ripples = Array.from({ length: RIPPLES }, () => new THREE.Vector4(0, 0, -99, 0));
  const uniforms = {
    ...rampUniforms(),
    uTime: { value: 0 },
    uDrop: { value: reduced ? 1 : 0 },
    uFlood: { value: 0 },
    uAmp: { value: 1 },
    uPointer: { value: new THREE.Vector3(0, 0, 0) },
    uRipples: { value: ripples },
    uLight: { value: new THREE.Vector3(-0.5, 0.7, 0.55).normalize() },
  };
  const geometry = new THREE.PlaneGeometry(14, 4.6, 220, 90);
  const material = new THREE.ShaderMaterial({
    vertexShader: vertex,
    fragmentShader: fragment,
    uniforms,
    side: THREE.DoubleSide,
  });
  const mesh = new THREE.Mesh(geometry, material);
  mesh.frustumCulled = false;
  const group = new THREE.Group();
  group.add(mesh);
  scene.add(group);

  const state = { time: 0, px: 0, py: 0, tx: 0, ty: 0, push: 0, ripple: 0, flood: 0, lens: 0 };
  const plane = new THREE.Plane(new THREE.Vector3(0, 0, 1), 0);
  const ray = new THREE.Raycaster();
  const ndc = new THREE.Vector2();
  const hit = new THREE.Vector3();
  let rest = { y: 1.25, h: 1 };

  // Local silk coordinates under a client point, or null.
  function local(clientX, clientY) {
    const rect = canvas.getBoundingClientRect();
    ndc.set(((clientX - rect.left) / rect.width) * 2 - 1, -((clientY - rect.top) / rect.height) * 2 + 1);
    ray.setFromCamera(ndc, camera);
    if (!ray.ray.intersectPlane(plane, hit)) {
      return null;
    }
    return mesh.worldToLocal(hit.clone());
  }

  function place() {
    const flood = state.flood;
    group.position.y = rest.y - flood * 2.6;
    group.scale.y = rest.h + flood * 1.6;
    group.rotation.x = -0.42 + flood * 0.3;
  }

  function layout() {
    const rect = canvas.getBoundingClientRect();
    const width = Math.max(1, rect.width);
    const height = Math.max(1, rect.height);
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    const portrait = camera.aspect < 0.9;
    rest = portrait ? { y: 1.3, h: 0.78 } : { y: 1.25, h: 1 };
    place();
    pass.resize(width, height);
  }

  function onPointer(event) {
    const rect = canvas.getBoundingClientRect();
    if (event.clientY > rect.bottom || event.clientY < rect.top) {
      return;
    }
    state.tx = (event.clientX - rect.left) / rect.width - 0.5;
    state.ty = (event.clientY - rect.top) / rect.height - 0.5;
    const p = local(event.clientX, event.clientY);
    if (p) {
      uniforms.uPointer.value.x = p.x;
      uniforms.uPointer.value.y = p.y;
    }
    if (event.pointerType === "mouse") {
      state.push = 1;
      state.lens = 1;
      pass.lensAt(canvas, event.clientX, event.clientY, Math.min(170, rect.width * 0.16), pass.uniforms.uLens.value.w);
    }
  }

  function onLeave() {
    state.push = 0;
    state.lens = 0;
  }

  // Starts a ring at a client point; strength around 0.1 to 0.4.
  function ripple(clientX, clientY, strength = 0.25) {
    const p = local(clientX, clientY);
    if (!p) {
      return;
    }
    const slot = ripples[state.ripple % RIPPLES];
    slot.set(p.x, p.y, state.time, strength);
    state.ripple++;
  }

  function render(seconds) {
    state.time = reduced ? 0 : seconds;
    uniforms.uTime.value = state.time;
    state.px += (state.tx - state.px) * 0.04;
    state.py += (state.ty - state.py) * 0.04;
    uniforms.uPointer.value.z += (state.push * 0.35 - uniforms.uPointer.value.z) * 0.06;
    const lens = pass.uniforms.uLens.value;
    lens.w += (state.lens - lens.w) * 0.1;
    group.rotation.y = state.px * 0.12;
    camera.position.x = state.px * 0.4;
    camera.position.y = -state.py * 0.25;
    camera.lookAt(0, 0, 0);
    place();
    pass.render(scene, camera, state.time);
  }

  layout();
  const ro = new ResizeObserver(() => {
    layout();
    render(state.time);
  });
  ro.observe(canvas);
  window.addEventListener("pointermove", onPointer, { passive: true });
  document.addEventListener("pointerleave", onLeave);
  const stopLoop = reduced ? () => {} : visibilityLoop(canvas, render);
  render(0);

  return {
    uniforms,
    ascii: pass.uniforms,
    ripple,
    // 0 = resting curtain, 1 = the curtain fills the whole screen.
    setFlood(value) {
      state.flood = value;
      uniforms.uFlood.value = value;
      if (reduced) {
        render(0);
      }
    },
    redraw() {
      render(state.time);
    },
    destroy() {
      stopLoop();
      ro.disconnect();
      window.removeEventListener("pointermove", onPointer);
      document.removeEventListener("pointerleave", onLeave);
      geometry.dispose();
      material.dispose();
      pass.dispose();
      renderer.dispose();
    },
  };
}
