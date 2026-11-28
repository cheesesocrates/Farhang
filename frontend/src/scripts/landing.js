import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { SplitText } from "gsap/SplitText";
import { createMembrane } from "./gl/membrane.js";
import { createMorph } from "./gl/morph.js";
import { prefersReducedMotion } from "./gl/stipple.js";

gsap.registerPlugin(ScrollTrigger, SplitText);

const HOLD = 0.2;

function readJson(id) {
  return JSON.parse(document.getElementById(id).textContent);
}

// Keeps the sticky offset equal to the real masthead height.
function syncMast() {
  const mast = document.querySelector(".mast");
  const height = mast ? mast.offsetHeight : 70;
  document.documentElement.style.setProperty("--mast-h", height + "px");
  return height;
}

function intro(reduced) {
  const title = document.querySelector("[data-split]");
  if (reduced || !title) {
    return;
  }
  const split = SplitText.create(title, { type: "lines,words", mask: "lines", linesClass: "ln" });
  const tl = gsap.timeline({ defaults: { ease: "expo.out" } });
  tl.from(split.words, { yPercent: 115, duration: 1.2, stagger: 0.055 });
  tl.from(".hero-side > *", { autoAlpha: 0, y: 18, duration: 0.9, stagger: 0.1 }, 0.35);
  tl.from(".plate", { clipPath: "inset(0 0 100% 0)", duration: 1.3, ease: "power4.inOut" }, 0.1);
}

function chip(tok) {
  const el = document.createElement("span");
  el.className = "tok";
  el.dataset.lid = tok.lid;
  el.dataset.method = tok.method;
  const sup = document.createElement("sup");
  sup.textContent = tok.lid;
  const text = document.createElement("span");
  text.className = "tok-t";
  text.textContent = tok.norm;
  el.append(sup, text);
  return el;
}

// Fig. 1: words leave the human side, cross the layer, land normalised.
function heroPlate(reduced) {
  const plate = document.querySelector("[data-plate]");
  if (!plate) {
    return;
  }
  const samples = readJson("hero-data");
  const canvas = plate.querySelector("[data-membrane]");
  let membrane = null;
  try {
    membrane = createMembrane(canvas, plate);
  } catch (error) {
    canvas.remove();
  }
  const rawEl = plate.querySelector("[data-raw]");
  const normEl = plate.querySelector("[data-norm]");
  const flyers = plate.querySelector("[data-flyers]");
  const cap = plate.querySelector("[data-cap]");
  const field = (name) => plate.querySelector(`[data-f="${name}"]`);
  const dds = [field("intent"), field("urgency"), field("route")];
  let index = 0;
  let timeline = null;
  let visible = true;

  function fill(sample) {
    rawEl.replaceChildren();
    normEl.replaceChildren();
    flyers.replaceChildren();
    cap.textContent = `${sample.label} · ${sample.pack}`;
    const rawSpans = sample.tokens.map((tok) => {
      const span = document.createElement("span");
      span.className = "w";
      span.textContent = tok.raw;
      rawEl.append(span);
      return span;
    });
    const normSpans = sample.tokens.map((tok) => {
      const el = chip(tok);
      normEl.append(el);
      return el;
    });
    dds[0].textContent = `${sample.intent} · ${sample.confidence}`;
    dds[1].textContent = sample.urgency;
    dds[2].textContent = `${sample.route} · ${sample.reason}`;
    dds[1].dataset.urgent = String(sample.urgent);
    dds[2].dataset.urgent = String(sample.urgent);
    return { rawSpans, normSpans };
  }

  function play() {
    const sample = samples[index % samples.length];
    index++;
    if (timeline) {
      timeline.kill();
    }
    gsap.set([rawEl, normEl, dds], { autoAlpha: 1 });
    const { rawSpans, normSpans } = fill(sample);
    if (reduced) {
      return;
    }
    gsap.set(normSpans, { autoAlpha: 0 });
    gsap.set(dds, { autoAlpha: 0 });
    const box = plate.getBoundingClientRect();
    const vertical = membrane ? membrane.axis === 1 : box.width < 760;
    const rawSize = getComputedStyle(rawEl).fontSize;
    const tl = gsap.timeline({ onComplete: play, paused: !visible });
    tl.fromTo(
      rawSpans,
      { autoAlpha: 0, y: 16 },
      {
        autoAlpha: 1,
        y: () => gsap.utils.random(-5, 5),
        rotation: () => gsap.utils.random(-3, 3),
        duration: 0.7,
        stagger: 0.035,
        ease: "power3.out",
      },
    );
    const start = tl.duration() + 0.5;
    rawSpans.forEach((raw, i) => {
      const a = raw.getBoundingClientRect();
      const b = normSpans[i].getBoundingClientRect();
      const from = { x: a.left - box.left, y: a.top - box.top };
      const to = { x: b.left - box.left, y: b.top - box.top };
      const mid = vertical
        ? { x: (from.x + to.x) / 2, y: box.height / 2 - a.height / 2 }
        : { x: box.width / 2 - a.width / 2, y: (from.y + to.y) / 2 };
      const flyer = document.createElement("span");
      flyer.className = "flyer";
      flyer.style.fontSize = rawSize;
      flyer.textContent = raw.textContent;
      flyers.append(flyer);
      gsap.set(flyer, { x: from.x, y: from.y, autoAlpha: 0 });
      const t0 = start + i * 0.11;
      const cross = t0 + 0.7;
      tl.to(raw, { autoAlpha: 0.16, duration: 0.25 }, t0);
      tl.set(flyer, { autoAlpha: 1 }, t0);
      tl.to(flyer, { x: mid.x, y: mid.y, duration: 0.7, ease: "power2.in" }, t0);
      tl.call(
        () => {
          flyer.replaceChildren(normSpans[i].cloneNode(true));
          flyer.firstChild.style.opacity = "1";
          flyer.firstChild.style.visibility = "visible";
          flyer.classList.add("is-model", "on-ink");
          flyer.style.fontSize = "";
          if (membrane) {
            const now = plate.getBoundingClientRect();
            const cx = now.left + mid.x + a.width / 2;
            const cy = now.top + mid.y + a.height / 2;
            membrane.ripple(cx, cy, 0.16 + (i % 3) * 0.04);
          }
        },
        null,
        cross,
      );
      tl.to(flyer, { x: to.x, y: to.y, duration: 0.85, ease: "power3.out" }, cross);
      tl.set(normSpans[i], { autoAlpha: 1 }, cross + 0.85);
      tl.set(flyer, { autoAlpha: 0 }, cross + 0.86);
    });
    tl.to(dds, { autoAlpha: 1, duration: 0.5, stagger: 0.18, ease: "power2.out" }, "+=0.15");
    tl.to([rawEl, normEl, dds], { autoAlpha: 0, duration: 0.6, ease: "power2.in" }, "+=3.2");
    timeline = tl;
  }

  ScrollTrigger.create({
    trigger: plate,
    start: "top bottom",
    end: "bottom top",
    onToggle(self) {
      visible = self.isActive;
      if (!timeline) {
        return;
      }
      if (visible) {
        timeline.resume();
      } else {
        timeline.pause();
      }
    },
  });

  let resizeTimer = 0;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      index = Math.max(0, index - 1);
      play();
    }, 250);
  });

  play();
}

// Holds each stage still for a while, then morphs to the next.
function plateau(raw) {
  const i = Math.floor(raw);
  const f = raw - i;
  const moving = Math.min(1, Math.max(0, (f - HOLD) / (1 - 2 * HOLD)));
  return i + moving;
}

function pipeline(reduced, mastHeight) {
  const section = document.getElementById("pipeline");
  if (!section) {
    return;
  }
  const canvas = section.querySelector("[data-morph]");
  let morph = null;
  try {
    morph = createMorph(canvas, readJson("morph-data"));
  } catch (error) {
    canvas.remove();
  }
  const stages = [...section.querySelectorAll(".stage")];
  const rail = [...section.querySelectorAll("[data-rail] li")];
  const cap = section.querySelector("[data-stage-cap]");
  const last = stages.length - 1;
  let current = 0;
  let target = 0;
  let value = 0;
  rail[0].classList.add("is-active");

  function show(i) {
    if (i === current) {
      return;
    }
    const down = i > current;
    const prev = stages[current];
    const next = stages[i];
    gsap.killTweensOf([prev, next]);
    gsap.to(prev, { autoAlpha: 0, y: down ? -24 : 24, duration: reduced ? 0 : 0.3, ease: "power2.in" });
    gsap.fromTo(
      next,
      { autoAlpha: 0, y: down ? 28 : -28 },
      { autoAlpha: 1, y: 0, duration: reduced ? 0 : 0.55, delay: reduced ? 0 : 0.1, ease: "power3.out" },
    );
    const inner = next.querySelectorAll(".tok, .chip, .pairs li");
    if (inner.length && !reduced) {
      gsap.fromTo(
        inner,
        { autoAlpha: 0, y: 8 },
        { autoAlpha: 1, y: 0, duration: 0.4, stagger: 0.022, delay: 0.2, ease: "power2.out" },
      );
    }
    rail[current].classList.remove("is-active");
    rail[i].classList.add("is-active");
    const label = rail[i].querySelector("button").textContent.replace(/\s+/g, " ").trim();
    cap.textContent = label;
    current = i;
  }

  const trigger = ScrollTrigger.create({
    trigger: section,
    start: `top ${mastHeight}px`,
    end: "bottom bottom",
    onUpdate(self) {
      target = plateau(self.progress * last);
    },
  });

  gsap.ticker.add(() => {
    value += (target - value) * (reduced ? 1 : 0.085);
    if (morph) {
      morph.setStage(value);
    }
    show(Math.min(last, Math.round(target)));
  });

  for (const button of section.querySelectorAll("[data-goto]")) {
    button.addEventListener("click", () => {
      const i = Number(button.dataset.goto);
      const span = trigger.end - trigger.start;
      const top = trigger.start + (i / last) * span + 2;
      window.scrollTo({ top, behavior: reduced ? "auto" : "smooth" });
    });
  }
}

function reveals(reduced) {
  if (reduced) {
    return;
  }
  const selector = ".sec .h2, .sec .lede, .harms li, .entry, .route-card, .pack-col, .pack-stat, .bench-state, .timing li";
  const items = gsap.utils.toArray(selector);
  gsap.set(items, { autoAlpha: 0, y: 30 });
  ScrollTrigger.batch(items, {
    start: "top 88%",
    once: true,
    onEnter(batch) {
      gsap.to(batch, { autoAlpha: 1, y: 0, duration: 1, stagger: 0.08, ease: "expo.out" });
    },
  });
  for (const bar of gsap.utils.toArray(".timing .bar > i")) {
    gsap.from(bar, {
      scaleX: 0,
      transformOrigin: "left center",
      duration: 1.2,
      ease: "expo.out",
      scrollTrigger: { trigger: bar, start: "top 92%", once: true },
    });
  }
  const cta = document.querySelector(".cta .display");
  if (cta) {
    const split = SplitText.create(cta, { type: "lines,words", mask: "lines", linesClass: "ln" });
    gsap.from(split.words, {
      yPercent: 115,
      duration: 1.1,
      stagger: 0.05,
      ease: "expo.out",
      scrollTrigger: { trigger: cta, start: "top 85%", once: true },
    });
  }
}

// Waits for webfonts (max 1.5 s) so word positions are measured correctly.
function fontsSettled() {
  const timeout = new Promise((resolve) => setTimeout(resolve, 1500));
  return Promise.race([document.fonts.ready, timeout]);
}

export async function initLanding() {
  const reduced = prefersReducedMotion();
  await fontsSettled();
  const mastHeight = syncMast();
  intro(reduced);
  heroPlate(reduced);
  pipeline(reduced, mastHeight);
  reveals(reduced);
  ScrollTrigger.refresh();
}
