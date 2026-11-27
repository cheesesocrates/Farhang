# Git and Commit Policy

Binding. Summarised in `AGENTS.md` §6. This is the full version.

## 1. Identity: the owner's name only

- Every commit's **author** and **committer** is the repository owner, exactly as configured in `git config user.name` / `git config user.email` on the owner's machine.
- Agents **read** the identity. They never **write** it.
- Forbidden, without exception:
  - `git config user.name …` / `git config user.email …` (any scope)
  - `git -c user.name=… commit`
  - `git commit --author=…`
  - environment variables `GIT_AUTHOR_NAME`, `GIT_AUTHOR_EMAIL`, `GIT_COMMITTER_NAME`, `GIT_COMMITTER_EMAIL`
  - `Co-Authored-By:` trailers (for anyone: AI, teammate, tool)
  - `Signed-off-by:` added by an agent
  - "Generated with …", "🤖", "Claude", "Codex", "Copilot", "Cursor", "AI-assisted" or any tool or model attribution in the subject, body or trailers
  - `noreply@anthropic.com` or any bot email
- If `git config user.name` or `user.email` is empty: **stop** and ask the owner. Never fill it in.
- **The owner is the final authority.** If the owner gives a different instruction in a session, follow the owner.

## 2. Enforcement

`.githooks/commit-msg` rejects commit messages containing forbidden trailers or attribution. It also rejects a commit whose author or committer identity (as git reports it to the hook) differs from the configured `user.name`/`user.email`.

One-time setup by the owner (agents verify it, never change it):

```
git config core.hooksPath .githooks
```

Bypassing hooks (`--no-verify`, `-n`, `core.hooksPath` changes, `HUSKY=0`-style tricks) is forbidden.

## 3. Branches

| Branch | Who writes | Rule |
|---|---|---|
| `main` | Integrator/owner only | Always green. No direct agent commits |
| `wp/<WP>-<slug>` | The WP's agent | One per WP. Delete after merge (owner/integrator) |
| `fix/<slug>` | Owner/integrator | Post-merge hotfixes |

Tags: `benchmark-v1`, `benchmark-v1-hi`, `submission`. Created only by the owner.

## 4. Commit messages

```
<type>(<scope>): <imperative summary, ≤ 72 chars, no trailing period>

<body: what and why, wrapped at 72. Optional for trivial changes.>

Refs: <WP-ID>[, UC-xx][, FR-xx][, ADR-xxxx][, R-xx]
```

- `type`: `feat`, `fix`, `test`, `docs`, `data`, `eval`, `refactor`, `perf`, `chore`.
- `scope`: the module or folder (`privacy`, `lid`, `normalise`, `api`, `web`, `referee`, `pack-ur`, …).
- `Refs:` is the only trailer allowed.
- One logical change per commit. Tests go in the same commit as the code they test.

Good:
```
fix(normalise): never infer clusters for homograph surfaces

Inference attached "main" to UR:mein via phonetic key. Homographs now
use only seed and human edges, per BR-12.

Refs: WP-E5, FR-12, R-15
```

Rejected by the hook:
```
feat(api): add feedback endpoint

Co-Authored-By: Some Assistant <noreply@example.com>
```

## 5. Staging and content rules

- Stage explicit paths inside your write set. Never `git add -A`, `git add .` or `git commit -a` from the repo root.
- Never commit: secrets, `.env*`, `state/`, `data/human/raw/`, model weights > 5 MB, notebooks with outputs containing data, OS files.
- Never rewrite published history. Never force-push. Never delete branches you do not own.
- Line endings: LF (`.gitattributes` from WP-00).

## 6. Remote

- Remote `origin` = `https://github.com/m-ali1122/Farhang.git`.
- Pushing, opening PRs and creating releases require the owner's explicit "yes" in the current session.
- The repository must be public before submission (DESIGN §4). The owner makes that switch.
