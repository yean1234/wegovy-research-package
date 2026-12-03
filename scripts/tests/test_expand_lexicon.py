"""expand_lexicon.py 의 오프라인 테스트. 큰 벡터 파일 없이 작은 KeyedVectors 를 만들어 돌린다."""
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import expand_lexicon as ex  # noqa: E402

pytest.importorskip("kiwipiepy")
gensim = pytest.importorskip("gensim")
from gensim.models import KeyedVectors  # noqa: E402


def _kv():
    """토큰 → 벡터. 같은 '뜻 묶음'은 같은 방향 + 작은 잡음. 어휘 순서가 빈도순이라는 가정도 흉내낸다."""
    rng = np.random.default_rng(0)
    base = {k: rng.normal(size=50) for k in ("cause", "poss", "assoc", "none", "junk")}
    groups = {"cause": ["유발", "유발하는", "유발할", "초래", "초래할", "촉발", "부추기는", "방지"],
              "poss": ["가능성", "가능성이", "우려", "우려가", "염려"],
              "assoc": ["연관", "연관된", "관계", "관계자는", "관계를", "경향", "경향신문", "밀접"],
              "none": ["무관", "무관한", "상관없이", "별개"],
              "junk": ["사설토토", "123", "abc"]}
    kv = KeyedVectors(50)
    keys, vecs = [], []
    for g, toks in groups.items():
        for t in toks:
            keys.append(t)
            vecs.append(base[g] + rng.normal(scale=0.15, size=50))
    kv.add_vectors(keys, np.array(vecs))
    return kv


KV = _kv()


def test_analyze_folds_inflections_and_keeps_noun_suffix():
    assert ex.lemmatize("유발하는") == "유발"
    assert ex.lemmatize("부추긴다") == "부추기"
    assert ex.lemmatize("연관을") == "연관"
    assert ex.lemmatize("가능성이") == "가능성"          # XSN '성' 은 어간에 붙인다
    assert ex.lemmatize("위험요인으로") == "위험요인"    # 이웃한 명사는 이어 붙인다
    assert ex.lemmatize("123") is None and ex.lemmatize("abc") is None
    assert ex.lemmatize("저해") is None                   # 첫 형태소가 감탄사로 분석되는 잡음


def test_seed_forms_keep_inflections_drop_other_words():
    assert ex.seed_forms(KV, "유발") == ["유발", "유발하는", "유발할"]
    forms = ex.seed_forms(KV, "관계")
    assert "관계자는" not in forms and "관계를" in forms       # 관계자 ≠ 관계
    assert "경향신문" not in ex.seed_forms(KV, "경향", exclude=["경향신문"])
    assert ex.seed_forms(KV, "상관없") == ["상관없이"]          # 한 형태소 부사는 어간의 형태로 본다
    assert ex.seed_forms(KV, "없는어간") == []


def test_category_vectors_and_assign():
    cats = ex.category_vectors(KV, {"direct": ["유발", "초래"], "possible": ["가능성", "우려"], "association": ["연관", "관계"], "none": ["무관", "상관없"]})
    assert all(cats[c]["vector"] is not None for c in cats)
    axis = ex.certainty_axis(cats, "direct", "possible")
    a = ex.assign(ex.unit(KV["촉발"]), cats, axis)
    assert a["assigned"] == "direct" and a["nearest_seed"].startswith(("유발", "초래")) and a["axis"] > 0
    b = ex.assign(ex.unit(KV["염려"]), cats, axis)
    assert b["assigned"] == "possible" and b["axis"] < 0
    assert ex.assign(ex.unit(KV["밀접"]), cats, axis)["assigned"] == "association"
    missing = ex.category_vectors(KV, {"direct": ["없는어간"]})
    assert missing["direct"]["vector"] is None and missing["direct"]["missing"] == ["없는어간"]


def test_gather_candidates_folds_forms_and_skips_junk():
    cats = ex.category_vectors(KV, {"direct": ["유발"]})
    cand = ex.gather_candidates(KV, cats, topn=10)
    assert "초래" in cand and "촉발" in cand and "부추기" in cand
    assert "123" not in cand and "abc" not in cand
    assert set(cand["초래"]["forms"]) == {"초래", "초래할"}


def test_corpus_counts_by_morpheme_not_substring():
    corpus = ex.Corpus([("title", "위고비가 췌장염을 유발할 수 있다"), ("title", "위고비 부작용 우려"), ("title", "오젬픽, 시신경 손상 연관성 제기"),
                        ("title", "위고비와 자살 충동 사이 인과관계 없음 결론")])
    assert corpus.n == 4 and corpus.n_claim == 2            # 1·4번 문장: 약물 + 부작용
    s = corpus.stats("작용")
    assert s["n_sent"] == 0                                  # '부작용' 안의 '작용'은 세지 않는다
    s = corpus.stats("유발")
    assert s["n_sent"] == 1 and s["n_claim"] == 1 and s["examples"][0].startswith("위고비가")
    assert corpus.stats("인과관계")["n_sent"] == 1           # 이웃한 두 명사를 이어 붙인 단위
    assert corpus.stats("증가시키")["n_sent"] == 0
    p = corpus.stats("우려")["p_given_drug"]
    assert p == pytest.approx(1 / 4)                         # 약물 단서 문장 4개(오젬픽 포함) 중 '우려'가 든 문장 1개


def test_already_in_lexicon_and_status():
    lex = ex.claims.load_lexicon()
    assert "association" in ex.already_in_lexicon("연관", lex)
    assert "hedges" in ex.already_in_lexicon("불분명", lex)
    assert ex.already_in_lexicon("밀접", lex) == []
    base = {"in_lexicon": [], "is_seed": False, "nearest_seed_sim": 0.5, "corpus": {"n_claim": 1, "n_sent": 3}}
    assert ex.status_of(base, 0.35) == "A_embedding+claim_sentence"
    assert ex.status_of({**base, "corpus": {"n_claim": 0, "n_sent": 3}}, 0.35) == "B_embedding+corpus"
    assert ex.status_of({**base, "corpus": {"n_claim": 0, "n_sent": 0}}, 0.35) == "C_embedding_only"
    assert ex.status_of({**base, "nearest_seed_sim": 0.2}, 0.35) == "D_weak"
    assert ex.status_of({**base, "rejected_before": "v2에서 삭제"}, 0.35) == "rejected_in_v2"
    assert ex.status_of({**base, "in_lexicon": ["direct"]}, 0.35) == "already_in_lexicon"


def test_run_end_to_end_small(tmp_path):
    seeds = {"strength": {"direct": ["유발", "초래"], "possible": ["가능성", "우려"], "association": ["연관", "관계"], "none": ["무관", "상관없"]},
             "axis": {"positive": "direct", "negative": "possible"}, "hedges": ["가능성"], "boosters": ["무관"],
             "project_additions": {"direct": ["촉발"]}, "exclude_forms": {"경향": ["경향신문"]}, "rejected_before": {"방지": "test"}}
    lex = ex.claims.load_lexicon()
    corpus = ex.Corpus([("title", "위고비가 췌장염을 촉발할 수 있다"), ("title", "위고비가 자살 충동을 부추긴다"), ("title", "비만약 부작용 방지")], lex)
    res = ex.run(KV, seeds, lex, corpus, topn=10, min_sim=0.3)
    by = {r["lemma"]: r for r in res["rows"]}
    assert by["부추기"]["status"] == "A_embedding+claim_sentence" and by["부추기"]["assigned"] == "direct"
    assert by["촉발"]["status"] == "already_in_lexicon"          # 프로젝트 추가 목록에 있는 어간은 새 후보가 아니다
    assert by["방지"]["status"] == "rejected_in_v2"
    assert res["recheck"][0]["lemma"] == "촉발" and res["recheck"][0]["corpus"]["n_claim"] == 1
    assert res["silhouette"] is not None and res["cluster"]["crosstab"]["direct"]
    ex.write_outputs(res, tmp_path, corpus, {"date": "t", "vectors": "kv", "vocab": len(KV.key_to_index), "dim": 50, "topn": 10, "min_sim": 0.3, "corpus_groups": {"title": 2}})
    assert (tmp_path / "summary.md").exists() and (tmp_path / "candidates.csv").exists() and (tmp_path / "candidates.json").exists()
    assert "촉발" in (tmp_path / "summary.md").read_text(encoding="utf-8")
