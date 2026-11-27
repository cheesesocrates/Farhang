# ADR-0007: Concepts and Intents Shared; Packs Own Surface/Canonical

**Status:** Accepted

**Context.** Zero-label transfer to a new language (H4) requires a language-independent meaning layer (DESIGN §6.1: "this is the core idea; every design choice should protect it").

**Decision.** Concepts live in `config/concepts.yaml`, and intents and signatures in `config/intents/<domain>.yaml`, both outside `packs/`. A pack may only **reference** concept ids (in `phrases.tsv`). It never defines them. The pack validator rejects unknown concept ids.

**Alternatives considered.** Per-pack intent models: need labels in every language, which defeats the claim.

**Consequences.**
- \+ A new language only maps its words onto existing concepts.
- − A genuinely new notion needs a shared concept, added through a change request to the Integrator.
