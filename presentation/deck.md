# Farhang: understand the customer's words

Draft pitch outline. Benchmark, deployment and owner approval are pending. Use the [architecture export](../docs/diagrams/farhang-architecture.png); replace no result placeholders until checked against the final score file.

---

# The problem

Banking customers mix Roman Urdu and English, often with inconsistent spelling. Intent, urgency and sensitive information can be hard to handle consistently. Use team-written, fake-PII examples verified on the actual build; do not use benchmark messages.

---

# The approach

Farhang is a language understanding and routing layer before an application's LLM. It makes each stage inspectable and prepares a masked payload when escalation to an LLM is needed.

---

# The pipeline

Show the [architecture export](../docs/diagrams/farhang-architecture.png): privacy, language identification, normalisation, entities, concepts, intent and urgency, then routing. Critical fraud signals take human priority.

---

# Demonstration

Use the understanding view to inspect masking and token changes; show a fraud signal and its route. Use the review view for a verified correction and the graph view to inspect the path. Never use real PII.

---

# Evidence, pending

Frozen human-written benchmark and referee results are pending. Show intent accuracy, critical recall and calls avoided only after `results/scores.json` exists and each value and interval has been checked. The LLM baseline uses masked inputs and a consistent prompt and evaluation policy. Report negative findings too.

---

# Language packs

Roman Urdu–English and Hindi-English have separate packs. Pack phrases link to shared concepts and intent signatures; Hindi-English intent transfer without its own intent labels is a hypothesis awaiting evaluation. Do not present Hindi-English results as Roman Urdu results.

---

# Trust and limitations

Some training data is synthetic and labelled as such. Volunteer benchmark messages must contain fake PII only. AI coding assistants were used. Coverage is limited by the banking domain, sample diversity, annotation policy, masking and graph errors; no accuracy or savings claim is established yet.

---

# Next steps

Complete the frozen benchmark, fair baseline, uncertainty analysis and H1–H5 report; verify the deployed demo, disclosures and claims with the owner before submission. Farhang is designed for additional language packs; broader performance remains to be measured.
