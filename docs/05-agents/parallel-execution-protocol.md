# Parallel Execution Protocol

How several agents work on Farhang at the same time without colliding. It complements `AGENTS.md` (rules) and `work-packages.md` (who owns what).

## 1. Roles

| Role | Who | Can |
|---|---|---|
| Owner | The repository owner | Everything. Final authority. Approves merges to `main`, pushes, deploys, spending, benchmark freeze, ADRs |
| Integrator | WP-00 holder (owner or a designated agent) | Edits shared files, applies change requests, merges `wp/*` into `main` **when the owner allows**, keeps `main` green |
| WP agent | Any agent with an active claim | Writes only inside its WP's write set, on its own branch, in its own worktree |

## 2. Lifecycle of a WP (agent's checklist)

1. **Pick** an `available` WP whose deps are `done` (or *stub ok*). Check `.agents/claims/` for an existing claim.
2. **Claim:** create `.agents/claims/<WP>.md` (template in `.agents/README.md`). Commit it **on `main` through the integrator**, or (simpler, default) on your own branch as your first commit. Then tell the owner/integrator, who confirms no duplicate.
3. **Set up the worktree:**
   ```
   git fetch origin            # only if a remote exists and the owner allows network
   git worktree add ../farhang-wt/<WP> -b wp/<WP>-<slug> main
   cd ../farhang-wt/<WP>
   git config core.hooksPath .githooks   # hooks apply in every worktree once set in the main repo; verify with: git config core.hooksPath
   git config user.name; git config user.email   # must print the owner's identity; if empty -> STOP and ask
   ```
4. **Read** `AGENTS.md`, your WP section, the `CONTRACT.md` of each folder you write to, the referenced UCs and ADRs.
5. **Work** in small commits (`AGENTS.md` §6 format). Stage explicit paths only: `git add farhang/privacy.py tests/privacy/`.
6. **Need something outside your write set?** Write a change request. Continue with mocks inside your own test folder.
7. **Rebase** on the latest `main` before handoff: `git rebase main`. Resolve conflicts only inside your write set. A conflict outside it means you touched something you should not have.
8. **Verify:** `python -m pytest tests/<area> -q`, then `python -m pytest -q`.
9. **Handoff:** write `.agents/handoffs/<WP>.md` with `status: review`.
10. **Integrator merges** (fast-forward or `--no-ff` with a plain message; no attribution trailers), runs the full suite on `main`, sets your claim `status: released`, and the WP becomes `done`.

## 3. Conflict avoidance rules

| Situation | Rule |
|---|---|
| Two agents want the same WP | First claim file committed wins. The second picks another WP |
| Two WPs need to change the same shared file | Both write change requests. The integrator makes one combined change |
| Contract change needed | Change request → integrator edits `data-contracts.md` + `types.py`, bumps `CONTRACT_VERSION`, notes it in `.agents/handoffs/WP-00.md`. Affected WPs rebase |
| Your tests fail because of another WP's merged code | Do not fix it. Write `status: blocked` in your handoff, naming the failing test and the owning WP |
| You find a bug in another WP's file | Change request with a failing test attached (in your own test folder) |
| Generated files (`results/`, `build/`) | Only the owning WP's script writes them. Never hand-edit |

## 4. Merge order

The integrator merges in dependency order from `work-packages.md` §8. Within a wave, smallest diff first. After each merge, the full test suite runs. If it fails, the merge is reverted (`git revert -m 1`), never force-reset.

## 5. Communication channels (files, not chat)

| Need | File |
|---|---|
| "I am working on X" | `.agents/claims/<WP>.md` |
| "I need Y changed" | `.agents/requests/<YYYYMMDD-HHMM>-<WP>-<slug>.md` |
| "X is done / blocked" | `.agents/handoffs/<WP>.md` |
| Contract changed | `.agents/handoffs/WP-00.md`, section "Contract changes" |

Agents read these files at the start of each session and before each rebase.

## 6. Running several agents (owner's guide)

- Launch one agent per WP using `docs/05-agents/prompt-templates.md`.
- Recommended concurrency: ≤ 6 active WP agents, plus the integrator.
- Never give two agents overlapping write sets, even "temporarily".
- Agents never push or merge unless you explicitly say so in that agent's session.

## 7. Time-boxing

Each WP has an implicit time box of its wave's window. At 75% of the window without the DoD in sight, the agent writes `status: at-risk` in its handoff, with a proposed scope cut aligned with the DESIGN §14.3 cut list. The owner decides.
