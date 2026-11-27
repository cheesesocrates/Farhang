# ADR-0001: Modular Monolith with a Pipes-and-Filters Pipeline

**Status:** Accepted

**Context.** We have a 24-hour build, one deployment link, CPU-only inference and a < 50 ms p50 target. Each stage must be inspectable and replaceable (DESIGN §5.1).

**Decision.** One Python 3.11 package `farhang/`, one process. The request path is an ordered list of pure stage functions with typed I/O (`farhang/types.py`). Composition happens only in `farhang/pipeline.py`. Stage modules never import each other.

**Alternatives considered.**
- Microservices per stage: network overhead and deployment complexity, with no benefit at this scale.
- A single monolithic function: untestable, and it blocks parallel work.

**Consequences.**
- \+ Low latency, trivial deploy, each stage unit-testable and ownable by one agent.
- \+ Swapping a stage means replacing one module.
- − One stage crash fails the request. Acceptable: we fail fast with typed errors.
