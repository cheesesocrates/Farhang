from: WP-E7
target: packs/*/numbers.yaml and farhang/packs.py (NumberRules loader)
owner: WP-E6 (packs.py, packs/_schema, packs/_template); pack content by WP-K1 / WP-K2
blocking: no
reason: |
  `farhang/entities.py` parses "N unit before/after" relative dates ("3 din pehle",
  "2 hafte baad"). The unit words, their day values, and the past/future markers are
  currently a module-level table in `entities.py`. That is language vocabulary in code,
  which R-30 says belongs in the pack. It is not yet blocking because the table is small and
  shared by both shipped packs, but it should move to pack data before a third pack needs
  different words.
proposal: |
  Extend `NumberRules` with one optional field (default empty, backward compatible):

      date_units: dict[str, int] = {}          # din: 1, hafte: 7, mahine: 30, saal: 365
      past_markers: tuple[str, ...] = ()        # pehle, ago, ...
      future_markers: tuple[str, ...] = ()      # baad, after, ...

  loaded from `numbers.yaml` the same way `relative_days` is. `entities.py` already reads
  `pack.numbers`; switching the two tables to `pack.numbers.date_units` etc. is a small,
  local change once the field exists. Until then the current in-code table is documented and
  listed here.
test: tests/entities/test_dates.py::test_n_unit_before_and_after
