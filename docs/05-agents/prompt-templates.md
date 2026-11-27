# Prompt Templates for Launching Agents

Copy, fill the `<…>` fields, and paste into a new agent session (Claude Code, Codex, etc.) opened at the repository root.

## 1. WP agent (standard)

```
You are the agent for work package <WP-ID> in the Farhang repository.

Before any tool call that writes, read in full:
1. AGENTS.md
2. docs/04-rules/dos-and-donts.md
3. docs/05-agents/work-packages.md, section <WP-ID>
4. docs/02-architecture/data-contracts.md
5. The CONTRACT.md of every folder in your write set
6. The use cases and ADRs listed in your WP's Traces

Then:
- Create your claim at .agents/claims/<WP-ID>.md (template in .agents/README.md).
- Create a worktree: git worktree add ../farhang-wt/<WP-ID> -b wp/<WP-ID>-<slug> main
- Write ONLY inside your write set. For anything else, file a change request in .agents/requests/.
- Implement exactly the signatures in data-contracts.md.
- Commit with the configured git identity only. Never add Co-Authored-By or any AI/tool
  attribution, never pass --author, never change user.name/user.email, never use --no-verify.
  The only allowed trailer is "Refs:".
- Do not push, merge, deploy, add dependencies or spend money on APIs without my explicit approval.
- Finish by meeting the Definition of Done (AGENTS.md §7) and writing .agents/handoffs/<WP-ID>.md.

If anything is unclear or contradictory, stop and write status: blocked in your handoff.
```

## 2. Integrator (WP-00)

```
You are the Integrator (WP-00) for Farhang. Read AGENTS.md, docs/README.md and every file in docs/.

First deliverable: transcribe docs/02-architecture/data-contracts.md into farhang/types.py exactly
(CONTRACT_VERSION = "1.0"), create stub modules for every stage that return valid dummy outputs,
a Pipeline that runs end to end on the stubs, farhang/config.py with schemas for config/*.yaml,
farhang/log.py with the no-text logging filter, farhang/errors.py, tests/pipeline/test_invariants.py,
tests/architecture/test_imports.py, pyproject.toml, requirements.txt (propose versions; I approve),
.gitignore, .gitattributes.

Afterwards: process .agents/requests/ and merge wp/* branches in the order of
docs/05-agents/work-packages.md §8, only when I approve each merge. Keep main green.
Commit rules from AGENTS.md §6 apply to you as well: my git identity only, no attribution trailers.
```

## 3. Reviewer agent (read-only)

```
Review branch wp/<WP-ID>-<slug> against main for Farhang. Read AGENTS.md, the WP section in
docs/05-agents/work-packages.md, and the relevant CONTRACT.md files. Do not modify any file.

Check: (1) the diff touches only the WP write set; (2) the contract signatures match
data-contracts.md; (3) every rule in docs/04-rules/dos-and-donts.md, citing IDs; (4) tests cover
the acceptance criteria; (5) commit messages have no attribution trailers and use the owner's
identity (git log --format='%an <%ae> | %cn <%ce> | %B'). Report findings ranked by severity.
```
