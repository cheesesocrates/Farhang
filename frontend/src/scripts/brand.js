import { gsap } from "gsap";

const RAMP = " .:-=+*#%@";

// The brand mark breathes through the ASCII ramp, faster under the pointer.
export function brandMark() {
  const glyph = document.querySelector("[data-brand-glyph]");
  if (!glyph) {
    return;
  }
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    return;
  }
  const brand = glyph.closest(".brand");
  const mark = glyph.parentElement;
  const state = { t: 0, speed: 1 };
  let last = -1;
  brand.addEventListener("pointerenter", () => {
    gsap.to(state, { speed: 6, duration: 0.4 });
    gsap.to(mark, { rotate: "+=180", duration: 0.8, ease: "back.out(2)" });
  });
  brand.addEventListener("pointerleave", () => {
    gsap.to(state, { speed: 1, duration: 0.8 });
  });
  gsap.ticker.add((time, delta) => {
    state.t += (delta / 1000) * state.speed;
    const wave = Math.sin(state.t * 2.2) * 0.5 + 0.5;
    const k = 1 + Math.round(wave * (RAMP.length - 2));
    if (k !== last) {
      last = k;
      glyph.textContent = RAMP[k];
    }
  });
}
