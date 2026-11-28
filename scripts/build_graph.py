"""Build each pack's ``build/graph.json`` (WP-G1, DESIGN §6.2, KNOWLEDGE-GRAPH §4).

Offline only: reads a pack's ``pack.yaml``, ``seed_lexicon.tsv``, ``phrases.tsv``,
``gazetteer.tsv``, ``homographs.txt``, optional ``translations.tsv`` and ``corpus/``, then
writes canonical ``packs/<id>/build/graph.json`` plus ``build_report.md``. It never reads
``benchmark/`` and never mutates seed files.

Clustering is delegated to ``farhang.normalise.cluster`` when that module exposes a usable
``build_clusters``; while that WP-E5 module is still a stub (raises ``NotImplementedError``)
the build falls back to a **seed-only** graph and records the fallback in the report.

    python scripts/build_graph.py --all
    python scripts/build_graph.py --pack ur-roman-en --pack hi-roman-en
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from farhang.graph.store import load_store, write_graph_json  # noqa: E402
from farhang.normalise.phonetic import phonetic_key  # noqa: E402
from farhang.types import PhoneticRules  # noqa: E402

_ARABIC_RANGES = ((0x0600, 0x06FF), (0x0750, 0x077F), (0xFB50, 0xFDFF), (0xFE70, 0xFEFF))
_HISTOGRAM_BUCKETS = (1, 2, 3, 5, 10, 20, 50, 100)


def _is_arabic(text: str) -> bool:
    return any(any(lo <= ord(ch) <= hi for lo, hi in _ARABIC_RANGES) for ch in text)


def _script(text: str) -> str:
    return "arabic" if _is_arabic(text) else "latin"


def _norm(text: str) -> str:
    return " ".join(str(text).lower().split())


def _rows(path: Path) -> list[list[str]]:
    out: list[list[str]] = []
    if not path.exists():
        return out
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        cols = [c.strip() for c in line.split("\t")]
        if number == 1 and cols and cols[0].lower() in {"surface", "canonical", "canonical_phrase", "phrase"}:
            continue
        out.append(cols)
    return out


def _homographs(path: Path) -> set[str]:
    out: set[str] = set()
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            out.add(_norm(line))
    return out


def _phonetic_rules(pack_yaml: dict[str, Any]) -> PhoneticRules:
    phonetic = pack_yaml.get("phonetic") or {}
    subs = tuple((str(a), str(b)) for a, b in (phonetic.get("substitutions") or []))
    return PhoneticRules(
        max_repeat=int(phonetic.get("max_repeat", 2)),
        substitutions=subs,
        keep_first_letter=bool(phonetic.get("keep_first_letter", True)),
    )


def _corpus_counts(folder: Path) -> Counter[str]:
    counts: Counter[str] = Counter()
    if not folder.is_dir():
        return counts
    for path in sorted(folder.iterdir()):
        if not path.is_file() or path.suffix.lower() in {".md", ".yaml", ".yml", ".json"}:
            continue
        for token in path.read_text(encoding="utf-8").split():
            cleaned = "".join(ch for ch in token.lower() if ch.isalpha())
            if len(cleaned) >= 2:
                counts[cleaned] += 1
    return counts


def _cluster_module_backend() -> Any:
    """Return a callable ``build_clusters`` from WP-E5, or ``None`` when unavailable."""
    try:
        from farhang.normalise import cluster as cluster_module
    except Exception:  # pragma: no cover - import guard for a missing module
        return None
    candidate = getattr(cluster_module, "build_clusters", None)
    return candidate if callable(candidate) else None


def _git_sha(root: Path) -> str:
    try:
        out = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            capture_output=True, text=True, check=True,
        )
        return out.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def _seed_edges(seed: dict[str, tuple[str, str]]) -> list[tuple[str, str, float, str, int]]:
    """``(surface, cluster_id, weight, source, count)`` for every seed row (weight 1.0)."""
    edges: list[tuple[str, str, float, str, int]] = []
    seen: set[tuple[str, str]] = set()
    for surface, (canonical, lid) in seed.items():
        cluster_id = f"{lid}:{canonical}"
        if (surface, cluster_id) not in seen:
            seen.add((surface, cluster_id))
            edges.append((surface, cluster_id, 1.0, "seed", 1))
        if (canonical, cluster_id) not in seen:
            seen.add((canonical, cluster_id))
            edges.append((canonical, cluster_id, 1.0, "seed", 1))
    return edges


def _size_histogram(sizes: list[int]) -> dict[str, int]:
    histogram: dict[str, int] = {}
    lower = 1
    for upper in _HISTOGRAM_BUCKETS:
        histogram[f"{lower}-{upper}"] = sum(1 for n in sizes if lower <= n <= upper)
        lower = upper + 1
    histogram[f">{_HISTOGRAM_BUCKETS[-1]}"] = sum(1 for n in sizes if n > _HISTOGRAM_BUCKETS[-1])
    return histogram


def _candidate_pairs(surfaces: list[str], rules: PhoneticRules) -> list[tuple[str, str]]:
    """Surface pairs that share a phonetic key (cheap candidate set for clustering)."""
    buckets: dict[str, list[str]] = defaultdict(list)
    for surface in surfaces:
        buckets[phonetic_key(surface, rules)].append(surface)
    pairs: list[tuple[str, str]] = []
    for members in buckets.values():
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                pairs.append((members[i], members[j]))
    return pairs


def _read_clusters(result: Any) -> dict[str, list[str]] | None:
    """Normalise WP-E5's ``Clusters`` return into ``cluster_id -> [surfaces]`` or ``None``."""
    if isinstance(result, dict):
        mapping = result
    else:
        for attribute in ("clusters", "assignments", "groups"):
            mapping = getattr(result, attribute, None)
            if isinstance(mapping, dict):
                break
        else:
            return None
    if not mapping or not all(isinstance(v, (list, tuple, set)) for v in mapping.values()):
        return None
    return {str(cluster): sorted({str(s) for s in members}) for cluster, members in mapping.items()}


def _try_clusters(
    surfaces: list[str], rules: PhoneticRules, homographs: set[str], seed_map: dict[str, tuple[str, str]],
) -> tuple[list[tuple[str, str, float, str, int]], str | None]:
    """Use ``farhang.normalise.cluster.build_clusters`` when it is implemented.

    Returns ``(cluster_edges, note)``. ``cluster_edges`` is empty (and ``note`` explains the
    fallback) while WP-E5's module is still the stub, per the WP-G1 brief.
    """
    backend = _cluster_module_backend()
    if backend is None:
        return [], "farhang.normalise.cluster.build_clusters unavailable; seed-only graph."
    pairs = _candidate_pairs(surfaces, rules)
    try:
        result = backend(surfaces, pairs, None)
    except NotImplementedError:
        return [], "farhang.normalise.cluster.build_clusters raised NotImplementedError; seed-only graph."
    except Exception as exc:  # noqa: BLE001 - never crash a build over the optional backend
        return [], f"cluster backend failed ({type(exc).__name__}); seed-only graph."
    clusters = _read_clusters(result)
    if not clusters:
        return [], "cluster backend returned no usable clusters; seed-only graph."

    seed_cluster = {surface: f"{lid}:{canonical}" for surface, (canonical, lid) in seed_map.items()}
    edges: list[tuple[str, str, float, str, int]] = []
    seen: set[tuple[str, str]] = set()
    for cluster_id, members in clusters.items():
        if len(members) < 2 or any(member in homographs for member in members):
            continue  # homographs never get cluster edges (BR-12)
        known = [seed_cluster[m] for m in members if m in seed_cluster]
        target = known[0] if known else cluster_id
        for member in members:
            if member in seed_cluster or (member, target) in seen:
                continue
            seen.add((member, target))
            edges.append((member, target, 1.0, "cluster", 1))
    if not edges:
        return [], "cluster backend produced no non-seed edges; seed-only graph."
    return edges, None


def build_pack(pack_dir: Path, seed: int) -> dict[str, Any]:
    """Build one pack; returns the graph dict plus a report dict. Raises on bad input."""
    pack_yaml = yaml.safe_load((pack_dir / "pack.yaml").read_text(encoding="utf-8")) or {}
    pack_id = str(pack_yaml.get("id") or pack_dir.name)
    version = str(pack_yaml.get("version") or "0.0")
    rules = _phonetic_rules(pack_yaml)
    homographs = _homographs(pack_dir / "homographs.txt")

    seed_map: dict[str, tuple[str, str]] = {}
    for cols in _rows(pack_dir / "seed_lexicon.tsv"):
        if len(cols) < 3:
            continue
        surface, canonical, lid = _norm(cols[0]), _norm(cols[1]), cols[2].upper()
        if lid not in {"UR", "EN", "OTH"}:
            raise ValueError(f"seed_lexicon.tsv: invalid lid {cols[2]!r}")
        seed_map.setdefault(surface, (canonical, lid))

    corpus = _corpus_counts(pack_dir / "corpus")
    freq: Counter[str] = Counter(corpus)
    for surface in seed_map:
        freq[surface] = max(freq[surface], 1)

    edges = _seed_edges(seed_map)
    canonicals: dict[str, tuple[str, str]] = {}
    for _surface, cluster_id, _w, _s, _c in edges:
        lid, canonical = cluster_id.split(":", 1)
        canonicals[cluster_id] = (canonical, lid)

    surfaces_known = sorted(set(seed_map) | set(freq))
    cluster_edges, cluster_note = _try_clusters(surfaces_known, rules, homographs, seed_map)
    if cluster_edges:
        mode = "clustered"
        for surface, cluster_id, weight, source, count in cluster_edges:
            freq[surface] = max(freq[surface], 1)
            edges.append((surface, cluster_id, weight, source, count))
        for _surface, cluster_id, _w, _s, _c in cluster_edges:
            if cluster_id not in canonicals:
                lid, canonical = cluster_id.split(":", 1)
                canonicals[cluster_id] = (canonical, lid)
    else:
        mode = "seed-only"
        cluster_note = cluster_note or "no cluster edges produced; seed-only graph."

    keys: dict[str, list[str]] = defaultdict(list)
    for cluster_id, (canonical, lid) in sorted(canonicals.items()):
        if lid != "UR":
            continue
        key = phonetic_key(canonical, rules)
        if cluster_id not in keys[key]:
            keys[key].append(cluster_id)

    phrases: list[list[Any]] = []
    expresses: list[list[Any]] = []
    for cols in _rows(pack_dir / "phrases.tsv"):
        if len(cols) < 2:
            continue
        phrase = _norm(cols[0])
        concepts = [c.strip() for c in cols[1].split(",") if c.strip()]
        phrases.append([phrase, phrase.split()])
        for concept in concepts:
            expresses.append([phrase, concept, 1.0, "seed"])

    aliases: dict[str, list[str]] = {}
    for cols in _rows(pack_dir / "gazetteer.tsv"):
        if len(cols) >= 3:
            aliases[_norm(cols[0])] = [cols[1], cols[2]]

    translations: dict[str, list[list[str]]] = {}
    for cols in _rows(pack_dir / "translations.tsv"):
        if len(cols) >= 3:
            translations.setdefault(_norm(cols[0]), []).append([cols[1], cols[2]])

    surfaces: dict[str, dict[str, Any]] = {}
    for surface in sorted(set(freq) | set(seed_map)):
        surfaces[surface] = {"freq": int(freq[surface]), "script": _script(surface)}

    graph = {
        "pack": pack_id,
        "version": version,
        "built_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "seed": seed,
        "mode": mode,
        "surfaces": surfaces,
        "canonicals": {cid: {"text": text, "lid": lid} for cid, (text, lid) in sorted(canonicals.items())},
        "variant_of": [[s, cid, w, source, count] for s, cid, w, source, count in
                       sorted(edges, key=lambda row: (row[0], row[1]))],
        "phrases": sorted(phrases, key=lambda row: row[0]),
        "expresses": sorted(expresses, key=lambda row: (row[0], row[1])),
        "keys": {key: sorted(ids) for key, ids in sorted(keys.items())},
        "aliases": {surface: aliases[surface] for surface in sorted(aliases)},
        "translations": {canonical: translations[canonical] for canonical in sorted(translations)},
    }

    members = _cluster_members([row[0] for row in graph["variant_of"]],
                               [row[1] for row in graph["variant_of"]])
    sizes = [len(group) for group in members.values()]
    largest = sorted(members.items(), key=lambda item: (-len(item[1]), item[0]))[:30]
    report = {
        "pack": pack_id,
        "version": version,
        "mode": mode,
        "note": cluster_note,
        "seed": seed,
        "git_sha": _git_sha(ROOT),
        "built_at": graph["built_at"],
        "surfaces": len(surfaces),
        "canonicals": len(canonicals),
        "variant_edges": len(edges),
        "phrases": len(phrases),
        "expresses_edges": len(expresses),
        "keys": len(keys),
        "corpus_types": len(corpus),
        "corpus_tokens": int(sum(corpus.values())),
        "cluster_size_histogram": _size_histogram(sizes),
        "largest_clusters": [{"cluster": cid, "size": len(members), "surfaces": sorted(members)[:20]}
                             for cid, members in largest],
        "homographs": len(homographs),
        "graph_sha256": hashlib.sha256(
            json.dumps(graph, ensure_ascii=False, sort_keys=True).encode("utf-8")
        ).hexdigest(),
    }
    return {"graph": graph, "report": report}


def _cluster_members(surfaces: list[str], clusters: list[str]) -> dict[str, set[str]]:
    out: dict[str, set[str]] = defaultdict(set)
    for surface, cluster_id in zip(surfaces, clusters):
        out[cluster_id].add(surface)
    return out


def _write_report(path: Path, report: dict[str, Any]) -> None:
    lines = [
        f"# Graph build report: {report['pack']}@{report['version']}",
        "",
        f"- mode: **{report['mode']}**",
        f"- note: {report['note']}",
        f"- built_at: {report['built_at']} UTC",
        f"- seed: {report['seed']}",
        f"- git_sha: {report['git_sha']}",
        f"- graph_sha256: `{report['graph_sha256']}`",
        "",
        "## Counts",
        "",
        f"- surfaces: {report['surfaces']}",
        f"- canonicals: {report['canonicals']}",
        f"- variant_of edges: {report['variant_edges']}",
        f"- phrases: {report['phrases']}",
        f"- expresses edges: {report['expresses_edges']}",
        f"- phonetic keys: {report['keys']}",
        f"- homographs: {report['homographs']}",
        f"- corpus: {report['corpus_types']} types, {report['corpus_tokens']} tokens",
        "",
        "## Cluster-size histogram",
        "",
    ]
    lines += [f"- {bucket}: {count}" for bucket, count in report["cluster_size_histogram"].items()]
    lines += ["", "## 30 largest clusters", ""]
    for entry in report["largest_clusters"]:
        preview = ", ".join(entry["surfaces"][:12])
        lines.append(f"- `{entry['cluster']}` ({entry['size']}): {preview}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def _verify(graph_path: Path) -> None:
    """Load the written graph back through the store to prove it round-trips."""
    store = load_store(graph_path)
    data = json.loads(graph_path.read_text(encoding="utf-8"))
    assert isinstance(data, dict) and data.get("pack")
    assert store.stats()["surfaces"] >= 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=ROOT, help="repository root (default: this repo)")
    parser.add_argument("--pack", action="append", default=[], metavar="ID",
                        help="pack id to build (repeatable); default: every pack")
    parser.add_argument("--all", action="store_true", help="build every pack under packs/")
    parser.add_argument("--seed", type=int, default=13, help="random seed recorded in outputs (default: 13)")
    parser.add_argument("--quiet", action="store_true", help="only print the final summary line")
    args = parser.parse_args(argv)

    packs_root = (args.root / "packs").resolve()
    if not packs_root.is_dir():
        print(f"error: no packs directory at {packs_root}", file=sys.stderr)
        return 1

    targets: list[Path]
    if args.pack:
        targets = [packs_root / pack_id for pack_id in args.pack]
    else:
        targets = [p for p in sorted(packs_root.iterdir())
                   if p.is_dir() and not p.name.startswith("_") and (p / "pack.yaml").exists()]

    if not targets:
        print("error: no packs to build", file=sys.stderr)
        return 1

    failures = 0
    for pack_dir in targets:
        if not (pack_dir / "pack.yaml").exists():
            print(f"error: {pack_dir.name}: missing pack.yaml", file=sys.stderr)
            failures += 1
            continue
        try:
            result = build_pack(pack_dir, args.seed)
        except (OSError, ValueError, yaml.YAMLError) as exc:
            print(f"error: {pack_dir.name}: {exc}", file=sys.stderr)
            failures += 1
            continue
        out_dir = pack_dir / "build"
        out_dir.mkdir(parents=True, exist_ok=True)
        graph_path = out_dir / "graph.json"
        write_graph_json(graph_path, result["graph"])
        _write_report(out_dir / "build_report.md", result["report"])
        _verify(graph_path)
        if not args.quiet:
            report = result["report"]
            print(f"built {report['pack']}@{report['version']} [{report['mode']}]: "
                  f"{report['surfaces']} surfaces, {report['canonicals']} canonicals, "
                  f"{report['variant_edges']} variant_of edges, {report['phrases']} phrases, "
                  f"{report['keys']} keys -> {graph_path}")

    if failures:
        print(f"failures: {failures}/{len(targets)}", file=sys.stderr)
        return 1
    print(f"ok: built {len(targets)} pack(s), seed={args.seed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
