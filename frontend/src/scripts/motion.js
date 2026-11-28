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

// Nav: an ink pill follows the hovered link, else the section in view.
export function navTracker(reduced) {
  const nav = document.querySelector("[data-nav]");
  if (!nav) {
    return;
  }
  const blob = nav.querySelector("[data-nav-blob]");
  const links = [...nav.querySelectorAll("[data-nav-link]")];
  let active = null;
  let hovered = null;

  function moveTo(link) {
    for (const item of links) {
      item.classList.toggle("is-on", item === link);
    }
    // overwrite kills the last move, so an old tween can't revive the pill
    if (!link) {
      gsap.to(blob, { autoAlpha: 0, scale: 0.8, duration: 0.25, ease: "power2.out", overwrite: true });
      return;
    }
    gsap.to(blob, {
      x: link.offsetLeft,
      width: link.offsetWidth,
      autoAlpha: 1,
      scale: 1,
      duration: reduced ? 0 : 0.45,
      ease: "expo.out",
      overwrite: true,
    });
  }

  for (const link of links) {
    link.addEventListener("pointerenter", () => {
      hovered = link;
      moveTo(link);
    });
    link.addEventListener("pointerleave", () => {
      hovered = null;
      moveTo(active);
    });
    const target = document.querySelector(link.getAttribute("href"));
    if (!target) {
      continue;
    }
    ScrollTrigger.create({
      trigger: target,
      start: "top 55%",
      end: "bottom 55%",
      onToggle(self) {
        if (self.isActive) {
          active = link;
        } else if (active === link) {
          active = null;
        }
        if (!hovered) {
          moveTo(active);
        }
      },
    });
  }

  const progress = document.querySelector("[data-progress]");
  if (progress) {
    ScrollTrigger.create({
      start: 0,
      end: "max",
      onUpdate(self) {
        progress.style.setProperty("--p", self.progress.toFixed(4));
      },
    });
  }
}
