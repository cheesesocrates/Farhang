import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { SplitText } from "gsap/SplitText";
import { ScrambleTextPlugin } from "gsap/ScrambleTextPlugin";
import { createSilk } from "./gl/silk.js";
import { createMorph } from "./gl/morph.js";
import { prefersReducedMotion } from "./gl/stipple.js";
import { magnets, mastOnScroll, fontsSettled } from "./motion.js";

gsap.registerPlugin(ScrollTrigger, SplitText, ScrambleTextPlugin);

const CHARS = ".:-=+*#%@";
const DIGITS = "0123456789";
const HOLD = 0.2;

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

function readJson(id) {
  return JSON.parse(document.getElementById(id).textContent);
}

// Sticky offsets follow the real masthead height.
function syncMast() {
  const mast = $(".mast");
  const height = mast ? mast.offsetHeight + 24 : 80;
  document.documentElement.style.setProperty("--mast-h", height + "px");
  return height;
}

// Opening: the curtain pours down, then the headline rises letter by letter.
function intro(silk, reduced) {
  const title = $(".hero-title");
  if (reduced) {
    return;
  }
  const split = SplitText.create(title, {
    type: "lines,chars",
    mask: "lines",
    linesClass: "ln",
    ignore: "[data-pill]",
  });
  const tl = gsap.timeline({ defaults: { ease: "expo.out" } });
  if (silk) {
    tl.fromTo(silk.uniforms.uDrop, { value: 0 }, { value: 1, duration: 2.8, ease: "power2.inOut" }, 0);
    tl.fromTo(silk.uniforms.uAmp, { value: 2.2 }, { value: 1, duration: 3.4, ease: "power3.out" }, 0);
  }
  tl.from(".mast", { yPercent: -180, duration: 1.2 }, 0.5);
  const kicker = $("[data-scramble]");
  const kickerText = kicker.textContent;
  kicker.textContent = "";
  tl.to(kicker, { duration: 1.2, scrambleText: { text: kickerText, chars: CHARS, revealDelay: 0.3 } }, 0.6);
  tl.from(split.chars, { yPercent: 120, rotate: 10, duration: 1.3, stagger: 0.022 }, 0.8);
  tl.from("[data-pill]", { scale: 0, rotate: -14, duration: 1, ease: "back.out(2.2)" }, 1.4);
  tl.from(".hero-foot > *", { y: 30, autoAlpha: 0, duration: 1, stagger: 0.12 }, 1.5);
  tl.from(".hero-hint", { autoAlpha: 0, duration: 1 }, 2.2);
  return tl;
}

// The pill in the headline respells one real word at a time.
function pillLoop(silk, pairs, reduced) {
  const pill = $("[data-pill]");
  if (!pill || reduced || pairs.length < 2) {
    return;
  }
  const raw = $("[data-pill-raw]", pill);
  const norm = $("[data-pill-norm]", pill);
  let index = 0;
  let live = true;

  ScrollTrigger.create({
    trigger: ".hero",
    start: "top top",
    end: "bottom top",
    onToggle(self) {
      live = self.isActive;
    },
  });

  function step() {
    if (!live) {
      gsap.delayedCall(1, step);
      return;
    }
    index = (index + 1) % pairs.length;
    const pair = pairs[index];
    const tl = gsap.timeline({ onComplete: () => gsap.delayedCall(1.4, step) });
    tl.to(norm, { autoAlpha: 0.2, duration: 0.3 }, 0);
    tl.to(raw, { duration: 0.7, scrambleText: { text: pair.raw, chars: CHARS, speed: 0.5 } }, 0);
    tl.to(norm, { duration: 0.8, autoAlpha: 1, scrambleText: { text: pair.norm, chars: CHARS, revealDelay: 0.25 } }, 0.55);
    tl.call(
      () => {
        const box = pill.getBoundingClientRect();
        silk?.ripple(box.left + box.width / 2, box.top + box.height / 2, 0.3);
      },
      null,
      1.1,
    );
    tl.to(pill, { scale: 1.07, duration: 0.14, yoyo: true, repeat: 1, ease: "power2.out" }, 1.1);
  }

  gsap.delayedCall(3.6, step);
}

// Top-right ticker: a masked real message, typed, then its result.
function tickerLoop(tickers, reduced) {
  const msg = $("[data-ticker-msg]");
  const out = $("[data-ticker-out]");
  if (!msg || !tickers.length) {
    return;
  }
  const line = (s) => `${s.intent} · ${s.confidence} → ${s.route}`;
  if (reduced) {
    msg.textContent = `> ${tickers[0].text}`;
    out.textContent = line(tickers[0]);
    out.dataset.urgent = String(tickers[0].urgent);
    return;
  }
  let index = 0;

  function next() {
    const s = tickers[index % tickers.length];
    index++;
    out.textContent = "";
    out.dataset.urgent = String(s.urgent);
    const typed = { n: 0 };
    const tl = gsap.timeline({ onComplete: () => gsap.delayedCall(3.4, next) });
    tl.to(typed, {
      n: s.text.length,
      duration: s.text.length * 0.024,
      ease: "none",
      onUpdate() {
        msg.textContent = `> ${s.text.slice(0, Math.round(typed.n))}▌`;
      },
    });
    tl.call(() => {
      msg.textContent = `> ${s.text}`;
    });
    tl.to(out, { duration: 0.9, scrambleText: { text: line(s), chars: CHARS } }, "+=0.25");
  }

  gsap.delayedCall(2.4, next);
}

// Scrolling into the statement floods the screen with the curtain.
function flood(silk, reduced) {
  const statement = $(".statement");
  if (!statement) {
    return;
  }
  if (silk) {
    const proxy = { v: 0 };
    gsap.to(proxy, {
      v: 1,
      ease: "none",
      onUpdate: () => silk.setFlood(proxy.v),
      scrollTrigger: { trigger: statement, start: "top bottom", end: "top top", scrub: reduced ? true : 0.9 },
    });
    gsap.to(silk.ascii.uAscii, {
      value: 0.75,
      ease: "none",
      scrollTrigger: { trigger: statement, start: "top bottom", end: "top top", scrub: true },
    });
    $("[data-flood]").addEventListener("pointerdown", (event) => {
      silk.ripple(event.clientX, event.clientY, 0.45);
    });
  }
  gsap.to(".hero-hint", {
    autoAlpha: 0,
    scrollTrigger: { trigger: ".hero", start: "top top", end: "20% top", scrub: true },
  });
  if (reduced) {
    return;
  }

  const title = $("[data-fill]");
  const split = SplitText.create(title, { type: "words" });
  gsap.fromTo(
    split.words,
    { opacity: 0.12, filter: "blur(8px)", y: 20 },
    {
      opacity: 1,
      filter: "blur(0px)",
      y: 0,
      stagger: 0.12,
      ease: "power2.out",
      scrollTrigger: { trigger: title, start: "top 85%", end: "bottom 50%", scrub: 0.6 },
    },
  );
  gsap.from(".variant", {
    scale: 0.4,
    autoAlpha: 0,
    y: 30,
    rotate: () => gsap.utils.random(-14, 14),
    duration: 0.9,
    stagger: 0.06,
    ease: "back.out(2.4)",
    scrollTrigger: { trigger: ".variants", start: "top 88%", once: true },
  });
  gsap.from(".harms", {
    clipPath: "inset(0 100% 0 0)",
    duration: 1.4,
    ease: "expo.inOut",
    scrollTrigger: { trigger: ".harms", start: "top 90%", once: true },
  });
  gsap.from(".harms li", {
    y: 40,
    autoAlpha: 0,
    duration: 1,
    stagger: 0.1,
    ease: "expo.out",
    scrollTrigger: { trigger: ".harms", start: "top 90%", once: true },
  });

  // Hovering any spelling scrambles it into the canonical form and back.
  const canon = $(".variant.is-canon")?.textContent ?? "paise";
  for (const chip of $$(".variant:not(.is-canon)")) {
    const own = chip.textContent;
    chip.addEventListener("pointerenter", () => {
      gsap.to(chip, { duration: 0.5, scrambleText: { text: canon, chars: CHARS }, backgroundColor: "#C6F24E" });
    });
    chip.addEventListener("pointerleave", () => {
      gsap.to(chip, { duration: 0.5, scrambleText: { text: own, chars: CHARS }, backgroundColor: "#F2F0E6" });
    });
  }
}

// Holds each stage still for a while, then morphs to the next.
function plateau(raw) {
  const i = Math.floor(raw);
  const f = raw - i;
  const moving = Math.min(1, Math.max(0, (f - HOLD) / (1 - 2 * HOLD)));
  return i + moving;
}

function pipeline(reduced) {
  const section = document.getElementById("pipeline");
  if (!section) {
    return;
  }
  const canvas = $("[data-morph]", section);
  let morph = null;
  try {
    morph = createMorph(canvas, readJson("morph-data"));
  } catch (error) {
    canvas.remove();
  }
  const stages = $$(".stage", section);
  const rail = $$("[data-rail] li", section);
  const railEl = $("[data-rail]", section);
  const names = stages.map((stage) => SplitText.create($(".stage-name", stage), { type: "chars", mask: "chars" }));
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
    const speed = reduced ? 0 : 1;
    gsap.killTweensOf([prev, next]);
    gsap.to(prev, { autoAlpha: 0, y: down ? -40 : 40, duration: 0.3 * speed, ease: "power2.in" });
    gsap.fromTo(next, { autoAlpha: 0, y: down ? 50 : -50 }, { autoAlpha: 1, y: 0, duration: 0.6 * speed, delay: 0.12 * speed, ease: "expo.out" });
    if (!reduced) {
      const number = $(".stage-n", next);
      number.textContent = $(".stage-n", prev).dataset.n;
      gsap.to(number, { duration: 0.7, delay: 0.1, scrambleText: { text: number.dataset.n, chars: DIGITS } });
      gsap.fromTo(names[i].chars, { yPercent: down ? 110 : -110 }, { yPercent: 0, duration: 0.8, stagger: 0.025, delay: 0.15, ease: "expo.out" });
      const inner = $$(".tok, .chip, .pairs li, .mask-chip, .redact, .bar", next);
      if (inner.length) {
        gsap.fromTo(inner, { autoAlpha: 0, y: 12 }, { autoAlpha: 1, y: 0, duration: 0.45, stagger: 0.025, delay: 0.25, ease: "power2.out" });
      }
    }
    rail[current].classList.remove("is-active");
    rail[i].classList.add("is-active");
    current = i;
  }

  for (const stage of stages) {
    const number = $(".stage-n", stage);
    number.dataset.n = number.textContent;
  }

  const trigger = ScrollTrigger.create({
    trigger: section,
    start: "top top",
    end: "bottom bottom",
    onUpdate(self) {
      target = plateau(self.progress * last);
      railEl.style.setProperty("--progress", self.progress.toFixed(4));
    },
  });

  gsap.ticker.add(() => {
    value += (target - value) * (reduced ? 1 : 0.085);
    if (morph) {
      morph.setStage(value);
    }
    show(Math.min(last, Math.round(target)));
  });

  for (const button of $$("[data-goto]", section)) {
    button.addEventListener("click", () => {
      const i = Number(button.dataset.goto);
      const span = trigger.end - trigger.start;
      const top = trigger.start + (i / last) * span + 2;
      window.scrollTo({ top, behavior: reduced ? "auto" : "smooth" });
    });
  }
}

// Route rows: slide in, open on demand, letters jump on hover.
function routes(reduced) {
  const rows = $$(".route-row");
  for (const row of rows) {
    const button = $(".route-toggle", row);
    const detail = $(".route-detail", row);
    const split = SplitText.create($(".route-name", row), { type: "chars" });
    button.addEventListener("click", () => {
      const open = row.dataset.open !== "true";
      row.dataset.open = String(open);
      button.setAttribute("aria-expanded", String(open));
      gsap.killTweensOf(detail);
      if (reduced) {
        detail.style.height = open ? "auto" : "0px";
        ScrollTrigger.refresh();
        return;
      }
      if (open) {
        gsap.fromTo(detail, { height: 0 }, { height: "auto", duration: 0.8, ease: "expo.out", onComplete: () => ScrollTrigger.refresh() });
        gsap.from($$(".route-inner > *", row), { y: 24, autoAlpha: 0, duration: 0.7, stagger: 0.07, delay: 0.1, ease: "power3.out" });
      } else {
        gsap.fromTo(detail, { height: detail.offsetHeight }, { height: 0, duration: 0.5, ease: "power3.inOut", onComplete: () => ScrollTrigger.refresh() });
      }
    });
    if (!reduced) {
      button.addEventListener("pointerenter", () => {
        gsap.fromTo(split.chars, { yPercent: 0 }, { yPercent: -14, duration: 0.18, stagger: 0.025, yoyo: true, repeat: 1, ease: "power2.out" });
      });
    }
  }
  if (reduced) {
    return;
  }
  gsap.from(rows, {
    x: -90,
    autoAlpha: 0,
    duration: 1.1,
    stagger: 0.14,
    ease: "expo.out",
    scrollTrigger: { trigger: ".route-list", start: "top 82%", once: true },
  });
}

function packs(reduced) {
  if (reduced) {
    return;
  }
  gsap.from(".pack-col", {
    y: 60,
    autoAlpha: 0,
    duration: 1.1,
    stagger: 0.15,
    ease: "expo.out",
    scrollTrigger: { trigger: ".pack-compare", start: "top 82%", once: true },
  });
  gsap.from(".pack-chips .chip", {
    scale: 0.4,
    autoAlpha: 0,
    duration: 0.7,
    stagger: 0.05,
    delay: 0.4,
    ease: "back.out(2.6)",
    scrollTrigger: { trigger: ".pack-compare", start: "top 82%", once: true },
  });
  gsap.fromTo('.pack-chips .chip[data-shared="true"]', { scale: 1 }, {
    scale: 1.08,
    immediateRender: false,
    delay: 1.4,
    duration: 0.45,
    yoyo: true,
    repeat: -1,
    repeatDelay: 1.1,
    ease: "power2.inOut",
    scrollTrigger: { trigger: ".pack-compare", start: "top bottom", end: "bottom top", toggleActions: "play pause resume pause" },
  });
}

// Counts the total up and fills the ASCII bars one block at a time.
function measured(reduced) {
  const number = $("[data-count]");
  if (!number || reduced) {
    return;
  }
  const total = Number(number.dataset.count);
  const counter = { v: 0 };
  gsap.to(counter, {
    v: total,
    duration: 2.4,
    ease: "expo.out",
    onUpdate: () => {
      number.textContent = counter.v.toFixed(3);
    },
    scrollTrigger: { trigger: number, start: "top 88%", once: true },
  });
  const bars = $$(".ascii-bars .b");
  bars.forEach((bar, i) => {
    const rest = $(".b-rest", bar);
    const filled = Number(bar.dataset.n);
    const width = filled + rest.textContent.length;
    const fill = { k: 0 };
    const draw = () => {
      const k = Math.round(fill.k);
      bar.firstChild.nodeValue = "█".repeat(k);
      rest.textContent = "░".repeat(width - k);
    };
    draw();
    gsap.to(fill, {
      k: filled,
      duration: 1.4,
      delay: i * 0.08,
      ease: "power3.out",
      onUpdate: draw,
      scrollTrigger: { trigger: ".ascii-bars", start: "top 85%", once: true },
    });
  });
}

// The closing line slides with the scroll and leans with its speed.
function cta(reduced) {
  const track = $("[data-marquee]");
  if (!track || reduced) {
    return;
  }
  gsap.fromTo(
    track,
    { xPercent: 0 },
    { xPercent: -40, ease: "none", scrollTrigger: { trigger: ".cta", start: "top bottom", end: "bottom top", scrub: 0.8 } },
  );
  const skewTo = gsap.quickTo(track, "skewX", { duration: 0.5, ease: "power3.out" });
  let settle = null;
  ScrollTrigger.create({
    trigger: ".cta",
    start: "top bottom",
    end: "bottom top",
    onUpdate(self) {
      skewTo(gsap.utils.clamp(-14, 14, self.getVelocity() / -160));
      settle?.kill();
      settle = gsap.delayedCall(0.12, () => skewTo(0));
    },
  });
  gsap.from(".cta-btn", {
    scale: 0.6,
    autoAlpha: 0,
    duration: 1,
    ease: "back.out(2)",
    scrollTrigger: { trigger: ".cta", start: "top 70%", once: true },
  });
}

// Section titles rise letter by letter.
function headings(reduced) {
  if (reduced) {
    return;
  }
  for (const heading of $$(".h2")) {
    const split = SplitText.create(heading, { type: "lines,chars", mask: "lines", linesClass: "ln" });
    gsap.from(split.chars, {
      yPercent: 115,
      rotate: 8,
      duration: 1.1,
      stagger: 0.014,
      ease: "expo.out",
      scrollTrigger: { trigger: heading, start: "top 86%", once: true },
    });
  }
}

export async function initLanding() {
  const reduced = prefersReducedMotion();
  await fontsSettled();
  syncMast();
  const data = readJson("hero-data");
  let silk = null;
  try {
    silk = createSilk($("[data-silk]"));
  } catch (error) {
    $("[data-flood]").classList.add("no-gl");
    $("[data-silk]").remove();
  }
  intro(silk, reduced);
  pillLoop(silk, data.pairs, reduced);
  tickerLoop(data.tickers, reduced);
  flood(silk, reduced);
  headings(reduced);
  pipeline(reduced);
  routes(reduced);
  packs(reduced);
  measured(reduced);
  cta(reduced);
  magnets(reduced);
  mastOnScroll(reduced);
  ScrollTrigger.refresh();
}
