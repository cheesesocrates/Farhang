"""Extend a pack's seed lexicon from human variant groups (e.g. Dakshina `fit_groups.json`).

Each group is the set of romanizations people used for one Urdu word. The canonical is the
seed canonical if any form is already in the seed lexicon, otherwise the group's first form in
frequency order as stored (the build step keeps forms sorted; ties are fine because every form
of the group maps to the same canonical). Forms shared by two groups are ambiguous and skipped;
seed rows and homographs are never changed.

  python benchmark/external/adapt_lexicon.py --groups <fit_groups.json> --pack-dir <packs/ur-roman-en>
      [--source-label "Dakshina v1.0 (CC BY-SA 4.0)"]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path


def _seed(path: Path) -> dict[str, tuple[str, str]]:
    seed: dict[str, tuple[str, str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines()[1:]:
        cols = line.split("\t")
        if len(cols) >= 3 and not line.startswith("#"):
            seed.setdefault(cols[0].strip().lower(), (cols[1].strip().lower(), cols[2].strip().upper()))
    return seed


def adapt(groups: dict[str, list[str]], pack_dir: Path, label: str) -> dict:
    seed = _seed(pack_dir / "seed_lexicon.tsv")
    homographs = {ln.strip().lower() for ln in (pack_dir / "homographs.txt").read_text(encoding="utf-8").splitlines()
                  if ln.strip() and not ln.startswith("#")}
    owners = Counter(f for forms in groups.values() for f in set(forms))
    rows: list[tuple[str, str, str]] = []
    seen = set(seed)
    stats = Counter()
    for _nat, forms in sorted(groups.items()):
        forms = [f for f in forms if owners[f] == 1 and f not in homographs]
        if len(forms) < 2:
            stats["groups_too_small"] += 1
            continue
        known = [seed[f] for f in forms if f in seed]
        canonical, lid = known[0] if known else (forms[0], "UR")
        if lid != "UR":
            stats["groups_mapped_to_non_ur"] += 1
            continue
        added = 0
        for f in [canonical, *forms]:
            if f not in seen:
                rows.append((f, canonical, "UR"))
                seen.add(f)
                added += 1
        stats["groups_used"] += bool(added)
    with (pack_dir / "seed_lexicon.tsv").open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(f"# --- variant groups from {label} ---\n")
        for f, c, lid in rows:
            fh.write(f"{f}\t{c}\t{lid}\n")
    stats["rows_added"] = len(rows)
    return dict(stats)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--groups", type=Path, required=True)
    ap.add_argument("--pack-dir", type=Path, required=True)
    ap.add_argument("--source-label", default="Dakshina v1.0 romanized Urdu (CC BY-SA 4.0)")
    a = ap.parse_args(argv)
    groups = json.loads(a.groups.read_text(encoding="utf-8"))
    sys.stdout.write(json.dumps(adapt(groups, a.pack_dir, a.source_label)) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
