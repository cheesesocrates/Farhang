import * as THREE from "three";
import { cssColor } from "./stipple.js";

// Glyphs from empty to dense. Every ASCII canvas on the site uses this ramp.
export const RAMP = " .:-=+*#%@";

// Width of a mono glyph as a share of its line height.
const ASPECT = 0.6;

// The green ramp, darkest to lightest: flag, signature, leaf, lime, cream.
export function rampColors() {
  return [
    cssColor("--flag", "#01411C"),
    cssColor("--sig", "#00A651"),
    cssColor("--sig-on-ink", "#3BD67E"),
    cssColor("--lime", "#C6F24E"),
    cssColor("--paper", "#F2F0E6"),
  ];
}

// GLSL for the five-stop ramp, shared by every scene that feeds the pass.
export const rampGlsl = /* glsl */ `
  uniform vec3 uC0;
  uniform vec3 uC1;
  uniform vec3 uC2;
  uniform vec3 uC3;
  uniform vec3 uC4;

  vec3 ramp(float t) {
    t = clamp(t, 0.0, 1.0);
    vec3 c = mix(uC0, uC1, smoothstep(0.0, 0.34, t));
    c = mix(c, uC2, smoothstep(0.34, 0.56, t));
    c = mix(c, uC3, smoothstep(0.56, 0.8, t));
    return mix(c, uC4, smoothstep(0.8, 1.0, t));
  }
`;

// Uniform values for rampGlsl.
export function rampUniforms() {
  const [c0, c1, c2, c3, c4] = rampColors();
  return {
    uC0: { value: c0 },
    uC1: { value: c1 },
    uC2: { value: c2 },
    uC3: { value: c3 },
    uC4: { value: c4 },
  };
}

// Draws the ramp into a one-row texture, sized near the on-screen cell.
function drawAtlas(canvas, cellPx) {
  const size = Math.max(16, Math.round(cellPx * 2));
  canvas.width = size * RAMP.length;
  canvas.height = size;
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.fillStyle = "#fff";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.font = `700 ${Math.round(size * 0.86)}px "Martian Mono", ui-monospace, monospace`;
  for (let i = 0; i < RAMP.length; i++) {
    ctx.fillText(RAMP[i], size * i + size / 2, size * 0.52);
  }
}

const vertex = /* glsl */ `
  varying vec2 vUv;

  void main() {
    vUv = uv;
    gl_Position = vec4(position.xy, 0.0, 1.0);
  }
`;

// Turns a premultiplied scene texture into gradient glyphs over a smooth base.
const fragment = /* glsl */ `
  precision highp float;
  uniform sampler2D uScene;
  uniform sampler2D uGlyphs;
  uniform vec2 uGrid;
  uniform vec2 uRes;
  uniform float uCount;
  uniform float uAspect;
  uniform vec3 uPaper;
  uniform vec3 uInk;
  uniform vec4 uLens;
  uniform float uAscii;
  uniform float uBase;
  uniform float uDust;
  uniform float uOpaque;
  uniform float uTime;
  varying vec2 vUv;

  float hash(vec2 p) {
    return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
  }

  float luma(vec3 c) {
    return dot(c, vec3(0.2126, 0.7152, 0.0722));
  }

  float glyph(float index, vec2 f) {
    float u = (index + (1.0 - uAspect) * 0.5 + f.x * uAspect) / uCount;
    return texture2D(uGlyphs, vec2(u, f.y)).r;
  }

  void main() {
    vec2 g = vUv * uGrid;
    vec2 cell = floor(g);
    vec2 f = fract(g);
    vec4 c = texture2D(uScene, (cell + 0.5) / uGrid);
    vec4 s = texture2D(uScene, vUv);
    vec3 cellCol = c.rgb / max(c.a, 0.001);
    vec3 smoothCol = s.rgb / max(s.a, 0.001);

    vec2 d = (vUv - uLens.xy) * uRes;
    float lens = uLens.w * (1.0 - smoothstep(uLens.z * 0.62, uLens.z, length(d)));

    float jitter = (hash(cell * 0.73 + 4.1) - 0.5) * 0.24;
    float dens = clamp((1.0 - luma(cellCol)) * 1.2 + 0.16 + jitter, 0.0, 1.0);
    float flick = step(0.992, hash(cell + floor(uTime * 6.0)));
    float idx = clamp(floor(dens * (uCount - 1.0) + 0.5) + flick, 1.0, uCount - 1.0);
    float ga = glyph(idx, f) * smoothstep(0.02, 0.2, c.a);

    float light = smoothstep(0.3, 0.55, luma(cellCol));
    vec3 lighter = mix(cellCol, uPaper, 0.62);
    vec3 darker = mix(cellCol, uInk, 0.5);
    vec3 gcol = mix(mix(lighter, darker, light), cellCol, lens);

    float a1 = s.a * uBase * (1.0 - lens);
    float a2 = ga * mix(uAscii, 1.0, lens);
    float dust = uDust * step(0.86, hash(cell * 1.37)) * (1.0 - c.a);
    float a0 = glyph(1.0 + step(0.97, hash(cell)), f) * dust;

    vec3 rgb = uInk * a0;
    float a = a0;
    rgb = smoothCol * a1 + rgb * (1.0 - a1);
    a = a1 + a * (1.0 - a1);
    rgb = gcol * a2 + rgb * (1.0 - a2);
    a = a2 + a * (1.0 - a2);
    rgb += uPaper * (1.0 - a) * uOpaque;
    a = mix(a, 1.0, uOpaque);
    gl_FragColor = vec4(rgb, a);
  }
`;

// Renders any scene into a small target, then draws it as gradient ASCII.
export function createAsciiPass(renderer, options = {}) {
  const cell = options.cell ?? 11;
  const quality = options.quality ?? 2;
  const target = new THREE.WebGLRenderTarget(4, 4, {
    minFilter: THREE.LinearFilter,
    magFilter: THREE.LinearFilter,
    depthBuffer: true,
  });
  const atlasCanvas = document.createElement("canvas");
  const atlas = new THREE.CanvasTexture(atlasCanvas);
  atlas.minFilter = THREE.LinearFilter;
  atlas.magFilter = THREE.LinearFilter;
  atlas.generateMipmaps = false;
  let atlasCell = 0;

  const uniforms = {
    uScene: { value: target.texture },
    uGlyphs: { value: atlas },
    uGrid: { value: new THREE.Vector2(1, 1) },
    uRes: { value: new THREE.Vector2(1, 1) },
    uCount: { value: RAMP.length },
    uAspect: { value: ASPECT },
    uPaper: { value: cssColor("--paper", "#F2F0E6") },
    uInk: { value: cssColor("--ink", "#0B1D13") },
    uLens: { value: new THREE.Vector4(0.5, 0.5, 120, 0) },
    uAscii: { value: options.ascii ?? 0.55 },
    uBase: { value: options.base ?? 1 },
    uDust: { value: options.dust ?? 0 },
    uOpaque: { value: options.opaque ? 1 : 0 },
    uTime: { value: 0 },
  };
  const material = new THREE.ShaderMaterial({
    vertexShader: vertex,
    fragmentShader: fragment,
    uniforms,
    depthTest: false,
    depthWrite: false,
    transparent: !options.opaque,
    premultipliedAlpha: true,
    blending: THREE.NoBlending,
  });
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), material);
  quad.frustumCulled = false;
  const screen = new THREE.Scene();
  screen.add(quad);
  const screenCam = new THREE.Camera();

  function redrawAtlas(cellPx) {
    atlasCell = cellPx;
    drawAtlas(atlasCanvas, cellPx);
    atlas.needsUpdate = true;
  }

  // Grid and target follow the canvas size in CSS pixels.
  function resize(width, height) {
    const ratio = renderer.getPixelRatio();
    const rows = Math.max(4, Math.floor(height / cell));
    const cols = Math.max(4, Math.floor(width / (cell * ASPECT)));
    uniforms.uGrid.value.set(cols, rows);
    uniforms.uRes.value.set(width * ratio, height * ratio);
    target.setSize(cols * quality, rows * quality);
    const cellPx = (height / rows) * ratio;
    if (Math.abs(cellPx - atlasCell) > 0.5) {
      redrawAtlas(cellPx);
    }
    return { cols, rows, scale: (cols * quality) / width };
  }

  function render(scene, camera, seconds) {
    uniforms.uTime.value = seconds;
    renderer.setRenderTarget(target);
    renderer.setClearColor(0x000000, 0);
    renderer.clear(true, true, true);
    renderer.render(scene, camera);
    renderer.setRenderTarget(null);
    renderer.render(screen, screenCam);
  }

  // Sets the lens centre from client coordinates over the canvas.
  function lensAt(canvas, clientX, clientY, radius, strength) {
    const rect = canvas.getBoundingClientRect();
    const ratio = renderer.getPixelRatio();
    const x = (clientX - rect.left) / rect.width;
    const y = 1 - (clientY - rect.top) / rect.height;
    uniforms.uLens.value.set(x, y, radius * ratio, strength);
  }

  document.fonts?.load(`700 20px "Martian Mono"`).then(() => redrawAtlas(atlasCell || cell * 2));

  return {
    uniforms,
    resize,
    render,
    lensAt,
    dispose() {
      target.dispose();
      atlas.dispose();
      material.dispose();
    },
  };
}
