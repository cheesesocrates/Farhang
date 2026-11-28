import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";

gsap.registerPlugin(ScrollTrigger);

const SCRAMBLE = ".:-=+*#%@";

function hash(x, y) {
  const s = Math.sin(x * 127.1 + y * 311.7) * 43758.5453;
  return s - Math.floor(s);
}

function css(name, fallback) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback;
}

// Karakoram skyline: jagged ridges with one tall peak right of centre.
function farRidge(u) {
  let h = 0.5;
  h += 0.09 * Math.abs(Math.sin(u * 9.0 + 0.4));
  h += 0.05 * Math.abs(Math.sin(u * 23.0 + 1.3));
  h += 0.025 * Math.sin(u * 61.0);
  h += 0.36 * Math.exp(-Math.pow((u - 0.68) / 0.075, 2));
  h += 0.16 * Math.exp(-Math.pow((u - 0.8) / 0.05, 2));
  h += 0.14 * Math.exp(-Math.pow((u - 0.14) / 0.09, 2));
  return Math.min(0.96, h);
}

function midRidge(u) {
  return 0.4 + 0.05 * Math.sin(u * 5.0 + 1.0) + 0.03 * Math.sin(u * 13.0);
}

function ground(u) {
  return 0.34 + 0.012 * Math.sin(u * 7.0);
}

// Minar-e-Pakistan as a cell mask: platform, tapering shaft, balconies, cap.
function minar(col, row, base, cols, rows) {
  const cx = Math.round(cols * 0.22);
  const dx = col - cx;
  const height = Math.round(rows * 0.5);
  const up = base - row;
  if (up < 0 || up > height + 2) {
    return null;
  }
  const t = up / height;
  if (up <= 1) {
    return Math.abs(dx) <= 5 ? "=" : null;
  }
  if (up <= 3) {
    return Math.abs(dx) <= 3 ? (Math.abs(dx) === 3 ? "|" : ":") : null;
  }
  const half = Math.max(1, Math.round(2.2 - t * 1.6));
  const balcony = Math.abs(t - 0.42) < 0.03 || Math.abs(t - 0.74) < 0.03;
  if (balcony && Math.abs(dx) <= half + 1) {
    return "=";
  }
  if (up === height + 1 && dx === 0) {
    return "^";
  }
  if (up === height + 2 && dx === 0) {
    return "|";
  }
  if (up > height) {
    return null;
  }
  if (Math.abs(dx) === half) {
    return "|";
  }
  return Math.abs(dx) < half ? ":" : null;
}

// One character and whether the cell is land, for every grid cell.
function compose(cols, rows, shift) {
  const cells = new Array(cols * rows);
  for (let row = 0; row < rows; row++) {
    const y = 1 - (row + 0.5) / rows;
    for (let col = 0; col < cols; col++) {
      const u = col / cols;
      const uf = (col + shift) / cols;
      const far = farRidge(uf);
      const mid = midRidge(u);
      const g = ground(u);
      const n = hash(col, row);
      let ch = " ";
      let land = true;
      const baseRow = Math.round((1 - g) * rows);
      const tower = minar(col, row, baseRow, cols, rows);
      if (tower) {
        ch = tower;
      } else if (y > far) {
        land = false;
        ch = n > 0.985 ? "." : n > 0.978 ? "*" : " ";
      } else if (y > mid) {
        const slope = (farRidge(uf + 0.004) - farRidge(uf - 0.004)) / 0.008;
        const below = far - y;
        const cell = 1 / rows;
        if (below < cell) {
          ch = slope > 0.6 ? "/" : slope < -0.6 ? "\\" : "^";
        } else if (y > 0.83) {
          ch = n > 0.82 ? "." : " ";
        } else if (slope < -0.15) {
          ch = n > 0.25 ? "\\" : n > 0.12 ? ":" : " ";
        } else if (slope > 0.15) {
          ch = n > 0.78 ? "/" : n > 0.66 ? "." : " ";
        } else {
          ch = n > 0.55 ? "-" : n > 0.4 ? "." : " ";
        }
      } else if (y > g) {
        ch = n > 0.6 ? "~" : n > 0.42 ? "-" : n > 0.34 ? "." : " ";
      } else {
        const depth = (g - y) / g;
        const tuft = n < 0.03 + depth * 0.2;
        if (tuft) {
          ch = depth > 0.6 ? "W" : depth > 0.3 ? "w" : "v";
        } else {
          ch = n > 0.9 - depth * 0.3 ? "." : n > 0.86 - depth * 0.3 ? "," : n > 0.84 ? "'" : " ";
        }
      }
      cells[row * cols + col] = { ch, land, grass: ch === "w" || ch === "v" || ch === "W" };
    }
  }
  return cells;
}

// ASCII engraving of a Pakistani landscape, printed row by row on scroll.
export function initFooterLand() {
  const wrap = document.querySelector("[data-land]");
  const canvas = wrap?.querySelector("canvas");
  if (!canvas) {
    return;
  }
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const ctx = canvas.getContext("2d");
  const colors = { land: css("--paper", "#F2F0E6"), ink: css("--flag", "#01411C"), sky: css("--on-ink", "#F2F0E6") };
  const state = { cols: 0, rows: 0, cw: 0, ch: 0, cells: [], reveal: reduced ? 1 : 0, shift: 0, target: 0, tick: 0 };

  function layout() {
    const box = canvas.getBoundingClientRect();
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.round(box.width * ratio);
    canvas.height = Math.round(box.height * ratio);
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    state.ch = box.width < 700 ? 9 : 12;
    state.cw = state.ch * 0.6;
    state.cols = Math.ceil(box.width / state.cw);
    state.rows = Math.ceil(box.height / state.ch);
    state.cells = compose(state.cols, state.rows, Math.round(state.shift));
    draw();
  }

  function draw() {
    const { cols, rows, cw, ch, cells } = state;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.font = `600 ${ch}px "Martian Mono", ui-monospace, monospace`;
    ctx.textBaseline = "top";
    const shown = Math.floor(state.reveal * (rows + 2));
    ctx.fillStyle = colors.land;
    for (let row = 0; row < Math.min(rows, shown); row++) {
      for (let col = 0; col < cols; col++) {
        const cell = cells[row * cols + col];
        if (cell.land) {
          ctx.fillRect(col * cw, row * ch, cw + 0.6, ch + 0.6);
        }
      }
    }
    for (let row = 0; row < Math.min(rows, shown + 1); row++) {
      const front = row === shown;
      for (let col = 0; col < cols; col++) {
        const cell = cells[row * cols + col];
        let glyph = cell.ch;
        if (front && cell.land) {
          glyph = SCRAMBLE[Math.floor(Math.random() * SCRAMBLE.length)];
        } else if (cell.grass && hash(col, state.tick) > 0.9) {
          glyph = glyph === "w" ? "v" : glyph === "v" ? "w" : "M";
        }
        if (glyph === " ") {
          continue;
        }
        ctx.fillStyle = cell.land && !front ? colors.ink : colors.sky;
        ctx.globalAlpha = cell.land || front ? 1 : 0.55 + 0.45 * hash(col, row + state.tick);
        ctx.fillText(glyph, col * cw, row * ch);
      }
    }
    ctx.globalAlpha = 1;
  }

  layout();
  new ResizeObserver(layout).observe(canvas);
  document.fonts?.load(`600 12px "Martian Mono"`).then(layout);
  if (reduced) {
    return;
  }

  // Print the scene top to bottom the first time it scrolls into view.
  gsap.to(state, {
    reveal: 1,
    duration: 2.6,
    ease: "power2.inOut",
    onUpdate: draw,
    scrollTrigger: { trigger: wrap, start: "top 85%", once: true },
  });
  gsap.from(".quaid", {
    y: 30,
    autoAlpha: 0,
    duration: 1.4,
    delay: 1.8,
    ease: "expo.out",
    scrollTrigger: { trigger: wrap, start: "top 85%", once: true },
  });
  gsap.from(".flag-moon", {
    rotate: -40,
    scale: 0.5,
    autoAlpha: 0,
    duration: 1.6,
    delay: 0.4,
    ease: "expo.out",
    scrollTrigger: { trigger: wrap, start: "top 85%", once: true },
  });
  gsap.from(".foot-grid > *", {
    y: 40,
    autoAlpha: 0,
    duration: 1.1,
    stagger: 0.1,
    ease: "expo.out",
    scrollTrigger: { trigger: ".foot", start: "top 85%", once: true },
  });

  // Far peaks drift with the pointer; grass and stars twinkle while visible.
  window.addEventListener(
    "pointermove",
    (event) => {
      state.target = (event.clientX / window.innerWidth - 0.5) * 6;
    },
    { passive: true },
  );
  let visible = false;
  new IntersectionObserver((entries) => {
    visible = entries[0].isIntersecting;
  }).observe(canvas);
  let last = 0;
  gsap.ticker.add((time) => {
    if (!visible || state.reveal < 1 || time - last < 0.12) {
      return;
    }
    last = time;
    state.tick++;
    const next = state.shift + (state.target - state.shift) * 0.25;
    if (Math.round(next) !== Math.round(state.shift)) {
      state.cells = compose(state.cols, state.rows, Math.round(next));
    }
    state.shift = next;
    draw();
  });
}
