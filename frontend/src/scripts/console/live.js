// Renders one /v1/understand response: the 8 UC-05 sections + model lane.
import { h, clear } from "../../lib/dom.js";
import { maskedRuns, changedTokens, fixed, isUrgent, words } from "../../lib/view.js";

const TITLES = [
  "Masked text",
  "Language of each word",
  "Normalised forms",
  "Entities",
  "Concept path",
  "Intent",
  "Urgency and route",
  "Time per stage",
];

const TIP_KEYS = ["lid", "p", "src", "norm", "cluster", "score", "method", "rule"];

function section(i, ...body) {
  const num = String(i + 1).padStart(2, "0");
  return h(
    "section",
    { class: "ps", dataset: { i: String(i) } },
    h("h3", { class: "ps-title" }, h("span", { class: "mono" }, num), " ", TITLES[i]),
    ...body,
  );
}

function bar(value, label) {
  const width = Math.max(0, Math.min(1, value)) * 100;
  return h("span", { class: "bar", role: "img", "aria-label": label }, h("i", { style: `width:${width}%` }));
}

function tokenChip(tok, tip) {
  const showNorm = tok.lid !== "OTH" && (tok.norm !== tok.t || tok.method === "unknown_variant");
  const el = h(
    "span",
    {
      class: "tok",
      tabindex: "0",
      dataset: { lid: tok.lid, method: tok.method },
      "aria-describedby": "tok-tip",
    },
    h("sup", {}, tok.lid),
    h("span", { class: "tok-t" }, tok.t),
    showNorm ? h("span", { class: "tok-norm" }, "→ ", tok.norm, " · ", tok.method) : null,
  );
  const show = () => tip.show(el, tok);
  el.addEventListener("mouseenter", show);
  el.addEventListener("focus", show);
  el.addEventListener("mouseleave", tip.hide);
  el.addEventListener("blur", tip.hide);
  return el;
}

// One floating tooltip shared by every token.
export function createTip(el) {
  return {
    show(target, tok) {
      clear(
        el,
        ...TIP_KEYS.filter((k) => tok[k] !== undefined && tok[k] !== null).map((k) =>
          h("div", {}, h("span", { class: "tip-k" }, k), " ", String(tok[k])),
        ),
      );
      el.hidden = false;
      const r = target.getBoundingClientRect();
      const top = r.bottom + 8 + window.scrollY;
      const left = Math.min(window.innerWidth - 220, Math.max(8, r.left + window.scrollX));
      el.style.top = top + "px";
      el.style.left = left + "px";
    },
    hide() {
      el.hidden = true;
    },
  };
}

function maskedSection(result, text) {
  const runs = maskedRuns(text, result.masked_spans);
  const quote = h(
    "p",
    { class: "ps-quote" },
    runs.map((run) => (run.mask ? h("span", { class: "mask-chip", title: run.type }, run.mask) : run.text)),
  );
  const meta = result.masked_spans.length
    ? result.masked_spans.map((m) => `${m.type} → ${m.placeholder}`).join(" · ")
    : "No private data found.";
  return section(0, quote, h("p", { class: "ps-meta mono" }, meta));
}

function lidSection(result, tip) {
  const legend = h(
    "div",
    { class: "legend" },
    h("span", { class: "tok", dataset: { lid: "UR" } }, "UR"),
    "Urdu",
    h("span", { class: "tok", dataset: { lid: "EN" } }, "EN"),
    "English",
    h("span", { class: "tok", dataset: { lid: "OTH" } }, "OTH"),
    "names, numbers, placeholders",
  );
  const row = h("div", { class: "tok-row" }, result.tokens.map((t) => tokenChip(t, tip)));
  return section(1, legend, row, h("p", { class: "ps-meta" }, "Hover or focus a word for its tagger details."));
}

function normSection(result, actions) {
  const changed = changedTokens(result.tokens);
  const list = h(
    "ul",
    { class: "pairs" },
    changed.map((t) =>
      h(
        "li",
        {},
        h("span", { class: "mono" }, t.t),
        h("span", { "aria-hidden": "true" }, "→"),
        t.cluster
          ? h("button", { type: "button", class: "link mono", onclick: () => actions.graph(t.t) }, t.norm)
          : h("span", { class: "mono" }, t.norm),
        t.method === "unknown_variant"
          ? h("button", { type: "button", class: "btn btn-line btn-sm", onclick: () => actions.review(result) }, "Send to review")
          : h("span", { class: "muted" }, t.method),
      ),
    ),
  );
  const none = h("p", { class: "muted" }, "Every word was already in its canonical form.");
  return section(
    2,
    h("p", { class: "ps-norm mono" }, result.normalised_text),
    changed.length ? list : none,
  );
}

function entitySection(result) {
  if (!result.entities.length) {
    return section(3, h("p", { class: "muted" }, "No entities found."));
  }
  const chips = result.entities.map((e) =>
    h(
      "span",
      { class: "chip" },
      h("b", {}, e.type),
      e.id ?? `${e.value} ${e.currency ?? ""}`.trim(),
      h("span", { class: "muted" }, "← ", e.surface, " · ", e.method),
    ),
  );
  return section(3, h("div", { class: "chips" }, chips));
}

function pathColumn(title, rows) {
  return h("div", { class: "path-col" }, h("p", { class: "kicker" }, title), rows.length ? rows : h("p", { class: "muted" }, "none"));
}

function pathSection(result, actions) {
  if (!result.explanation) {
    return section(4, h("p", { class: "muted" }, "The API returned no explanation for this request."));
  }
  const variants = result.explanation.filter((e) => e[2] === "VARIANT_OF");
  const respelled = variants.filter((e) => e[0] !== e[1]);
  const exact = variants.length - respelled.length;
  const expresses = result.explanation.filter((e) => e[2] === "EXPRESSES");
  const signals = result.explanation.filter((e) => e[2] === "SIGNALS");
  const row = (from, to, weight, onClick, strong) =>
    h(
      "div",
      { class: "path-row" + (strong ? " is-strong" : "") },
      h("span", { class: "mono" }, from),
      h("span", { "aria-hidden": "true" }, "→"),
      onClick ? h("button", { type: "button", class: "link mono", onclick: onClick }, to) : h("b", { class: "mono" }, to),
      h("span", { class: "muted mono" }, fixed(weight)),
    );
  const col1 = respelled.map((e) => row(e[0], e[1], e[3], () => actions.graph(e[0])));
  if (exact > 0) {
    col1.push(h("p", { class: "muted path-note" }, `+ ${exact} already canonical`));
  }
  const col2 = expresses.map((e) => row(e[0], e[1], e[3]));
  const col3 = signals.map((e) => row(e[0], e[1], e[3], null, e[1] === result.intent.id));
  return section(
    4,
    h(
      "div",
      { class: "path" },
      pathColumn("Surface → canonical", col1),
      pathColumn("Phrase → concept", col2),
      pathColumn("Concepts → intent", col3),
    ),
  );
}

function intentSection(result) {
  const alts = result.intent.alternatives.map(([id, p]) =>
    h("li", {}, h("span", { class: "mono" }, id), bar(p, `${id} ${fixed(p)}`), h("span", { class: "mono" }, fixed(p))),
  );
  return section(
    5,
    h("p", { class: "ps-intent" }, words(result.intent.id)),
    h("div", { class: "conf" }, bar(result.intent.confidence, "confidence"), h("span", { class: "mono" }, fixed(result.intent.confidence))),
    h("ul", { class: "alts" }, alts),
  );
}

function routeSection(result) {
  const urgent = result.urgency === "CRITICAL";
  return section(
    6,
    h(
      "div",
      { class: "route-line" },
      h("span", { class: "badge", dataset: { urgent: String(urgent) } }, result.urgency),
      h("span", { class: "mono muted" }, result.urgency_reasons.join(", ")),
    ),
    h(
      "div",
      { class: "route-line" },
      h("b", { class: "mono route-tag", dataset: { urgent: String(isUrgent(result)) } }, result.route),
      h("span", { class: "mono muted" }, result.route_reason),
    ),
    result.review_flags.length
      ? h("p", { class: "ps-meta mono" }, "review flags: ", result.review_flags.join(", "))
      : null,
  );
}

function timingSection(result) {
  const entries = Object.entries(result.timing_ms).filter(([k]) => k !== "total");
  const total = result.timing_ms.total || entries.reduce((s, [, v]) => s + v, 0);
  const stack = h(
    "div",
    { class: "stack", role: "img", "aria-label": `Total ${total} ms` },
    entries.map(([k, v]) => h("i", { style: `flex-grow:${Math.max(v, 0.0001)}`, title: `${k} ${v} ms` })),
  );
  const legend = h(
    "ul",
    { class: "stack-legend mono" },
    entries.map(([k, v]) => h("li", {}, h("span", { class: "muted" }, k), " ", String(v))),
  );
  return section(7, stack, legend, h("p", { class: "ps-meta mono" }, `total ${total} ms · ${result.pack_version}`));
}

export function renderResult(root, result, text, tip, actions) {
  const sections = [
    maskedSection(result, text),
    lidSection(result, tip),
    normSection(result, actions),
    entitySection(result),
    pathSection(result, actions),
    intentSection(result),
    routeSection(result),
    timingSection(result),
  ];
  clear(root, ...sections);
  return sections;
}

const ROUTE_LINES = {
  HANDLE: "Handled by a template. No LLM call for this message.",
  LLM: "Sent to an LLM, but only as the compact payload below.",
  HUMAN_PRIORITY: "Escalated to a person first. No LLM call.",
};

export function renderModel(root, result) {
  const urgent = isUrgent(result);
  const parts = [
    h("p", { class: "model-route mono", dataset: { urgent: String(urgent) } }, result.route),
    h("p", { class: "model-line" }, ROUTE_LINES[result.route] ?? result.route_reason),
  ];
  if (result.action) {
    parts.push(h("div", { class: "model-block" }, h("p", { class: "kicker" }, "Template action"), h("p", { class: "model-action" }, result.action)));
  }
  if (result.llm_payload) {
    parts.push(
      h(
        "div",
        { class: "model-block" },
        h("p", { class: "kicker" }, "LLM payload · all the model sees"),
        h("pre", { class: "json" }, JSON.stringify(result.llm_payload, null, 2)),
      ),
    );
  }
  parts.push(
    h(
      "details",
      { class: "model-block" },
      h("summary", { class: "kicker" }, "Full response for the application"),
      h("pre", { class: "json" }, JSON.stringify(result, null, 2)),
    ),
    h("p", { class: "model-meta mono muted" }, `${result.pack_version} · contract ${result.contract_version} · ${result.message_id}`),
  );
  clear(root, ...parts);
  return parts;
}
