# CONTRACT: `state/` (runtime data: never committed)

## Purpose
Append-only files written by the running service. Git-ignored (only this contract is committed).

## Layout
```
state/
  overlays/<pack>.jsonl    OverlayEdge per line (learning loop)        written by farhang/learning.py
  labels/<pack>.jsonl      corrected intent examples (masked text)      written by farhang/learning.py
  insights/<pack>.jsonl    ResultRecord per message (no text fields)    written by farhang/insights.py
```

## Rules
- Append-only, one JSON object per line, UTF-8, LF. Writes hold a process lock + OS file lock and fsync.
- **No raw PII, no original text.** Labels hold masked normalised text only. Insights hold no text at all.
- The location comes from `FARHANG_STATE_DIR` (default `./state`). On free hosting it is ephemeral, as documented in Limitations.
- Agents never commit anything from here and never hand-edit these files on a running instance.
- To reset the demo: stop the service, delete the files, start again.
