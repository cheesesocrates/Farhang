import * as THREE from "three";
import {
  stippleFragment,
  stippleUniforms,
  createRenderer,
  visibilityLoop,
  prefersReducedMotion,
} from "./stipple.js";
import { buildShapes } from "./shapes.js";

const vertex = /* glsl */ `
  attribute vec3 aFrom;
  attribute vec3 aTo;
  attribute vec3 aNFrom;
  attribute vec3 aNTo;
  attribute float aAccFrom;
  attribute float aAccTo;
  attribute float aSeed;
  uniform float uMix;
  uniform float uTime;
  uniform float uPixelRatio;
  uniform float uSizeMin;
  uniform float uSizeMax;
  uniform vec3 uLight;
  varying float vAccent;
  varying float vSig;
  varying float vAlpha;

  float easeInOut(float t) {
    return t < 0.5 ? 4.0 * t * t * t : 1.0 - pow(-2.0 * t + 2.0, 3.0) / 2.0;
  }

  void main() {
    float delay = aSeed * 0.45;
    float t = easeInOut(clamp((uMix - delay) / 0.55, 0.0, 1.0));
    vec3 p = mix(aFrom, aTo, t);
    float arc = sin(3.14159265 * t);
    vec3 swirl = vec3(-p.z, 0.0, p.x) * 0.35 + normalize(p + 1e-4) * 0.22;
    p += swirl * arc * (0.4 + aSeed);
    vec3 n = normalize(mix(aNFrom, aNTo, t) + 1e-4);
    p += n * sin(uTime * 1.3 + aSeed * 40.0) * 0.006;
    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    vec3 nv = normalize(normalMatrix * n);
    float facing = dot(nv, normalize(-mv.xyz));
    vec3 nn = facing < 0.0 ? -nv : nv;
    float lit = clamp(dot(nn, uLight), 0.0, 1.0);
    float size = mix(uSizeMin, uSizeMax, pow(1.0 - lit, 1.2));
    gl_PointSize = size * uPixelRatio * (6.2 / -mv.z);
    gl_Position = projectionMatrix * mv;
    vAccent = mix(aAccFrom, aAccTo, t);
    float pulse = 0.5 + 0.5 * sin(uTime * 0.9 + aSeed * 60.0);
    vSig = max(arc, step(0.9, aSeed) * pulse);
    vAlpha = mix(0.22, 1.0, smoothstep(-0.25, 0.55, facing));
  }
`;

// Scroll-driven stipple form that reshapes once per pipeline stage.
export function createMorph(canvas, data, options = {}) {
  const reduced = prefersReducedMotion();
  const renderer = createRenderer(canvas);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 40);
  camera.position.set(0, 0, 5.4);
  const n = options.count ?? (window.innerWidth < 760 ? 9000 : 16000);
  const built = buildShapes(n, data);
  let shapes = built.shapes;
  const seeds = built.seeds;

  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.BufferAttribute(new Float32Array(n * 3), 3));
  const attr = (name, size) => {
    const a = new THREE.BufferAttribute(new Float32Array(n * size), size);
    a.setUsage(THREE.DynamicDrawUsage);
    geometry.setAttribute(name, a);
    return a;
  };
  const aFrom = attr("aFrom", 3);
  const aTo = attr("aTo", 3);
  const aNFrom = attr("aNFrom", 3);
  const aNTo = attr("aNTo", 3);
  const aAccFrom = attr("aAccFrom", 1);
  const aAccTo = attr("aAccTo", 1);
  geometry.setAttribute("aSeed", new THREE.BufferAttribute(seeds, 1));

  const uniforms = stippleUniforms();
  uniforms.uMix = { value: 0 };
  uniforms.uSizeMin.value = 1.2;
  uniforms.uSizeMax.value = 3.6;
  const material = new THREE.ShaderMaterial({
    vertexShader: vertex,
    fragmentShader: stippleFragment,
    uniforms,
    transparent: true,
    depthWrite: false,
  });
  const points = new THREE.Points(geometry, material);
  points.frustumCulled = false;
  const group = new THREE.Group();
  group.add(points);
  scene.add(group);

  const state = { pair: "", stage: 0, px: 0, py: 0, tx: 0, ty: 0, time: 0 };

  function loadPair(from, to) {
    const key = from + ":" + to;
    if (key === state.pair) {
      return;
    }
    state.pair = key;
    aFrom.array.set(shapes[from].pos);
    aTo.array.set(shapes[to].pos);
    aNFrom.array.set(shapes[from].nrm);
    aNTo.array.set(shapes[to].nrm);
    aAccFrom.array.set(shapes[from].acc);
    aAccTo.array.set(shapes[to].acc);
    aFrom.needsUpdate = true;
    aTo.needsUpdate = true;
    aNFrom.needsUpdate = true;
    aNTo.needsUpdate = true;
    aAccFrom.needsUpdate = true;
    aAccTo.needsUpdate = true;
  }

  // s runs from 0 to shapes.length - 1; fractions are mid-morph.
  function setStage(s) {
    const last = shapes.length - 1;
    const clamped = Math.max(0, Math.min(last, s));
    const from = Math.min(Math.floor(clamped), last - 1);
    const to = from + 1;
    loadPair(from, to);
    uniforms.uMix.value = clamped - from;
    state.stage = clamped;
    if (reduced) {
      render(state.time);
    }
  }

  function layout() {
    const rect = canvas.getBoundingClientRect();
    const width = Math.max(1, rect.width);
    const height = Math.max(1, rect.height);
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    const fit = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * Math.min(1, camera.aspect);
    camera.position.z = 1.8 / fit;
    camera.updateProjectionMatrix();
    uniforms.uPixelRatio.value = renderer.getPixelRatio();
  }

  function onPointer(event) {
    const rect = canvas.getBoundingClientRect();
    state.tx = ((event.clientX - rect.left) / rect.width - 0.5) * 2;
    state.ty = ((event.clientY - rect.top) / rect.height - 0.5) * 2;
  }

  function render(seconds) {
    state.time = seconds;
    uniforms.uTime.value = reduced ? 0 : seconds;
    state.px += (state.tx - state.px) * 0.05;
    state.py += (state.ty - state.py) * 0.05;
    const sway = reduced ? 0 : Math.sin(seconds * 0.16) * 0.38;
    group.rotation.y = sway + state.px * 0.25;
    group.rotation.x = state.py * 0.16;
    renderer.render(scene, camera);
  }

  layout();
  setStage(0);
  const ro = new ResizeObserver(() => {
    layout();
    render(state.time);
  });
  ro.observe(canvas);
  window.addEventListener("pointermove", onPointer, { passive: true });
  const stopLoop = reduced ? () => {} : visibilityLoop(canvas, render);
  render(0);

  // Rebuilds the stage shapes for a new response, keeping the current stage.
  function setData(next) {
    shapes = buildShapes(n, next).shapes;
    state.pair = "";
    setStage(state.stage);
  }

  return {
    setStage,
    setData,
    count: shapes.length,
    destroy() {
      stopLoop();
      ro.disconnect();
      window.removeEventListener("pointermove", onPointer);
      geometry.dispose();
      material.dispose();
      renderer.dispose();
    },
  };
}
