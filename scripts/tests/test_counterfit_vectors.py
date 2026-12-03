"""counterfit_vectors.py 의 오프라인 테스트: 작은 벡터로 반의어가 멀어지고 유의어가 가까워지며 다른 단어는 거의 안 움직이는지."""
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
pytest.importorskip("kiwipiepy")
pytest.importorskip("gensim")
import counterfit_vectors as cf  # noqa: E402
import expand_lexicon as ex  # noqa: E402
from gensim.models import KeyedVectors  # noqa: E402


def _kv():
    rng = np.random.default_rng(1)
    up, down, rel, unrel, other = (rng.normal(size=40) for _ in range(5))
    down = 0.8 * up + 0.2 * down          # 방향 동사는 원래 서로 가깝다 (분포 의미론)
    groups = {"up": (["높이", "높이는", "늘리", "늘리는", "증가"], up), "down": (["낮추", "낮추는", "줄이", "줄이는", "감소"], down),
              "rel": (["관련", "관련된", "연관"], rel), "unrel": (["무관", "무관한", "별개"], 0.7 * rel + 0.3 * unrel),
              "other": (["위고비", "췌장염", "기사", "출시", "가격"], other)}
    kv = KeyedVectors(40)
    keys, vecs = [], []
    for toks, base in groups.values():
        for t in toks:
            keys.append(t)
            vecs.append(base + rng.normal(scale=0.3, size=40))
    kv.add_vectors(keys, np.array(vecs))
    return kv


CFG = {"synonyms": [{"name": "increase", "stems": ["높이", "늘리", "증가"]}, {"name": "decrease", "stems": ["낮추", "줄이", "감소"]},
                    {"name": "related", "stems": ["관련", "연관"]}, {"name": "unrelated", "stems": ["무관", "별개"]}],
       "antonyms": [{"a": "increase", "b": "decrease", "source": "lexicon"}, {"a": "related", "b": "unrelated", "source": "lexicon"},
                    {"a": "increase", "b": "related", "source": "project"}],
       "include_project_antonyms": False, "held_out": {"increase": [], "decrease": []}}


def test_pairs_are_expanded_over_inflections_and_project_pairs_are_optional():
    kv = _kv()
    groups = cf.expand_groups(kv, CFG["synonyms"])
    assert set(groups["increase"]) == {"높이", "늘리", "증가"} and "높이는" in groups["increase"]["높이"]
    syn, ant = cf.make_pairs(groups, CFG["antonyms"], include_project=False)
    assert ("높이", "낮추") in ant and ("높이", "높이는") in syn and ("높이", "관련") not in ant
    syn2, ant2 = cf.make_pairs(groups, CFG["antonyms"], include_project=True)
    assert ("높이", "관련") in ant2 and len(ant2) > len(ant)


def test_counterfit_separates_antonyms_and_keeps_unconstrained_words():
    kv = _kv()
    before = {t: kv[t].copy() for t in kv.index_to_key}
    kv2, groups, stats = cf.run(kv, CFG, top_vocab=100, epochs=20, lr=0.2, log=lambda *a: None)
    cos = lambda k, a, b: float(ex.unit(k[a]) @ ex.unit(k[b]))
    assert cos(kv, "높이", "낮추") > 0.5                      # 원래는 가깝다
    assert cos(kv2, "높이", "낮추") < 0.0                     # 반의어는 밀려난다
    assert cos(kv2, "높이", "늘리") > cos(kv, "높이", "늘리")   # 유의어는 당겨진다
    assert cos(kv2, "관련", "무관") < cos(kv, "관련", "무관")
    assert stats["ant_cos_after"] < stats["ant_cos_before"] and stats["syn_cos_after"] > stats["syn_cos_before"]
    # 제약에 없는 단어는 (이웃 보존 항으로만 움직이므로) 거의 그대로다
    for t in ["위고비", "췌장염", "기사"]:
        assert float(ex.unit(kv2[t]) @ ex.unit(before[t])) > 0.95
    assert set(kv2.index_to_key) == set(kv.index_to_key)     # 어휘 전체가 남는다


def test_pair_cos_and_neighbours_helpers():
    kv = _kv()
    X = cf._unit_rows(np.array([kv[t] for t in kv.index_to_key], dtype=np.float64))
    nb = cf.original_neighbours(X, k=2, min_cos=-1.0)
    assert nb.shape[1] == 3 and len(nb) == 2 * len(X)
    assert np.isnan(cf.pair_cos(X, np.zeros((0, 2))))
