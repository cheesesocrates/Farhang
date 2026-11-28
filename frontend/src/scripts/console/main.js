import { gsap } from "gsap";
import { $, $$, h, clear } from "../../lib/dom.js";
import { createClient, initialBase, samples } from "../../lib/api.js";
import { shapeData } from "../../lib/view.js";
import { createMorph } from "../gl/morph.js";
import { prefersReducedMotion } from "../gl/stipple.js";
import { renderResult, renderModel, createTip } from "./live.js";
import { renderPacks, renderCompare, renderBenchmark, renderInsights, renderReview, renderGraph } from "./panels.js";

const PACK_KEY = "farhang.pack";

function readPack() {
  try {
    return sessionStorage.getItem(PACK_KEY) || "ur-roman-en";
  } catch {
    return "ur-roman-en";
  }
}

function writePack(id) {
  try {
    sessionStorage.setItem(PACK_KEY, id);
  } catch {
    return;
  }
}

export async function initConsole() {
  const reduced = prefersReducedMotion();
  const client = createClient();
  const tip = createTip($("[data-tip]"));
  const state = { pack: readPack(), packs: [], focusReview: null, busy: false };
  const ui = {
    form: $("[data-compose]"),
    text: $("#msg"),
    send: $("[data-send]"),
    select: $("[data-pack-select]"),
    error: $("[data-error]"),
    samples: $("[data-samples]"),
    result: $("[data-result]"),
    model: $("[data-model]"),
    status: $("[data-status]"),
    activePack: $("[data-active-pack]"),
    conn: $("[data-conn]"),
    connLabel: $("[data-conn-label]"),
    dialog: $("[data-conn-dialog]"),
    connInput: $("[data-conn-input]"),
    connError: $("[data-conn-error]"),
    drawer: $("[data-drawer]"),
  };

  let morph = null;
  try {
    const first = samples[0];
    morph = createMorph($("[data-layer-gl]"), shapeData(await client.understand(first.text, first.pack)), { count: 5200, cell: 7 });
  } catch {
    $("[data-layer-gl]").remove();
  }

  // Connection pill and dialog.
  function paintConnection() {
    const s = client.status();
    ui.conn.dataset.mode = s.mode;
    if (s.mode === "live") {
      const host = s.base.replace(/^https?:\/\//, "");
      ui.connLabel.textContent = `Live · ${host}`;
    } else {
      const day = new Date(s.recordedAt).toLocaleDateString(undefined, { day: "numeric", month: "short" });
      ui.connLabel.textContent = `Replay · recorded ${day}`;
    }
    ui.conn.title = s.reason || (s.mode === "live" ? "Connected to the live API" : "Replaying real recorded responses");
  }

  ui.conn.addEventListener("click", () => {
    ui.connInput.value = client.status().base;
    ui.connError.hidden = true;
    ui.dialog.showModal();
  });
  $("[data-conn-form]").addEventListener("submit", async (event) => {
    event.preventDefault();
    const s = await client.connect(ui.connInput.value);
    paintConnection();
    if (s.mode === "live") {
      ui.dialog.close();
      await refreshPacks();
      return;
    }
    clear(ui.connError, s.reason || "Enter an API address, or use replay.");
    ui.connError.hidden = false;
  });
  $("[data-conn-replay]").addEventListener("click", async () => {
    await client.connect("");
    paintConnection();
    ui.dialog.close();
    await refreshPacks();
  });

  // Pack selection shared by every tab.
  function setPack(id) {
    state.pack = id;
    writePack(id);
    ui.activePack.textContent = id;
    ui.select.value = id;
  }

  async function refreshPacks() {
    state.packs = await renderPacks($("[data-pack-cards]"), client, state.pack, async (id) => {
      setPack(id);
      await refreshPacks();
    });
    const ids = state.packs.map((p) => p.id);
    clear(ui.select, ...ids.map((id) => h("option", { value: id }, id)));
    if (!ids.includes(state.pack) && ids.length) {
      setPack(ids.includes("ur-roman-en") ? "ur-roman-en" : ids[0]);
    }
    setPack(state.pack);
  }

  ui.select.addEventListener("change", () => setPack(ui.select.value));

  // Samples are one click away (recognition over recall).
  for (const s of samples) {
    const button = h(
      "button",
      { type: "button", class: "sample" },
      h("span", { class: "sample-label" }, s.label),
      h("span", { class: "sample-text" }, s.text),
      h("span", { class: "mono muted" }, s.pack),
    );
    button.addEventListener("click", () => {
      ui.text.value = s.text;
      setPack(s.pack);
      run();
    });
    ui.samples.append(h("li", {}, button));
  }

  function showError(error) {
    const id = error.requestId ? ` Request ${error.requestId}.` : "";
    clear(ui.error, error.detail || "Service unavailable. Retry.", id);
    if (error.code === "replay_miss") {
      ui.error.append(" ", h("button", { type: "button", class: "link", onclick: () => ui.conn.click() }, "Connect an API"));
    }
    ui.error.hidden = false;
    ui.result.classList.add("is-stale");
  }

  const actions = {
    graph(surface) {
      ui.drawer.hidden = false;
      renderGraph($("[data-drawer-body]"), $("[data-drawer-title]"), client, surface, state.pack);
      $("[data-drawer-close]").focus();
    },
    review(result) {
      state.focusReview = result.message_id;
      selectTab("insights");
    },
  };

  $("[data-drawer-close]").addEventListener("click", () => {
    ui.drawer.hidden = true;
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !ui.drawer.hidden) {
      ui.drawer.hidden = true;
    }
  });

  // Plays the stages: the dot form morphs while sections appear in order.
  function reveal(sections, modelParts, result) {
    const proxy = { s: 0 };
    if (morph) {
      morph.setData(shapeData(result));
      morph.setStage(0);
    }
    if (reduced) {
      if (morph) {
        morph.setStage(7);
      }
      return;
    }
    gsap.set(sections, { autoAlpha: 0, y: 14 });
    gsap.set(modelParts, { autoAlpha: 0, y: 10 });
    const tl = gsap.timeline();
    tl.to(proxy, {
      s: 7,
      duration: 2.4,
      ease: "power1.inOut",
      onUpdate: () => morph && morph.setStage(proxy.s),
    });
    sections.forEach((el, i) => {
      tl.to(el, { autoAlpha: 1, y: 0, duration: 0.45, ease: "power3.out" }, 0.12 + i * 0.28);
    });
    tl.to(modelParts, { autoAlpha: 1, y: 0, duration: 0.5, stagger: 0.08, ease: "power3.out" }, 2.2);
  }

  async function run() {
    const text = ui.text.value.trim();
    if (!text || state.busy) {
      return;
    }
    state.busy = true;
    ui.send.disabled = true;
    ui.error.hidden = true;
    ui.status.textContent = "Running…";
    try {
      const result = await client.understand(text, state.pack);
      ui.result.classList.remove("is-stale");
      const sections = renderResult(ui.result, result, text, tip, actions);
      const modelParts = renderModel(ui.model, result);
      ui.status.textContent = `${result.timing_ms.total} ms · ${result.pack_version}${client.live ? "" : " · replay"}`;
      reveal(sections, modelParts, result);
    } catch (error) {
      ui.status.textContent = "Last request failed";
      showError(error);
    } finally {
      state.busy = false;
      ui.send.disabled = false;
    }
  }

  ui.form.addEventListener("submit", (event) => {
    event.preventDefault();
    run();
  });
  ui.text.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      run();
    }
  });

  // Tabs with arrow-key support.
  const tabs = $$("[role=tab]");
  function selectTab(id) {
    for (const tab of tabs) {
      const on = tab.dataset.tab === id;
      tab.setAttribute("aria-selected", String(on));
      tab.tabIndex = on ? 0 : -1;
      $("#view-" + tab.dataset.tab).hidden = !on;
    }
    if (id === "packs") {
      refreshPacks();
      renderCompare($("[data-compare]"), client);
    }
    if (id === "benchmark") {
      renderBenchmark($("[data-bench]"), client);
    }
    if (id === "insights") {
      renderInsights($("[data-insights]"), client, state.pack);
      renderReview($("[data-review]"), client, state.pack, state.focusReview, (text) => {
        ui.text.value = text;
        selectTab("live");
        run();
      });
    }
  }
  tabs.forEach((tab, i) => {
    tab.addEventListener("click", () => selectTab(tab.dataset.tab));
    tab.addEventListener("keydown", (event) => {
      const step = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
      if (!step) {
        return;
      }
      const next = tabs[(i + step + tabs.length) % tabs.length];
      next.focus();
      selectTab(next.dataset.tab);
    });
  });
  $("[data-review-refresh]").addEventListener("click", () => selectTab("insights"));

  await client.connect(initialBase());
  paintConnection();
  await refreshPacks();
  ui.text.value = samples[0].text;
}
