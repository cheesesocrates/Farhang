from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[3]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


analyse = _load('analysis_tool', 'benchmark/analyse.py')
predict = _load('prediction_tool', 'benchmark/predict_farhang.py')
latency = _load('latency_tool', 'scripts/bench_latency.py')


def _scores():
    metric = {'value': 0.5, 'ci_low': 0.2, 'ci_high': 0.8}
    return {'systems': {'farhang': {'metrics': {'intent': {'accuracy': metric, 'per_label': {'fraud': {'f1': metric}}}, 'urgency': {'critical_recall': metric}, 'efficiency': {'llm_calls_per_1000': metric, 'cost_per_1000': metric, 'p50_latency_ms': metric}}, 'critical_misses': [{'item_id': 'a'}]}}}


def test_scores_report_intervals_and_unknown_hypotheses():
    text = analyse._scores_markdown(_scores())
    assert '0.5000 [0.2000, 0.8000]' in text
    assert all(f'H{i}:' in text for i in range(1, 6))
    assert text.count('not testable yet') == 5


def test_critical_misses_only_include_masked_text_and_id():
    text = analyse._misses_markdown(_scores(), [{'item_id': 'a', 'masked_text': 'hello <PHONE_1>'}])
    assert '| a | hello <PHONE_1> |' in text
    with pytest.raises(ValueError):
        analyse._misses_markdown(_scores(), [])


def test_svg_escapes_labels():
    scores = _scores()
    scores['systems']['farhang']['metrics']['intent']['per_label']['<fraud>'] = {'f1': {'value': 0.4}}
    assert '&lt;fraud&gt;' in analyse._bar_svg(scores)


def test_prediction_alignment_and_referee_fields():
    item = {'item_id': 'a', 'pack': 'x', 'masked_text': 'hi', 'tokens': ['hi']}
    result = SimpleNamespace(tokens=[SimpleNamespace(text='hi')], lid_tags=[SimpleNamespace(idx=0, lid='EN')], intent=SimpleNamespace(top=SimpleNamespace(intent='help'), urgency='NORMAL'), route=SimpleNamespace(route='HANDLE'))
    pipeline = SimpleNamespace(understand=lambda text, pack: result)
    row = predict._predict([item], pipeline)[0]
    assert (row['tokens'], row['lid'], row['intent'], row['route']) == (['hi'], ['EN'], 'help', 'HANDLE')
    item['tokens'] = ['different']
    with pytest.raises(ValueError, match='alignment'):
        predict._predict([item], pipeline)


def test_latency_excludes_warmup_and_reports_percentiles():
    values = iter([100, 1, 3])  # first call is warm-up and must be excluded

    class Timing:
        def __init__(self, total):
            self.total = total

        def model_dump(self):
            return {'total': self.total}

    pipeline = SimpleNamespace(understand=lambda text, pack: SimpleNamespace(timing_ms=Timing(next(values))))
    result = latency._measure(pipeline, [{'masked_text': 'hi', 'pack': 'x'}], 2, 1)
    assert result['total']['p50'] == 2
    assert result['total']['p99'] == pytest.approx(2.98)
