"""Run Farhang on masked benchmark items, preserving referee token alignment."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _pipeline():
    from farhang import config, intent, packs
    from farhang.pipeline import Pipeline
    cfg = config.load_config(ROOT)
    return Pipeline(cfg, packs.load_all(cfg.paths.packs, cfg), intent.load_bundle(cfg.paths.models))


def _predict(items, pipeline, pack=None):
    rows = []
    for item in items:
        result = pipeline.understand(item['masked_text'], pack or item['pack'])
        tokens = [token.text for token in result.tokens]
        tags = list(result.lid_tags)
        if tokens != item['tokens'] or len(tags) != len(tokens) or any(t.idx != i for i, t in enumerate(tags)):
            raise ValueError(f"token alignment failed for {item['item_id']}")
        rows.append({'system': 'farhang', 'item_id': item['item_id'], 'tokens': tokens,
                     'lid': [tag.lid for tag in tags], 'intent': result.intent.top.intent,
                     'urgency': result.intent.urgency, 'route': result.route.route})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--benchmark', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--pack')
    args = parser.parse_args()
    items = json.loads((args.benchmark / 'items.json').read_text(encoding='utf-8'))
    rows = _predict(items, _pipeline(), args.pack)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in rows), encoding='utf-8')
    print(f'Wrote {len(rows)} predictions to {args.out}')


if __name__ == '__main__':
    main()
