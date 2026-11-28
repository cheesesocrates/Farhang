from: WP-E7
target: farhang/types.py
owner: WP-00 (Integrator)
blocking: no
reason: |
  `entities.resolve(tokens, pack, now)` receives only `NormToken` values, but
  `EntityMatch.span` must be character offsets into the original text
  (data-contracts.md §2, "Offsets are character offsets into the original request text").
  `NormToken` carries no offsets, so the entities stage cannot recover the true original
  positions from its inputs. The same gap applies to `ConceptHit.token_idxs`, which is why
  `UnderstandResult.token_spans` was added in v1.1 — but that field is only available after
  the pipeline has run, not inside the stage.
  Today WP-E7 reconstructs the message by re-joining token text, which equals the original
  offsets for a message whose only separators are single spaces and whose punctuation is
  attached to words — the common case and every fixture — but drifts on repeated spaces,
  tabs, or spacing around punctuation. The stage already prefers real offsets when
  `NormToken` has `start`/`end`, so accepting this request is a no-op for the tests (see
  `test_resolve_uses_token_offsets_when_normtoken_provides_them`).
proposal: |
  Add two optional fields to `NormToken` in `farhang/types.py` (backward compatible):

      class NormToken(BaseModel):
          ...
          start: int | None = None   # char offset into the original message
          end: int | None = None     # char offset into the original message

  and set them in `normalise.normalise()` from the matching `Token.start` / `Token.end`.
  No other stage changes. `EntityMatch.span` then always uses original offsets.
test: tests/entities/test_pipeline_integration.py::test_resolve_uses_token_offsets_when_normtoken_provides_them
