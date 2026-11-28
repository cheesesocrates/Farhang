// Stage shapes; point i keeps one base direction so every morph flows.

const GOLDEN = Math.PI * (3 - Math.sqrt(5));

function mulberry(seed) {
  let a = seed;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function makeShape(n) {
  return {
    pos: new Float32Array(n * 3),
    nrm: new Float32Array(n * 3),
    acc: new Float32Array(n),
  };
}

function put(shape, i, p, nv, accent = 0) {
  shape.pos[i * 3] = p[0];
  shape.pos[i * 3 + 1] = p[1];
  shape.pos[i * 3 + 2] = p[2];
  shape.nrm[i * 3] = nv[0];
  shape.nrm[i * 3 + 1] = nv[1];
  shape.nrm[i * 3 + 2] = nv[2];
  shape.acc[i] = accent;
}

function scale(v, s) {
  return [v[0] * s, v[1] * s, v[2] * s];
}

function add(a, b) {
  return [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
}

function lerp3(a, b, t) {
  return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
}

function rotX(v, a) {
  const c = Math.cos(a);
  const s = Math.sin(a);
  return [v[0], v[1] * c - v[2] * s, v[1] * s + v[2] * c];
}

function normalize(v) {
  const len = Math.hypot(v[0], v[1], v[2]) || 1;
  return [v[0] / len, v[1] / len, v[2] / len];
}

// Lumps used for the messy "raw message" blob.
function lump(d) {
  let h = 0.2 * Math.sin(3.1 * d[0] + 1.3) * Math.sin(2.6 * d[1] - 0.4);
  h += 0.12 * Math.sin(5.3 * d[2] + 2.1 * d[0]);
  h += 0.05 * Math.sin(11.0 * d[1] + 7.0 * d[2]);
  return h;
}

function anchors(count) {
  const presets = [
    [[0, 0, 1]],
    [[-1, 0.2, 0.2], [1, -0.2, 0.2]],
    [[-1, -0.45, 0.2], [1, -0.45, 0.2], [0, 0.95, 0.1]],
    [[-1, 0.55, 0.25], [1, 0.6, -0.2], [-0.8, -0.75, -0.2], [0.9, -0.6, 0.35]],
    [[-1, 0.6, 0], [1, 0.6, 0], [-1.1, -0.5, 0.2], [1.1, -0.5, 0.2], [0, -1, -0.3]],
    [[-1, 0.7, 0], [0, 1, 0], [1, 0.7, 0], [-1, -0.6, 0], [0, -1, 0], [1, -0.6, 0]],
  ];
  const k = Math.max(1, Math.min(6, count));
  return presets[k - 1].map((a) => normalize(a));
}

// Builds every stage shape. `data` carries real counts from the response.
export function buildShapes(n, data) {
  const rand = mulberry(11);
  const base = [];
  const r1 = [];
  const r2 = [];
  for (let i = 0; i < n; i++) {
    const y = 1 - ((i + 0.5) / n) * 2;
    const r = Math.sqrt(1 - y * y);
    const th = i * GOLDEN;
    base.push([Math.cos(th) * r, y, Math.sin(th) * r]);
    r1.push(rand());
    r2.push(rand());
  }
  const shapes = [];

  const raw = makeShape(n);
  for (let i = 0; i < n; i++) {
    const d = base[i];
    if (r1[i] < 0.1) {
      const far = 1.45 + r2[i] * 1.1;
      const wobble = [Math.sin(i * 1.7) * 0.25, Math.cos(i * 2.3) * 0.25, Math.sin(i * 0.9) * 0.25];
      put(raw, i, add(scale(d, far), wobble), d);
    } else {
      put(raw, i, scale(d, 1.05 + lump(d)), d);
    }
  }
  shapes.push(raw);

  const privacy = makeShape(n);
  for (let i = 0; i < n; i++) {
    const d = base[i];
    const inBand = Math.abs(d[1] - 0.08) < 0.12 && d[2] > -0.25;
    if (inBand && data.masked > 0) {
      const bx = Math.max(-1, Math.min(1, Math.atan2(d[0], d[2]) / 1.75)) * 0.85;
      const by = 0.08 + ((d[1] - 0.08) / 0.12) * 0.16;
      const bz = 1.45 + (r2[i] - 0.5) * 0.08;
      put(privacy, i, [bx, by, bz], [0, 0, 1]);
    } else {
      put(privacy, i, scale(d, 1.05 + lump(d) * 0.25), d);
    }
  }
  shapes.push(privacy);

  const lid = makeShape(n);
  const fUr = data.lid.UR;
  const fEn = data.lid.EN;
  const cutA = 1 - 2 * fUr;
  const cutB = cutA - 2 * fEn;
  for (let i = 0; i < n; i++) {
    const d = base[i];
    let p = scale(d, 1.05);
    if (d[1] > cutA) {
      p = add(p, [-0.18, 0.34, 0]);
    } else if (d[1] > cutB) {
      p = add(p, [0.06, 0.0, 0]);
    } else {
      p = add(p, [0.2, -0.34, 0]);
    }
    put(lid, i, p, d);
  }
  shapes.push(lid);

  const norm = makeShape(n);
  for (let i = 0; i < n; i++) {
    put(norm, i, scale(base[i], 1.1), base[i]);
  }
  shapes.push(norm);

  const ent = makeShape(n);
  const satellites = [
    { c: [1.35, 0.6, 0.3], r: 0.26 },
    { c: [-1.3, -0.64, 0.45], r: 0.22 },
    { c: [1.15, -0.9, -0.2], r: 0.2 },
    { c: [-1.1, 0.9, -0.3], r: 0.2 },
  ].slice(0, Math.min(4, data.entities));
  const share = 0.085;
  for (let i = 0; i < n; i++) {
    const d = base[i];
    const slot = Math.floor(r1[i] / share);
    if (slot < satellites.length) {
      const s = satellites[slot];
      put(ent, i, add(s.c, scale(d, s.r)), d);
    } else {
      put(ent, i, scale(d, 0.92), d);
    }
  }
  shapes.push(ent);

  const con = makeShape(n);
  const centers = anchors(data.concepts).map((a) => scale(a, 1.08));
  const pairs = [];
  for (let a = 0; a < centers.length; a++) {
    for (let b = a + 1; b < centers.length; b++) {
      pairs.push([centers[a], centers[b]]);
    }
  }
  for (let i = 0; i < n; i++) {
    const d = base[i];
    if (r1[i] > 0.9 && pairs.length > 0) {
      const pair = pairs[i % pairs.length];
      const t = 0.12 + r2[i] * 0.76;
      put(con, i, lerp3(pair[0], pair[1], t), [0, 0, 1]);
      continue;
    }
    let best = 0;
    let bestDot = -2;
    for (let c = 0; c < centers.length; c++) {
      const a = normalize(centers[c]);
      const dot = a[0] * d[0] + a[1] * d[1] + a[2] * d[2];
      if (dot > bestDot) {
        bestDot = dot;
        best = c;
      }
    }
    put(con, i, add(centers[best], scale(d, 0.36)), d);
  }
  shapes.push(con);

  const ring = makeShape(n);
  const R = 1.05;
  const tube = 0.3;
  for (let i = 0; i < n; i++) {
    const d = base[i];
    const u = Math.atan2(d[2], d[0]);
    const v = (d[1] * 0.5 + 0.5) * Math.PI * 2;
    const p = [(R + tube * Math.cos(v)) * Math.cos(u), tube * Math.sin(v), (R + tube * Math.cos(v)) * Math.sin(u)];
    const nv = [Math.cos(v) * Math.cos(u), Math.sin(v), Math.cos(v) * Math.sin(u)];
    put(ring, i, rotX(p, 1.12), rotX(nv, 1.12));
  }
  shapes.push(ring);

  const route = makeShape(n);
  const exits = {
    LLM: [0.95, 0.95, 0],
    HANDLE: [1.2, 0, 0],
    HUMAN_PRIORITY: [0.95, -0.95, 0],
  };
  const stem = [-1.6, 0, 0];
  const fork = [-0.5, 0, 0];
  const names = ["LLM", "HANDLE", "HUMAN_PRIORITY"];
  for (let i = 0; i < n; i++) {
    const d = base[i];
    const roll = r1[i];
    if (roll < 0.14) {
      const target = names[i % 3];
      const t = r2[i];
      const accent = target === "HUMAN_PRIORITY" ? 1 : 0;
      if (t < 0.4) {
        put(route, i, lerp3(stem, fork, t / 0.4), [0, 0, 1], 0);
      } else {
        put(route, i, lerp3(fork, exits[target], (t - 0.4) / 0.6), [0, 0, 1], accent);
      }
      continue;
    }
    const pick = roll < 0.66 ? data.route : names[i % 3];
    const center = exits[pick] || exits.HANDLE;
    const accent = pick === "HUMAN_PRIORITY" ? 1 : 0;
    if (pick === data.route) {
      put(route, i, add(center, scale(d, 0.46)), d, accent);
    } else {
      const a = Math.atan2(d[1], d[0]);
      const p = add(center, [Math.cos(a) * 0.28, Math.sin(a) * 0.28, d[2] * 0.03]);
      put(route, i, p, normalize([Math.cos(a), Math.sin(a), 0.6]), accent);
    }
  }
  shapes.push(route);

  return { shapes, seeds: Float32Array.from(r2) };
}
