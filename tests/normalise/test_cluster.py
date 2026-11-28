"""Offline clustering behaviour, including the anti-chaining guard."""

from farhang.normalise import cluster
from farhang.types import PhoneticRules


def test_empty_and_singletons():
    assert cluster.build_clusters([], [], None) == {}
    assert cluster.build_clusters(["z", "a", "a"], [], None) == {
        "UR:a": ["a"], "UR:z": ["z"]
    }


def test_chaining_guard_scores_missing_internal_pair(monkeypatch):
    scores = {("kar", "kare"): 0.9, ("kare", "kari"): 0.85,
              ("kar", "kari"): 0.4}
    monkeypatch.setattr(cluster, "score_pair", lambda a, b, pack: scores[(a, b)])
    result = cluster.build_clusters(["kar", "kare", "kari"],
                                    [("kar", "kare"), ("kare", "kari")],
                                    threshold=0.8)
    assert result == {"UR:kar": ["kar", "kare"], "UR:kari": ["kari"]}


def test_determinism_and_frequency_canonical():
    surfaces = ["kare", "kar", "kari"]
    pairs = [("kar", "kare"), ("kari", "kar"), ("kare", "kari")]
    kwargs = dict(weights=(0, 1, 0, 0), threshold=0.7,
                  freq={"kar": 1, "kare": 4, "kari": 4})
    expected = {"UR:kare": ["kar", "kare", "kari"]}
    assert cluster.build_clusters(surfaces, pairs, **kwargs) == expected
    assert cluster.build_clusters(reversed(surfaces), reversed(pairs), **kwargs) == expected


def test_threshold_and_rules_are_forwarded():
    rules = PhoneticRules(substitutions=(("q", "k"),))
    assert cluster.build_clusters(["qa", "ka"], [("qa", "ka")],
                                  (1, 0, 0, 0), threshold=1.0, rules=rules) == {
        "UR:ka": ["ka", "qa"]
    }
    assert cluster.build_clusters(["qa", "ka"], [("qa", "ka")],
                                  (1, 0, 0, 0), threshold=1.0) == {
        "UR:ka": ["ka"], "UR:qa": ["qa"]
    }


def test_separate_split_threshold_and_ignore_unknown_candidates():
    assert cluster.build_clusters(["kar", "kare"], [("kar", "kare"), ("kar", "other")],
                                  (0, 1, 0, 0), threshold=0.7,
                                  split_threshold=0.8) == {
        "UR:kar": ["kar"], "UR:kare": ["kare"]
    }
