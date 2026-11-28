import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { SplitText } from "gsap/SplitText";
import { ScrambleTextPlugin } from "gsap/ScrambleTextPlugin";
import { createSilk } from "./gl/silk.js";
import { createMorph } from "./gl/morph.js";
import { prefersReducedMotion } from "./gl/stipple.js";
import { magnets, mastOnScroll, navTracker, fontsSettled } from "./motion.js";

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

// Hero headline: letters fly in as ASCII noise and assemble into words.
function heroText(silk, reduced) {
  const title = $("[data-hero-title]");
  const mark = $("[data-mark]");
  if (!title || reduced) {
    return;
  }
  const split = SplitText.create(title, { type: "words,chars", charsClass: "ch" });
  const chars = split.chars;
  const letters = chars.map((ch) => ch.textContent);
  const order = gsap.utils.shuffle(chars.map((_, i) => i));
  const rand = gsap.utils.random;
  mark.style.setProperty("--mark", "0");

  const tl = gsap.timeline({ delay: 0.3 });
  if (silk) {
    tl.fromTo(silk.uniforms.uDrop, { value: 0 }, { value: 1, duration: 2.8, ease: "power2.inOut" }, 0);
    tl.fromTo(silk.uniforms.uAmp, { value: 2.2 }, { value: 1, duration: 3.4, ease: "power3.out" }, 0);
  }
  tl.from(".mast", { yPercent: -180, duration: 1.2, ease: "expo.out" }, 0.2);
  chars.forEach((ch, i) => {
    const at = 0.35 + order[i] * 0.045;
    ch.textContent = CHARS[1 + Math.floor(Math.random() * (CHARS.length - 1))];
    tl.fromTo(
      ch,
      {
        x: () => rand(-0.5, 0.5) * window.innerWidth,
        y: () => rand(-0.75, 0.15) * window.innerHeight,
        z: () => rand(-500, 300),
        rotation: () => rand(-180, 180),
        rotationX: () => rand(-120, 120),
        scale: () => rand(0.3, 2.4),
        transformPerspective: 700,
        autoAlpha: 0,
        filter: "blur(14px)",
        "--w": 100,
      },
      {
        x: 0,
        y: 0,
        z: 0,
        rotation: 0,
        rotationX: 0,
        scale: 1,
        autoAlpha: 1,
        filter: "blur(0px)",
        "--w": 900,
        duration: 1.9,
        ease: "expo.out",
      },
      at,
    );
    tl.to(ch, { duration: 1.3, scrambleText: { text: letters[i], chars: CHARS, speed: 0.5 } }, at + 0.1);
  });
  const land = tl.duration();
  tl.call(
    () => {
      const box = title.getBoundingClientRect();
      silk?.ripple(box.left + box.width / 2, box.top + box.height / 2, 0.7);
    },
    null,
    land - 0.35,
  );
  tl.fromTo(
    title,
    { scaleY: 1.14, scaleX: 0.97 },
    { scaleY: 1, scaleX: 1, duration: 1.1, ease: "elastic.out(1, 0.35)" },
    land - 0.35,
  );
  tl.to(mark, { "--mark": 1, duration: 0.9, ease: "expo.inOut" }, land - 0.1);
  tl.from(".hero-foot > *", { y: 36, autoAlpha: 0, duration: 1, stagger: 0.12, ease: "expo.out" }, land);
  tl.call(
    () => {
      gsap.set(chars, { clearProps: "filter" });
      heroIdle(chars);
      heroScatter(chars, mark);
    },
    null,
    land + 0.5,
  );
}

// Letters thin out near the cursor; a weight wave runs while it rests.
function heroIdle(chars) {
  const weight = chars.map((ch) => gsap.quickTo(ch, "--w", { duration: 0.6, ease: "power3.out" }));
  const lift = chars.map((ch) => gsap.quickTo(ch, "--lift", { duration: 0.6, ease: "power3.out" }));
  const pointer = { x: -9999, y: -9999, at: -1e9 };
  let frame = 0;

  function apply() {
    frame = 0;
    const radius = Math.max(120, window.innerWidth * 0.1);
    chars.forEach((ch, i) => {
      const box = ch.getBoundingClientRect();
      const dx = pointer.x - (box.left + box.width / 2);
      const dy = pointer.y - (box.top + box.height / 2);
      const f = Math.exp(-(dx * dx + dy * dy) / (radius * radius));
      weight[i](900 - 780 * f);
      lift[i](f * 16);
    });
  }

  if (window.matchMedia("(hover: hover)").matches) {
    window.addEventListener(
      "pointermove",
      (event) => {
        pointer.x = event.clientX;
        pointer.y = event.clientY;
        pointer.at = performance.now();
        if (!frame) {
          frame = requestAnimationFrame(apply);
        }
      },
      { passive: true },
    );
  }

  function wave() {
    const resting = performance.now() - pointer.at > 2500;
    const onScreen = window.scrollY < window.innerHeight * 0.6;
    if (resting && onScreen) {
      gsap.to(chars, {
        "--w": 150,
        duration: 0.5,
        ease: "sine.inOut",
        yoyo: true,
        repeat: 1,
        stagger: { each: 0.05, from: "start" },
      });
    }
    gsap.delayedCall(5.5, wave);
  }

  gsap.delayedCall(1.2, wave);
}

// Scrolling away blows the headline apart.
function heroScatter(chars, mark) {
  const rand = gsap.utils.random;
  const tl = gsap.timeline({
    scrollTrigger: { trigger: ".hero", start: "top top", end: "bottom top", scrub: 0.6 },
  });
  tl.to(
    chars,
    {
      y: () => -rand(140, 560),
      x: () => rand(-180, 180),
      rotation: () => rand(-60, 60),
      autoAlpha: 0,
      ease: "power1.in",
      stagger: { each: 0.012, from: "random" },
    },
    0,
  );
  tl.to(mark, { "--mark": 0, ease: "power1.in" }, 0);
  tl.to(".hero-foot", { y: -80, autoAlpha: 0, ease: "power1.in" }, 0);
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
      value: 0.7,
      ease: "none",
      scrollTrigger: { trigger: statement, start: "top bottom", end: "top top", scrub: true },
    });
    $("[data-flood]").addEventListener("pointerdown", (event) => {
      silk.ripple(event.clientX, event.clientY, 0.45);
    });
  }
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
  let silk = null;
  try {
    silk = createSilk($("[data-silk]"));
  } catch (error) {
    $("[data-flood]").classList.add("no-gl");
    $("[data-silk]").remove();
  }
  heroText(silk, reduced);
  flood(silk, reduced);
  headings(reduced);
  pipeline(reduced);
  routes(reduced);
  packs(reduced);
  measured(reduced);
  cta(reduced);
  magnets(reduced);
  mastOnScroll(reduced);
  navTracker(reduced);
  ScrollTrigger.refresh();
}
