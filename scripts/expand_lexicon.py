#!/usr/bin/env python3
"""사전 확장 후보 생성 — 임베딩(분포 의미론) + 말뭉치 공출현 + 사람 검토.

방법과 근거(강의 W11-1·W11-2·W12-1·W13-1·W13-2)는 docs/lexicon_expansion_method.md 에 있다. 요지:

  1. 씨앗(seed): 이미 사전에 있고 Sumner 2014 범주 대응이 문서화된 어간 (config/expansion_seeds.yaml).
  2. 후보 생성: 사전학습 한국어 단어 벡터(fastText cc.ko.300)에서 씨앗·범주 중심의 최근접 토큰을 모아
     형태소 분석(kiwipiepy)으로 어간(lemma)으로 접는다.            ← W13-1 분포 의미론, 코사인 유사도
  3. 범주 배정: 네 범주 중심 벡터와의 코사인 유사도 최댓값 + 차이(margin), 확신 축 투영값.  ← W13-1 custom semantic axes
  4. 말뭉치 근거: 프로젝트 말뭉치(제목·본문·번역 초록)에서 후보가 든 문장 수, 주장 문장 수,
     약물 단서와의 공출현 비율 P(후보|약물) (W13-2 coherence pair score), 주장 문장과의 PMI.
  5. 진단: 씨앗 벡터의 범주별 실루엣(W11-2), 씨앗+후보 계층 군집 덴드로그램(W12-1).
  6. 출력은 '사람 검토용 후보표'다. 사전(config/lexicon_ko.yaml)에 자동으로 넣지 않는다.  ← W11-1 human-rated lexicon

사용
  python scripts/expand_lexicon.py --vectors PATH/cc.ko.300.top400k.kv
  python scripts/expand_lexicon.py --vectors PATH.kv --bodies scripts/raw_news --abstracts scripts/abstract_translations.json

벡터 파일(용량이 커서 저장소에 넣지 않는다) — 빈도순으로 정렬된 상위 40만 토큰만 쓴다:
  curl -sS https://dl.fbaipublicfiles.com/fasttext/vectors-crawl/cc.ko.300.vec.gz | zcat | head -n 400001 > cc.ko.300.top400k.vec
  python -c "from gensim.models import KeyedVectors as K; import sys
n=sum(1 for _ in open('cc.ko.300.top400k.vec',encoding='utf-8'))-1
f=open('cc.ko.300.top400k.vec',encoding='utf-8'); next(f)
open('top.vec','w',encoding='utf-8').writelines([f'{n} 300\\n']+list(f))
K.load_word2vec_format('top.vec').save('cc.ko.300.top400k.kv')"

출력 (기본 docs/lexicon_expansion/)
  candidates.csv / candidates.json   후보 전체 (어간, 배정 범주, 유사도, margin, 축 투영, 말뭉치 수치, 예문, 상태)
  summary.md                         씨앗 점검, 실루엣, 군집표, 범주별 상위 후보, 프로젝트 추가 항목 재점검
  dendrogram.png                     씨앗 + 상위 후보의 계층 군집 (matplotlib 가 있을 때)

의존성: gensim, numpy, scipy, scikit-learn, kiwipiepy, PyYAML (matplotlib 는 선택).
"""
from __future__ import annotations

import argparse
import csv
import datetime
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import yaml

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
import claims  # noqa: E402

DEFAULT_SEEDS = REPO / "config" / "expansion_seeds.yaml"
# 기본 말뭉치: 선별을 거친 기사 제목(article_labels_internal.json). news_candidates_all.json 은 선별 전 후보라
# 증시 기사 등 잡음이 섞여 있으므로 기본에서 뺐다 (--titles 로 더할 수 있다).
DEFAULT_TITLES = [REPO / "scripts" / "article_labels_internal.json"]
DEFAULT_OUT = REPO / "docs" / "lexicon_expansion"

HANGUL = re.compile(r"^[가-힣]+$")
# 어간으로 남기는 형태소 품사 (kiwipiepy 태그). 명사 접미사 '성'(가능성·연관성)은 어간에 붙인다.
# 조사(J*)·어미(E*)·동사 접미사(XSV/XSA)·보조용언에서 멈춘다.
CONTENT_TAGS = ("NNG", "NNP", "NNB", "VV", "VA", "XR", "MAG", "MAJ", "XPN", "XSN")
STOP_TAGS = ("J", "E", "XS", "VX", "VCP", "VCN", "S", "W", "IC", "SN", "NR", "MM")


# ====================================================================== 벡터
def load_vectors(path: str | Path):
    from gensim.models import KeyedVectors
    p = Path(path)
    if p.suffix == ".kv":
        return KeyedVectors.load(str(p))
    return KeyedVectors.load_word2vec_format(str(p), binary=p.suffix == ".bin")


def unit(v: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(v)
    return v / n if n else v


def _same_stem(form: str, stem: str, kiwi=None) -> bool:
    """토큰이 그 어간의 활용·곡용형인가. '유발하는'→유발 ✓, '증가시키는'→증가(어간의 앞부분) ✓,
    '상관없이'(한 형태소 부사) ✓; '관계자는'→관계자 ✗, '경향신문' ✗, '시사점을'→시사점 ✗, '무관심' ✗."""
    lemma, n, tags = analyze(form, kiwi, tags=True)
    if not lemma:
        return False
    if lemma == stem or stem.startswith(lemma):
        return True
    # 한 형태소로 분석되는 부사·용언('상관없이'/MAG)은 어간의 형태로 본다. 명사('관계자', '경향신문')는 다른 낱말이다.
    return lemma.startswith(stem) and n == 1 and not tags[0].startswith("NN")


def seed_forms(kv, stem: str, max_forms: int = 20, max_extra: int = 4, exclude: list[str] | None = None, kiwi=None) -> list[str]:
    """어휘(빈도순)에서 stem 의 활용·곡용형으로 볼 수 있는 한글 토큰. '유발' → 유발, 유발하는, 유발할, 유발과 …

    한국어 어절은 조사·어미가 붙으므로 한 어간이 여러 토큰으로 흩어져 있다. 상위 max_forms 개를 평균해
    어간 벡터로 쓴다. max_extra 는 어간 뒤에 붙는 글자 수 상한. 형태소 분석으로 다른 낱말(관계자·경향신문·시사점)은
    걸러 내고, exclude 에 든 문자열이 들어 있는 토큰도 뺀다.
    """
    out = []
    for tok in kv.index_to_key:
        if not (tok.startswith(stem) and len(tok) - len(stem) <= max_extra and HANGUL.match(tok)):
            continue
        if exclude and any(x in tok for x in exclude):
            continue
        if tok != stem and not _same_stem(tok, stem, kiwi):
            continue
        out.append(tok)
        if len(out) >= max_forms:
            break
    return out


def stem_vector(kv, stem: str, **kw) -> tuple[np.ndarray | None, list[str]]:
    forms = seed_forms(kv, stem, **kw)
    if not forms:
        return None, []
    return unit(np.mean([unit(kv[f]) for f in forms], axis=0)), forms


def category_vectors(kv, seeds: dict[str, list[str]], exclude_forms: dict[str, list[str]] | None = None) -> dict:
    """{범주: {'vector': 중심 벡터, 'seeds': {어간: {'vector', 'forms'}}, 'missing': [어휘에 없는 어간]}}"""
    out = {}
    exclude_forms = exclude_forms or {}
    for cat, stems in seeds.items():
        entry = {"seeds": {}, "missing": []}
        for s in stems:
            v, forms = stem_vector(kv, s, exclude=exclude_forms.get(s))
            if v is None:
                entry["missing"].append(s)
            else:
                entry["seeds"][s] = {"vector": v, "forms": forms}
        entry["vector"] = unit(np.mean([d["vector"] for d in entry["seeds"].values()], axis=0)) if entry["seeds"] else None
        out[cat] = entry
    return out


# ====================================================================== 형태소 → 어간
_KIWI = None


def _kiwi():
    global _KIWI
    if _KIWI is None:
        from kiwipiepy import Kiwi
        _KIWI = Kiwi()
    return _KIWI


def analyze(token: str, kiwi=None, tags: bool = False):
    """토큰을 (어간, 어간을 이룬 형태소 수)로 접는다. '유발하는' → ('유발', 1), '부추긴다' → ('부추기', 1),
    '연관을' → ('연관', 1), '위험요인' → ('위험요인', 2), '가능성이' → ('가능성', 2).

    첫 형태소가 내용어가 아니면(감탄사·숫자·기호) (None, 0). 내용어 형태소를 조사·어미·동사 접미사 앞까지
    이어 붙인다. 두 글자 미만은 None (한 글자 어간은 거의 전부 잡음).
    """
    if not HANGUL.match(token):
        return (None, 0, []) if tags else (None, 0)
    kiwi = kiwi or _kiwi()
    lemma, n, tg = "", 0, []
    for m in kiwi.tokenize(token):
        if m.tag.startswith(CONTENT_TAGS):
            lemma += m.form
            n += 1
            tg.append(m.tag)
        else:
            break
    if len(lemma) < 2:
        lemma, n, tg = None, 0, []
    return (lemma, n, tg) if tags else (lemma, n)


def lemmatize(token: str, kiwi=None) -> str | None:
    return analyze(token, kiwi)[0]


def sentence_units(sentence: str, kiwi=None) -> set[str]:
    """문장 안에서 후보 어간을 찾을 때 쓰는 단위: 내용어 형태소 하나, 그리고 이웃한 내용어 둘을 이어 붙인 것
    ('위험 요인' → 위험, 요인, 위험요인; '인과관계 없음' → 인과, 관계, 인과관계, 없). 부분 문자열 일치가
    '부작용' 안에서 '작용'을 찾는 문제를 피하기 위한 것이다."""
    kiwi = kiwi or _kiwi()
    forms = [m.form for m in kiwi.tokenize(sentence) if m.tag.startswith(CONTENT_TAGS)]
    units = set(forms)
    units.update(a + b for a, b in zip(forms, forms[1:]))
    return units


# ====================================================================== 후보 생성·배정
def neighbours(kv, vec: np.ndarray, topn: int) -> list[tuple[str, float]]:
    return [(w, float(s)) for w, s in kv.most_similar(positive=[vec], topn=topn)]


def gather_candidates(kv, cats: dict, topn: int = 30, kiwi=None) -> dict[str, dict]:
    """씨앗 어간·범주 중심의 최근접 토큰 → 어간별로 묶는다.

    반환 {어간: {'forms': {토큰: 유사도}, 'via': {씨앗/범주중심: 최대 유사도}}}
    """
    cand: dict[str, dict] = defaultdict(lambda: {"forms": {}, "via": {}})
    for cat, entry in cats.items():
        probes = [(f"{cat}:centroid", entry["vector"], topn * 2)] if entry["vector"] is not None else []
        probes += [(f"{cat}:{s}", d["vector"], topn) for s, d in entry["seeds"].items()]
        for name, vec, n in probes:
            for tok, sim in neighbours(kv, vec, n):
                lemma = lemmatize(tok, kiwi)
                if not lemma:
                    continue
                c = cand[lemma]
                c["forms"][tok] = max(c["forms"].get(tok, 0.0), sim)
                c["via"][name] = max(c["via"].get(name, 0.0), sim)
    return dict(cand)


def candidate_vector(kv, forms: dict[str, float]) -> np.ndarray:
    return unit(np.mean([unit(kv[f]) for f in forms], axis=0))


def assign(vec: np.ndarray, cats: dict, axis: np.ndarray | None = None) -> dict:
    """범주 중심과의 코사인 유사도 → 최댓값 범주, margin(1위−2위), 확신 축 투영."""
    sims = {c: float(vec @ e["vector"]) for c, e in cats.items() if e["vector"] is not None}
    order = sorted(sims, key=sims.get, reverse=True)
    best = order[0]
    margin = sims[best] - (sims[order[1]] if len(order) > 1 else 0.0)
    nearest_seed, nearest_sim = None, -1.0
    for c, e in cats.items():
        for s, d in e["seeds"].items():
            sim = float(vec @ d["vector"])
            if sim > nearest_sim:
                nearest_seed, nearest_sim = f"{s}({c})", sim
    return {"sims": sims, "assigned": best, "margin": margin, "nearest_seed": nearest_seed, "nearest_seed_sim": nearest_sim,
            "axis": float(vec @ axis) if axis is not None else None}


def certainty_axis(cats: dict, positive: str, negative: str) -> np.ndarray | None:
    p, n = cats.get(positive, {}).get("vector"), cats.get(negative, {}).get("vector")
    if p is None or n is None:
        return None
    return unit(p - n)


def already_in_lexicon(lemma: str, lex) -> list[str]:
    """어간 문자열이 현재 사전의 강도·hedge·booster 항목에 걸리는가 (걸리면 그 범주 이름)."""
    hits = []
    for cat in claims.STRENGTHS:
        if lex.any(lemma, "claim_strength", cat):
            hits.append(cat)
    for sec in ("hedges", "boosters"):
        if lex.has(sec) and lex.any(lemma, sec):
            hits.append(sec)
    return hits


# ====================================================================== 말뭉치
def load_titles(paths) -> list[str]:
    """제목 목록. 중복 전재(duplicate_of 가 있는 행)는 뺀다 — v3 점검과 같은 845개 기준."""
    seen, out = set(), []
    for p in paths:
        p = Path(p)
        if not p.exists():
            continue
        for row in json.loads(p.read_text(encoding="utf-8")):
            if row.get("duplicate_of"):
                continue
            t = (row.get("title") or "").strip()
            if t and t not in seen:
                seen.add(t)
                out.append(t)
    return out


def load_bodies(folder) -> list[str]:
    """scripts/raw_news/<article_id>.json → 본문 문장 (analyze_rq.py 와 같은 파일)."""
    out = []
    folder = Path(folder) if folder else None
    if not folder or not folder.exists():
        return out
    for f in sorted(folder.glob("*.json")):
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        body = r.get("body") or ""
        if body:
            out.extend(claims.split_sentences(body))
    return out


def load_abstracts(path) -> list[str]:
    p = Path(path) if path else None
    if not p or not p.exists():
        return []
    d = json.loads(p.read_text(encoding="utf-8"))
    return [r["text_ko"] for r in d.get("rows", []) if r.get("text_ko")]


class Corpus:
    """문장 목록 + 문장별 (주장 문장인가, 약물 단서가 있는가, 형태소 단위 집합) 을 한 번만 계산한다."""

    def __init__(self, sentences: list[tuple[str, str]], lex=None, kiwi=None):
        self.lex = lex or claims.load_lexicon()
        self.rows = []
        for group, s in sentences:
            norm = claims.normalize_text(s)
            coded = claims.code_sentence(norm, None, self.lex)
            self.rows.append({"group": group, "text": norm, "is_claim": coded["is_claim"], "has_drug": coded["has_drug"],
                              "units": sentence_units(norm, kiwi)})
        self.n = len(self.rows)
        self.n_claim = sum(r["is_claim"] for r in self.rows)
        self.n_drug = sum(r["has_drug"] for r in self.rows)

    @staticmethod
    def contains(row: dict, lemma: str) -> bool:
        """형태소 단위로 일치하면 True. 단위에 없고 어간이 세 글자 이상이면 부분 문자열로도 본다
        ('증가시키'·'불러일으키'처럼 접미사·복합 동사 어간은 형태소 단위에 없다)."""
        return lemma in row["units"] or (len(lemma) >= 3 and lemma in row["text"])

    def stats(self, lemma: str, n_examples: int = 3) -> dict:
        hit = [r for r in self.rows if self.contains(r, lemma)]
        n_sent = len(hit)
        n_claim = sum(r["is_claim"] for r in hit)
        n_drug = sum(r["has_drug"] for r in hit)
        # W13-2 coherence pair score: docs with BOTH ÷ docs with the first word (first = 약물 단서)
        p_given_drug = n_drug / self.n_drug if self.n_drug else None
        # PMI(후보, 주장 문장) = log2 P(후보, 주장) / (P(후보) P(주장))
        pmi = None
        if n_claim and n_sent and self.n_claim:
            pmi = math.log2((n_claim / self.n) / ((n_sent / self.n) * (self.n_claim / self.n)))
        ex = [r["text"] for r in hit if r["is_claim"]][:n_examples] or [r["text"] for r in hit][:n_examples]
        by_group = defaultdict(int)
        for r in hit:
            by_group[r["group"]] += 1
        return {"n_sent": n_sent, "n_claim": n_claim, "n_with_drug": n_drug, "p_given_drug": p_given_drug, "pmi_claim": pmi,
                "by_group": dict(by_group), "examples": [e[:140] for e in ex]}


# ====================================================================== 진단: 실루엣·군집
def seed_silhouette(cats: dict) -> float | None:
    """씨앗 벡터를 범주 라벨로 묶었을 때의 실루엣(코사인). 범주가 임베딩 공간에서 얼마나 갈라지는가."""
    X, y = [], []
    for c, e in cats.items():
        for d in e["seeds"].values():
            X.append(d["vector"])
            y.append(c)
    if len(set(y)) < 2 or len(y) <= len(set(y)):
        return None
    from sklearn.metrics import silhouette_score
    return float(silhouette_score(np.array(X), y, metric="cosine"))


def cluster_table(cats: dict, extra: list[tuple[str, np.ndarray]], k: int) -> dict:
    """씨앗 + 후보 벡터의 계층 군집(average linkage, cosine; W12-1 80쪽) 을 k 개로 잘라 범주별 분포를 센다."""
    from scipy.cluster.hierarchy import fcluster, linkage
    labels, X, cat_of = [], [], []
    for c, e in cats.items():
        for s, d in e["seeds"].items():
            labels.append(f"{s}[{c}]")
            X.append(d["vector"])
            cat_of.append(c)
    for name, v in extra:
        labels.append(name)
        X.append(v)
        cat_of.append("candidate")
    X = np.array(X)
    Z = linkage(X, method="average", metric="cosine")
    cl = fcluster(Z, t=k, criterion="maxclust")
    table = defaultdict(lambda: defaultdict(int))
    for c, l in zip(cat_of, cl):
        table[c][int(l)] += 1
    return {"Z": Z, "labels": labels, "clusters": cl.tolist(), "crosstab": {c: dict(v) for c, v in table.items()}}


def plot_dendrogram(ct: dict, out: Path, threshold: float = 0.6) -> bool:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib import font_manager
        from scipy.cluster.hierarchy import dendrogram
    except ImportError:
        return False
    ko = [f.name for f in font_manager.fontManager.ttflist if any(k in f.name for k in ("Nanum", "Noto Sans CJK", "Noto Sans KR", "Malgun", "AppleGothic", "UnDotum", "Baekmuk"))]
    if ko:
        plt.rcParams["font.family"] = ko[0]
    plt.rcParams["axes.unicode_minus"] = False
    fig, ax = plt.subplots(figsize=(max(8, len(ct["labels"]) * 0.32), 6))
    dendrogram(ct["Z"], labels=ct["labels"], leaf_rotation=90, color_threshold=threshold, ax=ax)
    ax.set_ylabel("cosine distance (average linkage)")
    ax.set_title("Seeds [category] and candidates — hierarchical clustering (W12-1)")
    fig.tight_layout()
    fig.savefig(out, dpi=140)
    plt.close(fig)
    return True


# ====================================================================== 실행
def status_of(row: dict, min_sim: float) -> str:
    if row["in_lexicon"]:
        return "already_in_lexicon"
    if row["is_seed"]:
        return "seed"
    if row.get("rejected_before"):
        return "rejected_in_v2"
    sim = row["nearest_seed_sim"]
    if sim >= min_sim and row["corpus"]["n_claim"] > 0:
        return "A_embedding+claim_sentence"
    if sim >= min_sim and row["corpus"]["n_sent"] > 0:
        return "B_embedding+corpus"
    if sim >= min_sim:
        return "C_embedding_only"
    return "D_weak"


def _candidate_rows(kv, cats, seed_stems, rejected, lex, corpus, topn, min_sim, axis=None, kiwi=None, known=None) -> list[dict]:
    """known: 사전에 문맥 조건이 붙은 정규식으로 들어 있어 어간만으로는 사전 일치가 안 되는 항목(프로젝트 추가 목록)."""
    known = known or {}
    rows = []
    for lemma, c in gather_candidates(kv, cats, topn, kiwi).items():
        vec = candidate_vector(kv, c["forms"])
        a = assign(vec, cats, axis)
        in_lex = already_in_lexicon(lemma, lex) or ([known[lemma]] if lemma in known else [])
        row = {"lemma": lemma, "is_seed": lemma in seed_stems or any(lemma.startswith(s) for s in seed_stems),
               "in_lexicon": in_lex, "rejected_before": rejected.get(lemma, ""),
               "forms": sorted(c["forms"], key=c["forms"].get, reverse=True)[:6],
               "via": sorted(c["via"].items(), key=lambda x: -x[1])[:3], **a, "corpus": corpus.stats(lemma)}
        row["status"] = status_of(row, min_sim)
        rows.append(row)
    rows.sort(key=lambda r: (r["assigned"], -r["nearest_seed_sim"]))
    return rows


def run(kv, seeds: dict, lex, corpus: Corpus, topn: int = 30, min_sim: float = 0.35, kiwi=None) -> dict:
    excl = seeds.get("exclude_forms", {})
    rejected = {k: v for k, v in (seeds.get("rejected_before") or {}).items()}
    cats = category_vectors(kv, seeds["strength"], excl)
    ax = seeds.get("axis", {})
    axis = certainty_axis(cats, ax.get("positive", "direct"), ax.get("negative", "possible"))
    seed_stems = {s for st in seeds["strength"].values() for s in st}
    known = {s: cat for cat, st in (seeds.get("project_additions") or {}).items() for s in st}
    rows = _candidate_rows(kv, cats, seed_stems, rejected, lex, corpus, topn, min_sim, axis, kiwi, known)

    # hedge / booster: 두 중심만 있는 작은 공간
    hb_cats = category_vectors(kv, {"hedges": seeds.get("hedges", []), "boosters": seeds.get("boosters", [])}, excl)
    hb_seed_stems = set(seeds.get("hedges", [])) | set(seeds.get("boosters", []))
    hb_rows = _candidate_rows(kv, hb_cats, hb_seed_stems, rejected, lex, corpus, topn, min_sim, None, kiwi, known)

    # 프로젝트 추가 항목 재점검: 씨앗과 같은 기준으로
    recheck = []
    for cat, stems in seeds.get("project_additions", {}).items():
        for s in stems:
            v, forms = stem_vector(kv, s, exclude=excl.get(s))
            item = {"lemma": s, "listed_as": cat, "forms": forms[:6], "corpus": corpus.stats(s)}
            if v is not None:
                item.update(assign(v, cats, axis))
            recheck.append(item)

    top = sorted([r for r in rows if r["status"].startswith(("A", "B"))], key=lambda r: -r["nearest_seed_sim"])[:24]
    ct = cluster_table(cats, [(f"{r['lemma']}?", candidate_vector(kv, {f: 1.0 for f in r["forms"]})) for r in top], k=len(cats))
    return {"cats": cats, "axis": axis, "rows": rows, "hb_cats": hb_cats, "hb_rows": hb_rows, "recheck": recheck,
            "silhouette": seed_silhouette(cats), "cluster": ct}


def _fmt(x, nd=2):
    return "–" if x is None else (f"{x:.{nd}f}" if isinstance(x, float) else str(x))


def write_outputs(res: dict, out: Path, corpus: Corpus, meta: dict, max_table: int = 25) -> None:
    out.mkdir(parents=True, exist_ok=True)
    cols = ["lemma", "assigned", "status", "nearest_seed", "nearest_seed_sim", "margin", "axis", "sim_direct", "sim_possible", "sim_association", "sim_none",
            "n_sent", "n_claim", "n_with_drug", "p_given_drug", "pmi_claim", "forms", "in_lexicon", "rejected_before", "example"]

    def flat(r):
        return {"lemma": r["lemma"], "assigned": r["assigned"], "status": r["status"], "nearest_seed": r["nearest_seed"],
                "nearest_seed_sim": round(r["nearest_seed_sim"], 3), "margin": round(r["margin"], 3), "axis": None if r["axis"] is None else round(r["axis"], 3),
                **{f"sim_{c}": round(v, 3) for c, v in r["sims"].items()},
                "n_sent": r["corpus"]["n_sent"], "n_claim": r["corpus"]["n_claim"], "n_with_drug": r["corpus"]["n_with_drug"],
                "p_given_drug": None if r["corpus"]["p_given_drug"] is None else round(r["corpus"]["p_given_drug"], 4),
                "pmi_claim": None if r["corpus"]["pmi_claim"] is None else round(r["corpus"]["pmi_claim"], 2),
                "forms": " ".join(r["forms"]), "in_lexicon": ",".join(r["in_lexicon"]), "rejected_before": r.get("rejected_before", ""), "example": (r["corpus"]["examples"] or [""])[0]}

    all_rows = [{**flat(r), "table": "strength"} for r in res["rows"]] + [{**flat(r), "table": "hedge_booster"} for r in res["hb_rows"]]
    with (out / "candidates.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["table"] + cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(all_rows)
    slim = {"meta": meta, "silhouette_seeds": res["silhouette"], "cluster_crosstab": res["cluster"]["crosstab"],
            "strength": [{k: v for k, v in r.items()} for r in res["rows"]], "hedge_booster": res["hb_rows"], "project_additions": res["recheck"]}
    (out / "candidates.json").write_text(json.dumps(slim, ensure_ascii=False, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)), encoding="utf-8")
    plotted = plot_dendrogram(res["cluster"], out / "dendrogram.png")

    L = []
    L.append(f"# 사전 확장 후보 (자동 생성 {meta['date']})\n")
    L.append("이 표는 **사람 검토용 후보**다. 여기 있는 항목은 아직 사전(`config/lexicon_ko.yaml`)에 없다. 방법: `docs/lexicon_expansion_method.md`.\n")
    L.append("## 1. 실행 정보\n")
    L.append(f"- 벡터: `{meta['vectors']}` (어휘 {meta['vocab']:,}, {meta['dim']}차원)")
    L.append(f"- 말뭉치: 문장 {corpus.n:,} (그룹별 {meta['corpus_groups']}), 주장 문장 {corpus.n_claim:,}, 약물 단서 문장 {corpus.n_drug:,}")
    L.append(f"- topn={meta['topn']}, min_sim={meta['min_sim']}\n")
    L.append("## 2. 씨앗 점검\n")
    L.append("| 범주 | 어간 | 벡터 어휘에서 모은 형태 (상위) | 형태 수 |\n|---|---|---|---|")
    for c, e in res["cats"].items():
        for s, d in e["seeds"].items():
            L.append(f"| {c} | {s} | {' '.join(d['forms'][:5])} | {len(d['forms'])} |")
        for s in e["missing"]:
            L.append(f"| {c} | {s} | **어휘에 없음** | 0 |")
    L.append("")
    L.append("## 3. 진단: 범주가 임베딩 공간에서 갈라지는가\n")
    L.append(f"- 씨앗 벡터의 범주별 실루엣(코사인): **{_fmt(res['silhouette'])}** (W11-2 46·48쪽: 1에 가까울수록 범주가 뚜렷. 짧은 텍스트에서는 0.2 정도가 보통)")
    L.append(f"- 씨앗 + 상위 후보를 average-linkage(cosine)로 묶고 {len(res['cats'])}개로 잘랐을 때 (W12-1 80–81쪽):\n")
    clusters = sorted({k for v in res["cluster"]["crosstab"].values() for k in v})
    L.append("| 범주 \\ 군집 | " + " | ".join(str(k) for k in clusters) + " |\n|---|" + "---|" * len(clusters))
    for c, v in res["cluster"]["crosstab"].items():
        L.append(f"| {c} | " + " | ".join(str(v.get(k, 0)) for k in clusters) + " |")
    L.append("")
    L.append("읽는 법: 한 범주의 씨앗이 여러 군집에 흩어지거나 두 범주가 한 군집에 모이면, 임베딩 유사도만으로는 그 범주들을 가를 수 없다는 뜻이다. "
             "그 경우 후보의 범주 배정은 참고값이고 사람이 예문으로 정해야 한다 (W12-1 81쪽 \"Always check the results against the original texts\").\n")
    if plotted:
        L.append("![dendrogram](dendrogram.png)\n")
    L.append("## 4. 강도 후보 (범주별, 상태 A·B 우선)\n")
    L.append("상태: A = 임베딩 유사도 ≥ min_sim **그리고** 주장 문장에 등장 / B = 유사도 충족, 말뭉치에 등장(주장 문장 아님) / "
             "C = 유사도만 충족, 말뭉치에 없음 / D = 약함 / R = v2에서 이유를 적고 뺀 항목(다시 넣지 않는다, `docs/lexicon_changes.md` 2.2절). "
             "`axis` 는 확신 축 투영값(+ 단정 쪽, − 유보 쪽).\n")
    for c in claims.STRENGTHS:
        sub = [r for r in res["rows"] if r["assigned"] == c and r["status"] not in ("seed", "already_in_lexicon")]
        sub.sort(key=lambda r: (r["status"], -r["nearest_seed_sim"]))
        L.append(f"### {c} ({len(sub)}개, 상위 {min(max_table, len(sub))}개 표시)\n")
        L.append("| 어간 | 상태 | 가장 가까운 씨앗 (cos) | margin | axis | 문장 수 | 주장 문장 | P(후보\\|약물) | 예문 |\n|---|---|---|---|---|---|---|---|---|")
        for r in sub[:max_table]:
            ex = (r["corpus"]["examples"] or [""])[0].replace("|", "¦")
            st = "R" if r["status"] == "rejected_in_v2" else r["status"][0]
            L.append(f"| {r['lemma']} | {st} | {r['nearest_seed']} ({r['nearest_seed_sim']:.2f}) | {r['margin']:.2f} | {_fmt(r['axis'])} | "
                     f"{r['corpus']['n_sent']} | {r['corpus']['n_claim']} | {_fmt(r['corpus']['p_given_drug'], 3)} | {ex[:70]} |")
        L.append("")
    skipped = [r for r in res["rows"] if r["status"] == "already_in_lexicon"]
    if skipped:
        L.append(f"이미 사전에 있어 표에서 뺀 어간 ({len(skipped)}개): " + ", ".join(f"{r['lemma']}→{'/'.join(r['in_lexicon'])}" for r in skipped[:40]) + "\n")
    L.append("## 5. hedge / booster 후보\n")
    L.append("| 어간 | 배정 | 상태 | 가장 가까운 씨앗 (cos) | margin | 문장 수 | 주장 문장 | 예문 |\n|---|---|---|---|---|---|---|---|")
    for r in [r for r in res["hb_rows"] if r["status"] not in ("seed", "already_in_lexicon")][:max_table * 2]:
        ex = (r["corpus"]["examples"] or [""])[0].replace("|", "¦")
        st = "R" if r["status"] == "rejected_in_v2" else r["status"][0]
        L.append(f"| {r['lemma']} | {r['assigned']} | {st} | {r['nearest_seed']} ({r['nearest_seed_sim']:.2f}) | {r['margin']:.2f} | "
                 f"{r['corpus']['n_sent']} | {r['corpus']['n_claim']} | {ex[:70]} |")
    L.append("")
    L.append("## 6. 프로젝트 추가 항목 재점검 (이미 사전에 있는 것)\n")
    L.append("v2·v3에서 근거 없이 넣은 항목을 후보와 같은 잣대로 본 것이다. 임베딩이 다른 범주를 가리키거나 말뭉치에 0건이면 보고서에 그 사실을 적어야 한다.\n")
    L.append("| 어간 | 사전 범주 | 임베딩 배정 (cos) | margin | axis | 문장 수 | 주장 문장 | 비고 |\n|---|---|---|---|---|---|---|---|")
    for r in res["recheck"]:
        note = []
        if "assigned" not in r:
            note.append("벡터 어휘에 없음")
        elif r["assigned"] != r["listed_as"]:
            note.append(f"임베딩은 {r['assigned']} 쪽")
        if r["corpus"]["n_sent"] == 0:
            note.append("말뭉치 0건")
        L.append(f"| {r['lemma']} | {r['listed_as']} | {r.get('assigned', '–')} ({_fmt(r.get('sims', {}).get(r.get('assigned')) if 'assigned' in r else None)}) | "
                 f"{_fmt(r.get('margin'))} | {_fmt(r.get('axis'))} | {r['corpus']['n_sent']} | {r['corpus']['n_claim']} | {'; '.join(note) or '—'} |")
    L.append("")
    L.append("## 7. 다음 단계 (사람이 한다)\n")
    L.append("1. 상태 A 후보부터 예문(`candidates.csv`의 `example`, 본문 말뭉치가 있으면 KWIC)을 읽고 네 범주 중 하나로 정하거나 버린다. "
             "임베딩 배정과 다르게 정해도 된다. 방향(높이다/낮추다)과 부정은 임베딩이 구분하지 못한다.")
    L.append("2. 받아들인 항목은 `config/lexicon_ko.yaml`에 넣고, 주석에 `# v4 후보: cos=0.xx (씨앗), 주장 문장 n건, 검토자·날짜` 를 남긴다. "
             "`docs/lexicon_changes.md`에 표로 적는다.")
    L.append("3. `python -m pytest scripts/tests/test_claims.py` 를 돌리고, 제목 845개에 v3와 v4를 함께 돌려 강도 분포가 어떻게 바뀌는지 적는다 (v3 때와 같은 점검).")
    L.append("4. 상태 C(말뭉치 0건)는 넣지 않는다. 사전은 이 말뭉치를 코딩하는 도구이므로 등장하지 않는 표현은 비율에 영향을 주지 못한다.")
    (out / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--vectors", required=True, help="gensim KeyedVectors (.kv) 또는 word2vec 텍스트/바이너리 형식")
    ap.add_argument("--seeds", default=str(DEFAULT_SEEDS))
    ap.add_argument("--lexicon", default=str(claims.DEFAULT_LEXICON))
    ap.add_argument("--titles", nargs="*", default=[str(p) for p in DEFAULT_TITLES], help="제목이 든 JSON 목록 (title 필드)")
    ap.add_argument("--bodies", default=None, help="기사 본문 폴더 (scripts/raw_news)")
    ap.add_argument("--abstracts", default=None, help="번역 초록 JSON (scripts/abstract_translations.json)")
    ap.add_argument("--topn", type=int, default=30)
    ap.add_argument("--min-sim", type=float, default=0.35)
    ap.add_argument("--max-table", type=int, default=25)
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    a = ap.parse_args(argv)

    seeds = yaml.safe_load(Path(a.seeds).read_text(encoding="utf-8"))
    lex = claims.load_lexicon(a.lexicon)
    print("loading vectors …", flush=True)
    kv = load_vectors(a.vectors)
    sentences = [("title", t) for t in load_titles(a.titles)] + [("body", s) for s in load_bodies(a.bodies)] + [("abstract", s) for s in load_abstracts(a.abstracts)]
    corpus = Corpus(sentences, lex)
    groups = defaultdict(int)
    for g, _ in sentences:
        groups[g] += 1
    print(f"corpus: {corpus.n} sentences {dict(groups)}, claim sentences {corpus.n_claim}", flush=True)
    res = run(kv, seeds, lex, corpus, topn=a.topn, min_sim=a.min_sim)
    meta = {"date": datetime.date.today().isoformat(), "vectors": Path(a.vectors).name, "vocab": len(kv.key_to_index), "dim": kv.vector_size,
            "topn": a.topn, "min_sim": a.min_sim, "corpus_groups": dict(groups), "seeds_file": Path(a.seeds).name}
    write_outputs(res, Path(a.out), corpus, meta, a.max_table)
    n_ab = sum(r["status"].startswith(("A", "B")) for r in res["rows"])
    print(f"strength candidates: {len(res['rows'])} (A/B: {n_ab}); hedge/booster candidates: {len(res['hb_rows'])}; silhouette(seeds) = {_fmt(res['silhouette'])}")
    print("wrote", Path(a.out) / "summary.md")
    return res


if __name__ == "__main__":
    main()
