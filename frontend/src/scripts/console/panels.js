// Packs, Benchmark, Insights & Review, and the graph drawer.
import { h, clear } from "../../lib/dom.js";
import { fixed, pct } from "../../lib/view.js";
import { samples, intents } from "../../lib/api.js";

function packName(id) {
  if (id.startsWith("hi-")) {
    return "Hindi-English";
  }
  if (id.startsWith("ur-")) {
    return "Roman Urdu + English";
  }
  return id;
}

function errorBox(error) {
  const id = error.requestId ? ` (request ${error.requestId})` : "";
  return h("p", { class: "error" }, error.detail || String(error), id);
}

export async function renderPacks(root, client, active, onPick) {
  clear(root, h("p", { class: "muted" }, "Loading packs…"));
  try {
    const { packs } = await client.packs();
    const cards = packs.map((p) =>
      h(
        "article",
        { class: "pack-card" + (p.id === active ? " is-active" : "") },
        h("p", { class: "kicker" }, packName(p.id)),
        h("h2", { class: "h3 mono" }, `${p.id}@${p.version}`),
        h(
          "dl",
          { class: "kv mono" },
          h("div", {}, h("dt", {}, "languages"), h("dd", {}, p.languages.join(" + "))),
          h("div", {}, h("dt", {}, "scripts"), h("dd", {}, p.scripts.join(", "))),
          h("div", {}, h("dt", {}, "surfaces"), h("dd", {}, String(p.n_surfaces))),
          h("div", {}, h("dt", {}, "canonicals"), h("dd", {}, String(p.n_canonicals))),
          h("div", {}, h("dt", {}, "intent labels"), h("dd", {}, String(p.intent_labels))),
          h("div", {}, h("dt", {}, "tuned"), h("dd", {}, String(p.tuned))),
        ),
        p.id === active
          ? h("p", { class: "mono" }, "● active")
          : h("button", { type: "button", class: "btn btn-ink btn-sm", onclick: () => onPick(p.id) }, "Use this pack"),
      ),
    );
    if (packs.length === 1) {
      cards.push(h("p", { class: "muted" }, "Only one pack is installed. Add another under packs/ (see packs/CONTRACT.md)."));
    }
    clear(root, ...cards);
    return packs;
  } catch (error) {
    clear(root, errorBox(error));
    return [];
  }
}

// Runs the two recorded "money left, never arrived" samples, one per pack.
export async function renderCompare(root, client) {
  const pair = [samples.find((s) => s.id === "transfer"), samples.find((s) => s.id === "hinglish")];
  clear(root, h("p", { class: "muted" }, "Running…"));
  try {
    const results = [];
    for (const s of pair) {
      results.push(await client.understand(s.text, s.pack));
    }
    const sets = results.map((r) => r.concepts.map((c) => c.id));
    const cols = results.map((r, i) =>
      h(
        "article",
        { class: "compare-col" },
        h("p", { class: "kicker" }, `${packName(pair[i].pack)} · ${r.pack_version}`),
        h("p", { class: "compare-msg" }, `“${pair[i].text}”`),
        h(
          "div",
          { class: "chips" },
          r.concepts.map((c) =>
            h("span", { class: "chip", dataset: { shared: String(sets[1 - i].includes(c.id)) } }, c.id, h("b", {}, `“${c.phrase}”`)),
          ),
        ),
        h("p", { class: "mono" }, `→ ${r.intent.id} · ${fixed(r.intent.confidence)}`),
      ),
    );
    clear(root, ...cols);
  } catch (error) {
    clear(root, errorBox(error));
  }
}

function genericTable(rows) {
  const keys = [...new Set(rows.flatMap((r) => Object.keys(r)))];
  return h(
    "table",
    { class: "table" },
    h("thead", {}, h("tr", {}, keys.map((k) => h("th", { scope: "col" }, k)))),
    h(
      "tbody",
      {},
      rows.map((r) =>
        h(
          "tr",
          {},
          keys.map((k) => {
            const v = r[k];
            const text = v === null || v === undefined ? "n/a" : typeof v === "object" ? JSON.stringify(v) : String(v);
            return h("td", { title: v === null ? "Metric not available for this system" : null }, text);
          }),
        ),
      ),
    ),
  );
}

export async function renderBenchmark(root, client) {
  clear(root, h("p", { class: "muted" }, "Loading results…"));
  try {
    const body = await client.benchmark();
    const tableKey = Object.keys(body).find((k) => Array.isArray(body[k]) && body[k].every((r) => r && typeof r === "object"));
    const parts = [];
    if (tableKey) {
      parts.push(h("h2", { class: "h3" }, tableKey), genericTable(body[tableKey]));
    }
    parts.push(h("details", { class: "raw" }, h("summary", {}, "scores.json as returned"), h("pre", { class: "json" }, JSON.stringify(body, null, 2))));
    clear(root, ...parts);
  } catch (error) {
    if (error.status === 404) {
      clear(
        root,
        h(
          "div",
          { class: "empty-state" },
          h("p", { class: "h3" }, "No results yet: run the referee."),
          h("p", { class: "muted" }, "results/scores.json has not been generated. Placeholder numbers are never shown here."),
          h("pre", { class: "json" }, "python benchmark/referee.py"),
        ),
      );
      return;
    }
    clear(root, errorBox(error));
  }
}

export async function renderInsights(root, client, pack) {
  clear(root, h("p", { class: "muted" }, "Loading insights…"));
  try {
    const data = await client.insights(pack);
    const empty = !data.hourly.length && !data.top_intents.length && !data.new_spellings.length;
    if (empty) {
      clear(root, h("p", { class: "muted" }, "No traffic recorded in the last 24 hours for this pack. Send a few messages to fill this panel."));
      return;
    }
    const list = (title, items, fmt) =>
      h("div", { class: "ins-block" }, h("p", { class: "kicker" }, title), items.length ? h("ul", { class: "ins-list mono" }, items.map((x) => h("li", {}, fmt(x)))) : h("p", { class: "muted" }, "none"));
    const fmt = (x) => (typeof x === "object" ? Object.values(x).join(" · ") : String(x));
    clear(
      root,
      h("p", { class: "ins-big" }, pct(data.handled_share), h("span", { class: "muted" }, " handled without an LLM")),
      list("Top intents", data.top_intents, fmt),
      list("Rising", data.rising, fmt),
      list("New spellings", data.new_spellings, fmt),
      data.includes_replay ? h("p", { class: "muted" }, "Includes replayed traffic.") : null,
    );
  } catch (error) {
    clear(root, errorBox(error));
  }
}

function reviewForm(item, client, done) {
  const error = h("p", { class: "error", hidden: true });
  const inputs = item.flagged_tokens.map((t) => {
    const listId = `cand-${item.message_id}-${t.idx}`;
    const datalist = h("datalist", { id: listId });
    const input = h("input", { type: "text", value: t.norm, list: listId, "aria-label": `Canonical for ${t.text}` });
    client
      .graph(t.text, item.pack)
      .then((g) => {
        const options = (g.candidates || []).map((c) => c.canonical || c.text || c.surface || c);
        clear(datalist, ...options.map((o) => h("option", { value: String(o) })));
      })
      .catch(() => {});
    return { token: t, input, field: h("label", { class: "field" }, h("span", {}, h("b", { class: "mono" }, t.text), " should be spelled"), input, datalist) };
  });
  const select = h(
    "select",
    { "aria-label": "Correct intent" },
    h("option", { value: "" }, "Keep the predicted intent"),
    intents.map((id) => h("option", { value: id }, id)),
  );
  const reviewer = h("input", { type: "text", value: "demo-reviewer", "aria-label": "Reviewer id" });
  const confirm = h("input", { type: "checkbox" });
  const confirmRow = h("label", { class: "confirm", hidden: true }, confirm, " This word is a homograph. Apply the correction anyway.");

  async function submit(event) {
    event.preventDefault();
    error.hidden = true;
    const corrections = inputs
      .filter((x) => x.input.value.trim() && x.input.value.trim() !== x.token.text)
      .map((x) => ({ surface: x.token.text, canonical: x.input.value.trim(), create_canonical: true, confirm_homograph: confirm.checked }));
    const payload = { message_id: item.message_id, reviewer: reviewer.value.trim() || "demo-reviewer", corrections };
    if (select.value) {
      payload.correct_intent = select.value;
    }
    try {
      await client.feedback(payload);
      done("resolved");
    } catch (e) {
      if (e.code === "homograph_requires_confirmation") {
        confirmRow.hidden = false;
      }
      clear(error, e.detail);
      error.hidden = false;
    }
  }

  async function dismiss() {
    try {
      await client.dismiss(item.message_id);
      done("dismissed");
    } catch (e) {
      clear(error, e.detail);
      error.hidden = false;
    }
  }

  return h(
    "form",
    { class: "review-form", onsubmit: submit },
    inputs.map((x) => x.field),
    h("label", { class: "field" }, h("span", {}, "Correct intent"), select),
    h("label", { class: "field" }, h("span", {}, "Reviewer"), reviewer),
    confirmRow,
    error,
    h(
      "div",
      { class: "row" },
      h("button", { type: "submit", class: "btn btn-ink btn-sm", disabled: !client.live }, "Apply correction"),
      h("button", { type: "button", class: "btn btn-line btn-sm", onclick: dismiss, disabled: !client.live }, "Dismiss"),
    ),
    client.live ? null : h("p", { class: "muted" }, "Replay is read-only. Connect a live API to write corrections."),
  );
}

export async function renderReview(root, client, pack, focusId, onRerun) {
  clear(root, h("p", { class: "muted" }, "Loading queue…"));
  try {
    const { items } = await client.review(pack);
    if (!items.length) {
      clear(root, h("p", { class: "muted" }, "The queue is empty for this pack."));
      return;
    }
    const cards = items.map((item) => {
      const slot = h("div", {});
      const done = (status) => {
        clear(
          slot,
          h("p", { class: "mono" }, `● ${status}`),
          status === "resolved"
            ? h("button", { type: "button", class: "btn btn-line btn-sm", onclick: () => onRerun(item.masked_text) }, "Send it again in Live")
            : null,
        );
      };
      const open = item.message_id === focusId;
      const card = h(
        "details",
        { class: "review-item", open },
        h(
          "summary",
          {},
          h("span", { class: "review-text" }, item.masked_text),
          h("span", { class: "mono muted" }, `${item.top3[0].intent} · ${fixed(item.top3[0].confidence)}`),
        ),
        h(
          "p",
          { class: "mono muted" },
          "flagged: ",
          item.flagged_tokens.map((t) => `${t.text} (${t.method})`).join(", ") || "low confidence",
        ),
        slot,
      );
      slot.append(reviewForm(item, client, done));
      return card;
    });
    clear(root, ...cards);
    const focused = cards.find((c) => c.open);
    if (focused) {
      focused.scrollIntoView({ block: "nearest" });
    }
  } catch (error) {
    clear(root, errorBox(error));
  }
}

export async function renderGraph(body, title, client, surface, pack) {
  clear(title, surface);
  clear(body, h("p", { class: "muted" }, "Loading neighbourhood…"));
  try {
    const g = await client.graph(surface, pack);
    const layer = (name, items) =>
      h("div", { class: "layer" }, h("p", { class: "kicker" }, name), items.length ? h("div", { class: "chips" }, items) : h("p", { class: "muted" }, "none"));
    const canonical = g.canonical
      ? [h("span", { class: "chip" }, h("b", {}, g.canonical.lid), g.canonical.text, h("span", { class: "muted" }, g.canonical.cluster))]
      : [];
    clear(
      body,
      h("p", { class: "mono muted" }, `phonetic key /${g.phonetic_key}/ · ${g.pack}`),
      layer("Intents", g.intents.map((i) => h("span", { class: "chip" }, h("b", {}, i.role), i.intent, h("span", { class: "muted" }, i.concept_set)))),
      layer("Concepts", g.concepts.map((c) => h("span", { class: "chip" }, c.concept, h("b", {}, `“${c.via}” · ${c.source}`)))),
      layer("Canonical", canonical),
      layer("Surfaces", g.surfaces.map((s) => h("span", { class: "chip" }, s.surface, h("b", {}, s.source)))),
      g.canonical ? null : layer("Candidates", (g.candidates || []).map((c) => h("span", { class: "chip" }, JSON.stringify(c)))),
      g.truncated ? h("p", { class: "muted" }, "Truncated at 200 nodes.") : null,
    );
  } catch (error) {
    clear(body, errorBox(error));
  }
}
