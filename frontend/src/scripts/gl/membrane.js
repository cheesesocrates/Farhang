import * as THREE from "three";
import {
  stippleFragment,
  stippleUniforms,
  createRenderer,
  visibilityLoop,
  prefersReducedMotion,
} from "./stipple.js";

const RIPPLES = 8;

const vertex = /* glsl */ `
  attribute vec2 aUV;
  attribute float aSeed;
  uniform float uTime;
  uniform float uPixelRatio;
  uniform float uSizeMin;
  uniform float uSizeMax;
  uniform vec3 uLight;
  uniform vec2 uHalf;
  uniform vec2 uResolution;
  uniform vec2 uSeam;
  uniform float uSeamAxis;
  uniform vec4 uRipples[${RIPPLES}];
  uniform vec3 uPointer;
  varying float vAccent;
  varying float vSig;
  varying float vAlpha;

  // How strongly ripples and the pointer are moving this point right now.
  float energy(vec2 q) {
    float g = 0.0;
    for (int i = 0; i < ${RIPPLES}; i++) {
      vec4 r = uRipples[i];
      float age = uTime - r.z;
      if (r.w > 0.0 && age > 0.0 && age < 4.5) {
        float dist = distance(q, r.xy);
        float ring = exp(-pow((dist - age * 1.5) * 1.3, 2.0));
        g += ring * exp(-age * 0.7);
      }
    }
    float pd = distance(q, uPointer.xy);
    return g + 0.8 * uPointer.z * exp(-pd * pd * 0.8);
  }

  float height(vec2 q) {
    float h = 0.0;
    h += 0.24 * sin(q.x * 0.85 + uTime * 0.38) * cos(q.y * 0.7 - uTime * 0.21);
    h += 0.11 * sin(q.x * 1.9 - q.y * 1.25 + uTime * 0.52);
    h += 0.045 * sin(q.x * 3.7 + q.y * 2.9 - uTime * 0.74);
    float edge = q.x / uHalf.x;
    h += 0.42 * edge * edge * edge;
    for (int i = 0; i < ${RIPPLES}; i++) {
      vec4 r = uRipples[i];
      float age = uTime - r.z;
      if (r.w > 0.0 && age > 0.0 && age < 4.5) {
        float dist = distance(q, r.xy);
        float front = age * 1.5;
        float ring = exp(-pow((dist - front) * 1.6, 2.0));
        h += r.w * ring * sin((dist - front) * 5.0) * exp(-age * 0.85);
      }
    }
    float pd = distance(q, uPointer.xy);
    h += 0.2 * uPointer.z * exp(-pd * pd * 0.8);
    return h;
  }

  void main() {
    vec2 q = (aUV - 0.5) * uHalf * 2.0;
    float e = 0.035;
    float h = height(q);
    float hx = height(q + vec2(e, 0.0));
    float hy = height(q + vec2(0.0, e));
    vec3 p = vec3(q, h);
    vec3 n = normalize(vec3(-(hx - h) / e, -(hy - h) / e, 1.0));
    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * mv;
    vec3 nv = normalize(normalMatrix * n);
    float facing = dot(nv, normalize(-mv.xyz));
    vec3 nn = facing < 0.0 ? -nv : nv;
    float lit = clamp(dot(nn, uLight), 0.0, 1.0);
    vec2 pix = (gl_Position.xy / gl_Position.w * 0.5 + 0.5) * uResolution;
    float s = step(uSeam.x, mix(pix.x, pix.y, uSeamAxis));
    float side = uSeam.y > 1.5 ? 1.0 - s : s * uSeam.y;
    float shade = mix(1.0 - lit, lit, side);
    float size = mix(uSizeMin, uSizeMax, pow(shade, 1.15)) * mix(1.0, 0.6, side);
    gl_PointSize = size * uPixelRatio * (9.0 / -mv.z);
    vec2 edgeDist = 1.0 - abs(aUV - 0.5) * 2.0;
    float fray = min(edgeDist.x, edgeDist.y) + (aSeed - 0.5) * 0.16;
    float thin = mix(1.0, step(0.38, aSeed), side);
    vAlpha = smoothstep(0.0, 0.18, fray) * mix(0.5, 1.0, abs(facing)) * thin;
    vAccent = 0.0;
    float shimmer = step(0.93, aSeed) * (0.5 + 0.5 * sin(uTime * 0.8 + aSeed * 90.0));
    vSig = clamp(energy(q) * 1.4 + shimmer, 0.0, 1.0);
  }
`;

// Small seeded PRNG so the stipple pattern is the same on every load.
function mulberry(seed) {
  let a = seed;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// Builds jittered sheet samples; jitter avoids grid moire.
function sheetGeometry(cols, rows) {
  const count = cols * rows;
  const uv = new Float32Array(count * 2);
  const seed = new Float32Array(count);
  const rand = mulberry(7);
  let k = 0;
  for (let j = 0; j < rows; j++) {
    for (let i = 0; i < cols; i++) {
      uv[k * 2] = (i + rand()) / cols;
      uv[k * 2 + 1] = (j + rand()) / rows;
      seed[k] = rand();
      k++;
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.BufferAttribute(new Float32Array(count * 3), 3));
  geometry.setAttribute("aUV", new THREE.BufferAttribute(uv, 2));
  geometry.setAttribute("aSeed", new THREE.BufferAttribute(seed, 1));
  return geometry;
}

// Hero membrane: the layer that sits between people and the model.
export function createMembrane(canvas, host) {
  const reduced = prefersReducedMotion();
  const renderer = createRenderer(canvas);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(30, 1, 0.1, 60);
  camera.position.set(0, 0, 9);
  const small = window.innerWidth < 760;
  const geometry = sheetGeometry(small ? 170 : 270, small ? 120 : 175);
  const uniforms = stippleUniforms();
  uniforms.uHalf = { value: new THREE.Vector2(3.5, 2.2) };
  uniforms.uResolution = { value: new THREE.Vector2(1, 1) };
  uniforms.uPointer = { value: new THREE.Vector3(0, 0, 0) };
  const ripples = [];
  for (let i = 0; i < RIPPLES; i++) {
    ripples.push(new THREE.Vector4(0, 0, -10, 0));
  }
  uniforms.uRipples = { value: ripples };
  const material = new THREE.ShaderMaterial({
    vertexShader: vertex,
    fragmentShader: stippleFragment,
    uniforms,
    transparent: true,
    depthWrite: false,
  });
  const sheet = new THREE.Points(geometry, material);
  sheet.frustumCulled = false;
  scene.add(sheet);

  const state = { axis: 0, time: 0, rippleIndex: 0, pointerTarget: 0 };
  const raycaster = new THREE.Raycaster();
  const ndc = new THREE.Vector2();
  const plane = new THREE.Plane();
  const hit = new THREE.Vector3();

  // Desktop: vertical veil seen at an angle. Phone: a horizontal band.
  function layout() {
    const rect = canvas.getBoundingClientRect();
    const width = Math.max(1, rect.width);
    const height = Math.max(1, rect.height);
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    const ratio = renderer.getPixelRatio();
    uniforms.uPixelRatio.value = ratio;
    uniforms.uResolution.value.set(width * ratio, height * ratio);
    state.axis = width < 760 ? 1 : 0;
    uniforms.uSeamAxis.value = state.axis;
    if (state.axis === 0) {
      sheet.rotation.set(0.1, -1.16, 0.05);
      sheet.scale.setScalar(Math.min(0.95, height / 560));
      uniforms.uSeam.value.set(width * ratio * 0.5, 1);
    } else {
      sheet.rotation.set(-1.08, 0.0, 0.12);
      sheet.scale.setScalar(Math.min(0.66, width / 600));
      uniforms.uSeam.value.set(height * ratio * 0.5, 2);
    }
  }

  // Maps a screen point onto the sheet's own (x, y) surface coordinates.
  function toSheet(clientX, clientY) {
    const rect = canvas.getBoundingClientRect();
    ndc.x = ((clientX - rect.left) / rect.width) * 2 - 1;
    ndc.y = -((clientY - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(ndc, camera);
    sheet.updateMatrixWorld();
    plane.normal.set(0, 0, 1).transformDirection(sheet.matrixWorld);
    plane.constant = -plane.normal.dot(sheet.position);
    if (!raycaster.ray.intersectPlane(plane, hit)) {
      return null;
    }
    sheet.worldToLocal(hit);
    const half = uniforms.uHalf.value;
    const x = THREE.MathUtils.clamp(hit.x, -half.x, half.x);
    const y = THREE.MathUtils.clamp(hit.y, -half.y, half.y);
    return { x, y };
  }

  function ripple(clientX, clientY, amp = 0.2) {
    if (reduced) {
      return;
    }
    const point = toSheet(clientX, clientY);
    if (!point) {
      return;
    }
    const slot = ripples[state.rippleIndex % RIPPLES];
    slot.set(point.x, point.y, state.time, amp);
    state.rippleIndex++;
  }

  function onPointer(event) {
    const point = toSheet(event.clientX, event.clientY);
    if (!point) {
      return;
    }
    uniforms.uPointer.value.x = point.x;
    uniforms.uPointer.value.y = point.y;
    state.pointerTarget = 1;
  }

  function onLeave() {
    state.pointerTarget = 0;
  }

  function render(seconds) {
    state.time = reduced ? 12 : seconds;
    uniforms.uTime.value = state.time;
    const p = uniforms.uPointer.value;
    p.z += (state.pointerTarget - p.z) * 0.06;
    if (!reduced) {
      const base = state.axis === 0 ? -1.16 : 0.0;
      sheet.rotation.y = base + Math.sin(seconds * 0.12) * 0.05;
    }
    renderer.render(scene, camera);
  }

  layout();
  const ro = new ResizeObserver(() => {
    layout();
    render(state.time);
  });
  ro.observe(canvas);
  if (!reduced) {
    host.addEventListener("pointermove", onPointer);
    host.addEventListener("pointerleave", onLeave);
  }
  const stopLoop = reduced ? () => {} : visibilityLoop(canvas, render);
  render(0);

  return {
    ripple,
    get axis() {
      return state.axis;
    },
    destroy() {
      stopLoop();
      ro.disconnect();
      host.removeEventListener("pointermove", onPointer);
      host.removeEventListener("pointerleave", onLeave);
      geometry.dispose();
      material.dispose();
      renderer.dispose();
    },
  };
}
