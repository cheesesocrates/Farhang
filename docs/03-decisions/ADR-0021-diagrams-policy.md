# ADR-0021: No Use Case Diagrams; Excalidraw Only Where Needed

**Status:** Accepted (owner instruction, 2026-11-28)

**Decision.**
- Use cases are documented as text: a catalogue plus fully dressed extended use cases. **No use case diagrams.**
- No Mermaid, PlantUML or other diagram-as-code anywhere in the repository.
- A diagram that is genuinely necessary is drawn in **Excalidraw** and stored as `docs/diagrams/<name>.excalidraw` with a `.png` export next to it, referenced from the text. The text remains authoritative.
- Currently the only diagram is the architecture/pipeline overview.

**Consequences.**
- \+ Docs stay readable in any viewer and diff cleanly.
- − Readers who prefer visuals rely on the one overview diagram.
