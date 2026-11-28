import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";

gsap.registerPlugin(ScrollTrigger);

// Waits for webfonts (max 1.5 s) so text is measured with the real faces.
export function fontsSettled() {
  const timeout = new Promise((resolve) => setTimeout(resolve, 1500));
  return Promise.race([document.fonts.ready, timeout]);
}

// Buttons lean toward the pointer, then spring back.
export function magnets(reduced) {
  if (reduced || !window.matchMedia("(hover: hover)").matches) {
    return;
  }
  for (const el of document.querySelectorAll("[data-magnet]")) {
    const xTo = gsap.quickTo(el, "x", { duration: 0.6, ease: "power3.out" });
    const yTo = gsap.quickTo(el, "y", { duration: 0.6, ease: "power3.out" });
    el.addEventListener("pointermove", (event) => {
      const box = el.getBoundingClientRect();
      xTo((event.clientX - box.left - box.width / 2) * 0.3);
      yTo((event.clientY - box.top - box.height / 2) * 0.45);
    });
    el.addEventListener("pointerleave", () => {
      xTo(0);
      yTo(0);
    });
  }
}

// The floating masthead slides away going down and returns going up.
export function mastOnScroll(reduced) {
  const mast = document.querySelector(".mast.is-float");
  if (!mast || reduced) {
    return;
  }
  let hidden = false;
  ScrollTrigger.create({
    start: 0,
    end: "max",
    onUpdate(self) {
      const hide = self.direction === 1 && self.scroll() > 240;
      if (hide === hidden) {
        return;
      }
      hidden = hide;
      gsap.to(mast, { yPercent: hide ? -180 : 0, duration: 0.6, ease: "power3.out", overwrite: "auto" });
    },
  });
}
