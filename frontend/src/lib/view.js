// Pure helpers that shape API responses for display. No linguistics here.

export const STAGES = [
  { key: "ingest", name: "Ingest" },
  { key: "privacy", name: "Privacy" },
  { key: "lid", name: "Language ID" },
  { key: "normalise", name: "Normalise" },
  { key: "entities", name: "Entities" },
  { key: "concepts", name: "Concepts" },
  { key: "intent", name: "Intent + urgency" },
  { key: "route", name: "Route" },
];

export const URGENT_ROUTES = ["HUMAN_PRIORITY"];

// Raw surface for a token, cut from the original text by its span.
export function rawOf(text, token) {
  if (!token.span) {
    return token.t;
  }
  return text.slice(token.span[0], token.span[1]);
}

export function lidCounts(tokens) {
  const counts = { UR: 0, EN: 0, OTH: 0 };
  for (const t of tokens) {
    counts[t.lid] = (counts[t.lid] || 0) + 1;
  }
  return counts;
}

export function lidShares(tokens) {
  const counts = lidCounts(tokens);
  const total = Math.max(1, tokens.length);
  return { UR: counts.UR / total, EN: counts.EN / total, OTH: counts.OTH / total };
}

// Tokens whose written form changed, or that the graph could not place.
export function changedTokens(tokens) {
  return tokens.filter((t) => {
    if (t.lid === "OTH") {
      return false;
    }
    return t.norm !== t.t || t.method === "unknown_variant";
  });
}

export function isUrgent(result) {
  return result.urgency === "CRITICAL" || URGENT_ROUTES.includes(result.route);
}

export function pct(value) {
  return (value * 100).toFixed(1) + "%";
}

export function fixed(value, digits = 2) {
  return Number(value).toFixed(digits);
}

export function words(id) {
  return String(id).replaceAll("_", " ");
}

// Counts that shape the 3D stage forms, taken from one real response.
export function shapeData(result) {
  return {
    masked: result.masked_spans.length,
    lid: lidShares(result.tokens),
    entities: result.entities.length,
    concepts: result.concepts.length,
    route: result.route,
  };
}

// Splits the original text into plain runs and masked placeholders.
export function maskedRuns(text, spans) {
  const sorted = [...spans].sort((a, b) => a.span[0] - b.span[0]);
  const runs = [];
  let cursor = 0;
  for (const m of sorted) {
    if (m.span[0] > cursor) {
      runs.push({ text: text.slice(cursor, m.span[0]) });
    }
    runs.push({ mask: m.placeholder, type: m.type });
    cursor = m.span[1];
  }
  if (cursor < text.length) {
    runs.push({ text: text.slice(cursor) });
  }
  return runs;
}

// Original text with every masked span replaced by its placeholder.
export function maskedText(text, spans) {
  return maskedRuns(text, spans).map((run) => run.mask ?? run.text).join("");
}
