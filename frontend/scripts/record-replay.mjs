// Records real API responses for offline replay. Arg: API base URL.
import { readFileSync, writeFileSync } from "node:fs";
import { execSync } from "node:child_process";

const base = process.argv[2] ?? "http://127.0.0.1:8765";

// UI samples written for the interface; never benchmark test items.
const samples = [
  {
    id: "transfer",
    label: "Money left, never arrived",
    pack: "ur-roman-en",
    text: "assalam o alaikum mere acc se 5k kat gaye easypaisa pe bheje the mila nhi, cnic 12345-6789012-3",
  },
  {
    id: "fraud",
    label: "Caller asking for an OTP",
    pack: "ur-roman-en",
    text: "koi bank se bol raha tha otp batao warna account band ho jayega",
  },
  {
    id: "unseen",
    label: "A spelling it has never seen",
    pack: "ur-roman-en",
    text: "mere pyse kat gaye lekin transfer nahi hua",
  },
  {
    id: "card",
    label: "Block my card",
    pack: "ur-roman-en",
    text: "please mera card block kar do, 0300-1234567 pe call karo",
  },
  {
    id: "vague",
    label: "Too open for a template",
    pack: "ur-roman-en",
    text: "mujhe app ke baare mein kuch poochna tha",
  },
  {
    id: "hinglish",
    label: "Same problem, Hindi-English",
    pack: "hi-roman-en",
    text: "mere account se paise kat gaye lekin mile nahi",
  },
];

async function getJson(path) {
  const res = await fetch(base + path);
  return { status: res.status, body: await res.json() };
}

async function understand(sample) {
  const res = await fetch(base + "/v1/understand", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ text: sample.text, pack: sample.pack, explain: true }),
  });
  return await res.json();
}

const sha = execSync("git rev-parse --short=12 HEAD").toString().trim();
const intentsYaml = readFileSync("../config/intents/banking.yaml", "utf8");
const intents = [...intentsYaml.matchAll(/^ {2}([a-z_]+):\s*$/gm)].map((m) => m[1]);
const health = await getJson("/health");
const packs = await getJson("/v1/packs");
const responses = {};
for (const sample of samples) {
  responses[sample.id] = await understand(sample);
}
const graph = {};
for (const surface of ["pese", "pyse", "nhi"]) {
  graph[surface] = (await getJson("/v1/graph/explain?surface=" + surface + "&pack=ur-roman-en")).body;
}
const review = await getJson("/v1/review?pack=ur-roman-en&status=open");
const insights = await getJson("/v1/insights?pack=ur-roman-en");
const benchmark = await getJson("/v1/benchmark");

const replay = {
  recorded_at: new Date().toISOString(),
  source_commit: sha,
  contract_version: health.body.contract_version,
  note: "Real responses from the Farhang API, replayed when no live API is set.",
  samples,
  intents,
  health: health.body,
  packs: packs.body,
  responses,
  graph,
  review: review.body,
  insights: insights.body,
  benchmark: benchmark,
};

writeFileSync("src/data/replay.json", JSON.stringify(replay, null, 2));
console.log("recorded", Object.keys(responses).length, "responses at", sha);
