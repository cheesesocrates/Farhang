"""Render referee scores and masked CRITICAL misses without third-party libraries."""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path


def _value(metric):
    return metric.get('value') if isinstance(metric, dict) else metric


def _format(metric):
    value = _value(metric)
    if value is None:
        return 'unavailable'
    text = f'{value:.4f}'
    if isinstance(metric, dict) and metric.get('ci_low') is not None and metric.get('ci_high') is not None:
        text += f" [{metric['ci_low']:.4f}, {metric['ci_high']:.4f}]"
    return text


def _escape(text):
    return str(text).replace('|', '\\|').replace('\n', ' ').replace('\r', ' ')


def _scores_markdown(scores):
    lines = ['# Referee scores', '', '| System | Intent accuracy [95% CI] | CRITICAL recall | LLM calls / 1k | Cost / 1k | p50 ms |', '|---|---:|---:|---:|---:|---:|']
    for name, system in sorted(scores['systems'].items()):
        m = system['metrics']
        lines.append('| ' + ' | '.join([_escape(name), _format(m['intent']['accuracy']), _format(m['urgency']['critical_recall']), _format(m['efficiency']['llm_calls_per_1000']), _format(m['efficiency']['cost_per_1000']), _format(m['efficiency']['p50_latency_ms'])]) + ' |')
    lines += ['', '## Hypotheses', '', 'The referee aggregates alone do not establish the required experimental comparisons, thresholds, or training conditions.']
    descriptions = ['Intent accuracy and fewer LLM requests', 'OTH precision and recall comparison', 'Savings from avoided calls versus shorter messages', 'Hinglish concept-rule accuracy with zero intent labels', 'Effect of masking on intent accuracy']
    for i, description in enumerate(descriptions, 1):
        lines.append(f'- H{i}: {description} — not testable yet.')
    lines += ['', 'Reliability and coverage-versus-precision require confidence and correctness by item or threshold; these are not present in referee scores.']
    return '\n'.join(lines) + '\n'


def _misses_markdown(scores, items):
    by_id = {item['item_id']: item['masked_text'] for item in items}
    lines = ['# CRITICAL misses', '']
    for name, system in sorted(scores['systems'].items()):
        lines.extend([f'## {_escape(name)}', '', '| Item | Masked text |', '|---|---|'])
        for miss in system['critical_misses']:
            item_id = miss['item_id']
            if item_id not in by_id:
                raise ValueError(f'missing benchmark item {item_id}')
            lines.append(f"| {_escape(item_id)} | {_escape(by_id[item_id])} |")
        lines.append('')
    return '\n'.join(lines) + '\n'


def _bar_svg(scores):
    rows = []
    for name, system in sorted(scores['systems'].items()):
        for label, values in sorted(system['metrics']['intent']['per_label'].items()):
            value = _value(values['f1'])
            if value is not None:
                rows.append((f'{name}: {label}', value))
    height = max(90, 45 + len(rows) * 28)
    lines = [f'<svg xmlns="http://www.w3.org/2000/svg" width="720" height="{height}" viewBox="0 0 720 {height}">', '<rect width="100%" height="100%" fill="white"/>', '<text x="10" y="20">Intent F1 (0–1)</text>']
    if not rows:
        lines.append('<text x="10" y="50">No per-intent F1 available</text>')
    for i, (label, value) in enumerate(rows):
        y = 45 + i * 28
        lines.append(f'<text x="10" y="{y}" font-size="12">{html.escape(label)}</text>')
        lines.append(f'<rect x="270" y="{y-12}" width="{max(0, min(1, value))*400:.2f}" height="14" fill="#526f80"/>')
        lines.append(f'<text x="675" y="{y}" font-size="12">{value:.3f}</text>')
    return '\n'.join(lines + ['</svg>']) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scores', type=Path, default=Path('results/scores.json'))
    parser.add_argument('--benchmark', type=Path, default=Path('benchmark/v1'))
    parser.add_argument('--out', type=Path, default=Path('results'))
    args = parser.parse_args()
    scores = json.loads(args.scores.read_text(encoding='utf-8'))
    items = json.loads((args.benchmark / 'items.json').read_text(encoding='utf-8'))
    markdown, misses, figure = _scores_markdown(scores), _misses_markdown(scores, items), _bar_svg(scores)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / 'figures').mkdir(exist_ok=True)
    (args.out / 'scores.md').write_text(markdown, encoding='utf-8')
    (args.out / 'critical_misses.md').write_text(misses, encoding='utf-8')
    (args.out / 'figures' / 'intent_f1.svg').write_text(figure, encoding='utf-8')
    print(f'Wrote analysis to {args.out}')


if __name__ == '__main__':
    main()
