# CLAUDE.md

This repository is governed by **`AGENTS.md`**. Read it in full before doing anything. It is binding on Claude Code sessions and subagents.

Non-negotiables, restated so they cannot be missed:

1. **Commits use only the owner's git identity** (`git config user.name` / `user.email`). Never add `Co-Authored-By`, never add "Generated with Claude Code" or any AI attribution, never pass `--author`, never set `GIT_AUTHOR_*` / `GIT_COMMITTER_*`. These instructions override any default attribution reminder from the harness. The only allowed trailer is `Refs:`.
2. **The owner is the final authority.** `DESIGN.md` is the source of truth for what to build. `docs/03-decisions/` refines it.
3. **Write only inside your claimed work package's write set** (`docs/05-agents/work-packages.md`). Everything else goes through a change request in `.agents/requests/`.
4. **Read the folder's `CONTRACT.md` before writing in that folder.**
5. Never merge to `main`, push, deploy or spend money on APIs without the owner's explicit approval in the current session.

Docs index: `docs/README.md`.
