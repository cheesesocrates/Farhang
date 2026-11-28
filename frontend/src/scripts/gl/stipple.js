import * as THREE from "three";

// Shared fragment: a round, anti-aliased dot. No glow, no additive blend.
export const stippleFragment = /* glsl */ `
  precision highp float;
  uniform vec3 uInk;
  uniform vec3 uInkFlip;
  uniform vec3 uAccent;
  uniform vec3 uSig;
  uniform vec3 uSigFlip;
  uniform float uOpacity;
  uniform vec2 uSeam;
  uniform float uSeamAxis;
  varying float vAccent;
  varying float vSig;
  varying float vAlpha;

  void main() {
    vec2 c = gl_PointCoord - 0.5;
    float d = length(c);
    float aa = fwidth(d) * 1.2;
    float a = 1.0 - smoothstep(0.5 - aa, 0.5, d);
    if (a <= 0.01) {
      discard;
    }
    float pos = mix(gl_FragCoord.x, gl_FragCoord.y, uSeamAxis);
    float s = step(uSeam.x, pos);
    float side = uSeam.y > 1.5 ? 1.0 - s : s * uSeam.y;
    vec3 ink = mix(uInk, uInkFlip, side);
    vec3 sig = mix(uSig, uSigFlip, side);
    vec3 col = mix(mix(ink, sig, vSig), uAccent, vAccent);
    gl_FragColor = vec4(col, a * vAlpha * uOpacity);
  }
`;

// Reads a CSS hex token as raw sRGB, so dots match the CSS exactly.
export function cssColor(name, fallback) {
  const style = getComputedStyle(document.documentElement);
  const hex = (style.getPropertyValue(name).trim() || fallback).replace("#", "");
  const r = parseInt(hex.slice(0, 2), 16) / 255;
  const g = parseInt(hex.slice(2, 4), 16) / 255;
  const b = parseInt(hex.slice(4, 6), 16) / 255;
  return new THREE.Vector3(r, g, b);
}

// Base uniforms every stipple material needs.
export function stippleUniforms() {
  return {
    uTime: { value: 0 },
    uPixelRatio: { value: 1 },
    uInk: { value: cssColor("--ink", "#0E1C15") },
    uInkFlip: { value: cssColor("--paper", "#F1EEE3") },
    uAccent: { value: cssColor("--rubric", "#B3261E") },
    uSig: { value: cssColor("--sig", "#00A651") },
    uSigFlip: { value: cssColor("--sig-on-ink", "#21C46B") },
    uOpacity: { value: 1 },
    uSeam: { value: new THREE.Vector2(0, 0) },
    uSeamAxis: { value: 0 },
    uLight: { value: new THREE.Vector3(-0.45, 0.65, 0.62).normalize() },
    uSizeMin: { value: 1.1 },
    uSizeMax: { value: 3.4 },
  };
}

// True when the visitor asked the OS for less motion.
export function prefersReducedMotion() {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

// Creates a transparent renderer bound to an existing canvas.
export function createRenderer(canvas) {
  const renderer = new THREE.WebGLRenderer({
    canvas,
    antialias: false,
    alpha: true,
    powerPreference: "high-performance",
  });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setClearColor(0x000000, 0);
  return renderer;
}

// Runs render() only while the canvas is on screen.
export function visibilityLoop(canvas, render) {
  let visible = false;
  let frame = 0;
  const tick = (now) => {
    render(now / 1000);
    if (visible) {
      frame = requestAnimationFrame(tick);
    }
  };
  const io = new IntersectionObserver((entries) => {
    const wasVisible = visible;
    visible = entries[0].isIntersecting;
    if (visible && !wasVisible) {
      frame = requestAnimationFrame(tick);
    }
    if (!visible) {
      cancelAnimationFrame(frame);
    }
  });
  io.observe(canvas);
  return () => {
    io.disconnect();
    cancelAnimationFrame(frame);
  };
}
