// Farhang API client with a clearly labelled offline replay of real responses.
import replay from "../data/replay.json";

const STORE_KEY = "farhang.api";

export class ApiError extends Error {
  constructor(code, detail, status = 0, requestId = null) {
    super(detail);
    this.code = code;
    this.detail = detail;
    this.status = status;
    this.requestId = requestId;
  }
}

function readStore() {
  try {
    return localStorage.getItem(STORE_KEY) || "";
  } catch {
    return "";
  }
}

function writeStore(value) {
  try {
    if (value) {
      localStorage.setItem(STORE_KEY, value);
    } else {
      localStorage.removeItem(STORE_KEY);
    }
  } catch {
    return;
  }
}

// API base from ?api=, then this browser's saved value, then the build env.
export function initialBase() {
  const param = new URLSearchParams(location.search).get("api");
  if (param) {
    writeStore(param);
    return param;
  }
  return readStore() || import.meta.env.PUBLIC_FARHANG_API || "";
}

async function fetchWithTimeout(url, options = {}, ms = 15000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), ms);
  try {
    return await fetch(url, { ...options, signal: controller.signal });
  } finally {
    clearTimeout(timer);
  }
}

function copy(value) {
  return JSON.parse(JSON.stringify(value));
}

export function createClient() {
  const state = { mode: "replay", base: "", health: replay.health, reason: "" };

  async function connect(url) {
    const base = (url || "").trim().replace(/\/+$/, "");
    writeStore(base);
    state.base = base;
    if (!base) {
      state.mode = "replay";
      state.health = replay.health;
      state.reason = "";
      return status();
    }
    try {
      const res = await fetchWithTimeout(base + "/health", {}, 4000);
      const body = await res.json();
      if (res.ok && body.status === "ok") {
        state.mode = "live";
        state.health = body;
        state.reason = "";
      } else {
        state.mode = "replay";
        state.reason = body.status === "starting" ? "API is still warming up." : "API health check failed.";
      }
    } catch {
      state.mode = "replay";
      state.reason = "API unreachable from this browser.";
    }
    return status();
  }

  function status() {
    return {
      mode: state.mode,
      base: state.base,
      health: state.health,
      reason: state.reason,
      recordedAt: replay.recorded_at,
      commit: replay.source_commit,
    };
  }

  async function call(path, options = {}) {
    let res;
    try {
      res = await fetchWithTimeout(state.base + path, options);
    } catch {
      throw new ApiError("unavailable", "Service unavailable. Retry.", 0);
    }
    let body = null;
    try {
      body = await res.json();
    } catch {
      body = null;
    }
    if (!res.ok) {
      const requestId = body?.request_id || res.headers.get("x-request-id");
      const detail = body?.detail || (res.status >= 500 ? "Service unavailable. Retry." : "Request failed.");
      throw new ApiError(body?.error || "http_" + res.status, detail, res.status, requestId);
    }
    return body;
  }

  function post(path, payload) {
    return call(path, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(payload),
    });
  }

  function readOnly() {
    return new ApiError("replay_readonly", "Replay is read-only. Connect a live API to write corrections.");
  }

  return {
    connect,
    status,
    get live() {
      return state.mode === "live";
    },

    async understand(text, pack) {
      if (state.mode === "live") {
        return post("/v1/understand", { text, pack, explain: true });
      }
      const hit = replay.samples.find((s) => s.text === text.trim() && s.pack === pack);
      if (!hit) {
        throw new ApiError(
          "replay_miss",
          "Replay only holds the recorded samples. Pick one, or connect a live API to run your own message.",
        );
      }
      return copy(replay.responses[hit.id]);
    },

    async packs() {
      return state.mode === "live" ? call("/v1/packs") : copy(replay.packs);
    },

    async graph(surface, pack) {
      if (state.mode === "live") {
        const query = new URLSearchParams({ surface, pack });
        return call("/v1/graph/explain?" + query);
      }
      const hit = replay.graph[surface];
      if (!hit || hit.pack !== pack) {
        throw new ApiError("replay_miss", "This neighbourhood was not recorded. Connect a live API to explore it.");
      }
      return copy(hit);
    },

    async review(pack) {
      if (state.mode === "live") {
        const query = new URLSearchParams({ pack, status: "open" });
        return call("/v1/review?" + query);
      }
      const items = replay.review.items.filter((item) => item.pack === pack);
      return copy({ items });
    },

    async feedback(payload) {
      if (state.mode !== "live") {
        throw readOnly();
      }
      return post("/v1/feedback", payload);
    },

    async dismiss(messageId) {
      if (state.mode !== "live") {
        throw readOnly();
      }
      return post("/v1/review/" + encodeURIComponent(messageId) + "/dismiss", {});
    },

    async insights(pack) {
      if (state.mode === "live") {
        return call("/v1/insights?" + new URLSearchParams({ pack }));
      }
      return copy(replay.insights);
    },

    async benchmark() {
      if (state.mode === "live") {
        return call("/v1/benchmark");
      }
      const recorded = replay.benchmark;
      if (recorded.status !== 200) {
        throw new ApiError("not_found", recorded.body.detail, recorded.status);
      }
      return copy(recorded.body);
    },
  };
}

export const samples = replay.samples;
export const intents = replay.intents;
