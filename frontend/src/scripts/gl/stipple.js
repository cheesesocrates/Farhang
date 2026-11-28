// Shared WebGL helpers: CSS colours, renderer, visibility-gated loop.
import * as THREE from "three";

// Reads a CSS hex token as raw sRGB, so dots match the CSS exactly.
export function cssColor(name, fallback) {
  const style = getComputedStyle(document.documentElement);
  const hex = (style.getPropertyValue(name).trim() || fallback).replace("#", "");
  const r = parseInt(hex.slice(0, 2), 16) / 255;
  const g = parseInt(hex.slice(2, 4), 16) / 255;
  const b = parseInt(hex.slice(4, 6), 16) / 255;
  return new THREE.Vector3(r, g, b);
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
