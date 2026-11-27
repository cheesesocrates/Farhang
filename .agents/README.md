# .agents/: Coordination Files

Agents coordinate through files, not chat. See `docs/05-agents/parallel-execution-protocol.md`.

```
.agents/
  claims/      <WP-ID>.md          one per active or released WP
  handoffs/    <WP-ID>.md          status, what was done, how verified, open items
  requests/    <YYYYMMDD-HHMM>-<WP>-<slug>.md   change requests to other owners
```

Ownership: each WP writes only its own claim and handoff files. A request file is created by the requester. The owner of the target appends a `resolution:` block. Nobody deletes another WP's files.

---

## Claim template: `.agents/claims/<WP-ID>.md`

```
wp: <WP-ID>
agent: <tool/session label, e.g. "claude-code session 2">
claimed_at: <ISO-8601, Asia/Karachi>
branch: wp/<WP-ID>-<slug>
worktree: ../farhang-wt/<WP-ID>
status: claimed | in_progress | blocked | review | released
write_set:
  - <paths copied from work-packages.md>
notes: <optional>
```

## Handoff template: `.agents/handoffs/<WP-ID>.md`

```
wp: <WP-ID>
status: review | blocked | at-risk
updated_at: <ISO-8601>
branch: wp/<WP-ID>-<slug>
head_commit: <sha>

## Done
- <bullet per acceptance criterion, with evidence>

## Tests
- command: python -m pytest tests/<area> -q
- result: <paste summary line>
- full suite: <paste summary line, note pre-existing failures and their owners>

## Contract
- changes requested: <request files or "none">
- deviations: <none, or each with rule ID and justification>

## Rules check
- R-IDs consciously considered: <list>

## Open items / risks
- <...>

## For the integrator
- merge notes, follow-ups, files generated
```

## Change request template: `.agents/requests/<YYYYMMDD-HHMM>-<WP>-<slug>.md`

```
from: <WP-ID>
target: <path>
owner: <WP-ID that owns target>
blocking: yes | no
reason: |
  <one paragraph>
proposal: |
  <exact diff, signature or content>
test: <path of a failing test in the requester's own test folder, if any>

resolution:            # appended by the owner of target
  decision: accepted | rejected | modified
  by: <WP-ID or owner>
  at: <ISO-8601>
  commit: <sha>
  note: <...>
```
