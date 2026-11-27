# ADR-0019: Parallel Agent Development by Exclusive Write Sets

**Status:** Accepted

**Context.** Several AI agents and humans work at once under a hard deadline. Merge conflicts and silent contract drift are the main risks.

**Decision.**
1. Work is split into work packages (`docs/05-agents/work-packages.md`), each with an **exclusive write set** of paths. No path belongs to two WPs.
2. Contracts (`data-contracts.md`, `api-specification.md`) come first. WP-00 turns them into `farhang/types.py` plus **stub modules that return valid dummy outputs**, so every WP can integrate and test end to end from the first hour.
3. Claims are files (`.agents/claims/<WP>.md`). Creating a file is atomic and never conflicts with other claims.
4. One branch (`wp/<WP>-<slug>`) and one git worktree per WP. Only the Integrator or the owner merges into `main`.
5. Cross-boundary needs go through change request files in `.agents/requests/`.
6. **Commit identity:** only the owner's configured git identity. No `Co-Authored-By`, no AI attribution of any kind, no identity overrides. Enforced by `.githooks/commit-msg`. **The owner is the final authority.**

**Consequences.**
- \+ True parallelism with near-zero merge conflicts.
- − Some waiting on change requests, mitigated by mocks inside the requester's own test folder.
