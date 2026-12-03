#!/usr/bin/env python3
"""counter-fitting (Mrkšić et al. 2016): 유의어는 당기고 반의어는 밀어내도록 단어 벡터를 다시 맞춘다.

왜: 분포 의미론 벡터(fastText cc.ko.300)에서 '높이다'와 '낮추다', '관련'과 '무관'은 같은 문맥에 나오므로 이웃이다.
    expand_lexicon.py 의 최근접 이웃 후보 생성이 방향·긍부정을 못 가르는 원인이다. counter-fitting 은
    사전의 유의어·반의어 쌍을 제약으로 써서 벡터 공간 자체를 고친다. 세 항 (원 논문 §3):
      AR  antonym repel     반의어 쌍의 코사인을 0 이하로 민다        max(0, cos(u,v) - (1 - δ)), δ = 1
      SA  synonym attract   유의어 쌍의 코사인을 1 쪽으로 당긴다      max(0, (1 - cos(u,v)) - γ),  γ = 0
      VSP vector space preservation  원래 이웃과의 코사인은 유지한다  max(0, cos0(u,v) - cos(u,v))
    원 구현은 쌍마다 SGD 를 돌리고, 여기서는 쌍을 한꺼번에 모아 단어별 평균 기울기로 갱신한다 (결과는 같은 방향).

입력  --vectors  gensim KeyedVectors (.kv) 또는 word2vec 형식
      --constraints config/counterfit_constraints.yaml  (어간 묶음; 활용형으로 펼친다)
출력  --out      다시 맞춘 벡터 (.kv; 원 어휘 전체를 담고 제약·이웃에 든 단어만 바뀐다)
      --report   전후 비교 (markdown): 반의어 쌍 코사인, 씨앗 실루엣, 시험 단어 축 투영, 씨앗 이웃 목록

사용
  python scripts/counterfit_vectors.py --vectors cc.ko.300.top400k.kv --out cc.ko.300.cf.kv --report docs/lexicon_expansion/counterfit_report.md
  python scripts/expand_lexicon.py --vectors cc.ko.300.cf.kv --out docs/lexicon_expansion_cf
"""
from __future__ import annotations

import argparse
import datetime
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import yaml

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
import expand_lexicon as ex  # noqa: E402

DEFAULT_CONSTRAINTS = REPO / "config" / "counterfit_constraints.yaml"


# ====================================================================== 제약 펼치기
def expand_groups(kv, groups: list[dict], max_forms: int = 20) -> dict[str, dict[str, list[str]]]:
    """{묶음 이름: {어간: [활용형 토큰]}}. 어휘에 없는 어간은 빠진다."""
    out = {}
    for g in groups:
        forms = {}
        for s in g["stems"]:
            f = ex.seed_forms(kv, s, max_forms=max_forms)
            if f:
                forms[s] = f
        out[g["name"]] = forms
    return out


def make_pairs(groups: dict[str, dict[str, list[str]]], antonyms: list[dict], include_project: bool):
    """(유의어 토큰 쌍, 반의어 토큰 쌍). 같은 묶음 안: 같은 어간의 활용형끼리 + 다른 어간의 활용형끼리."""
    syn, ant = set(), set()
    for name, stems in groups.items():
        toks = [t for forms in stems.values() for t in forms]
        for i in range(len(toks)):
            for j in range(i + 1, len(toks)):
                syn.add((toks[i], toks[j]))
    for a in antonyms:
        if a.get("source") == "project" and not include_project:
            continue
        ta = [t for forms in groups.get(a["a"], {}).values() for t in forms]
        tb = [t for forms in groups.get(a["b"], {}).values() for t in forms]
        for x in ta:
            for y in tb:
                ant.add((x, y))
    return sorted(syn), sorted(ant)


# ====================================================================== counter-fitting
def _unit_rows(M):
    n = np.linalg.norm(M, axis=1, keepdims=True)
    n[n == 0] = 1
    return M / n


def original_neighbours(X: np.ndarray, k: int = 10, min_cos: float = 0.6, block: int = 2000) -> np.ndarray:
    """각 행의 원래 최근접 k개 (cos ≥ min_cos) → (i, j, cos0) 배열. VSP 항에 쓴다."""
    rows = []
    for s in range(0, len(X), block):
        S = X[s:s + block] @ X.T
        for r in range(S.shape[0]):
            S[r, s + r] = -1
        idx = np.argpartition(-S, k, axis=1)[:, :k]
        for r in range(S.shape[0]):
            for j in idx[r]:
                c = S[r, j]
                if c >= min_cos:
                    rows.append((s + r, int(j), float(c)))
    return np.array(rows, dtype=np.float64)


def counterfit(X: np.ndarray, syn: np.ndarray, ant: np.ndarray, nb: np.ndarray, *, epochs: int = 30, lr: float = 0.2,
               delta: float = 1.0, gamma: float = 0.0, w_ar: float = 1.0, w_sa: float = 1.0, w_vsp: float = 1.0, log=None) -> np.ndarray:
    """X: 단위 벡터 행렬 (n×d). syn/ant: (m×2) 정수 인덱스. nb: (m×3) [i, j, cos0]."""
    X = _unit_rows(X.astype(np.float64).copy())
    n, d = X.shape

    def accumulate(G, C, pairs, grad_fn):
        if len(pairs) == 0:
            return
        i, j = pairs[:, 0].astype(int), pairs[:, 1].astype(int)
        u, v = X[i], X[j]
        cos = np.einsum("ij,ij->i", u, v)
        g_u, g_v, active = grad_fn(u, v, cos, pairs)          # g = 올려야 할 방향 (gradient ascent on cos) 또는 내릴 방향
        np.add.at(G, i[active], g_u[active])
        np.add.at(G, j[active], g_v[active])
        np.add.at(C, i[active], 1)
        np.add.at(C, j[active], 1)

    def ar(u, v, cos, pairs):          # cos 를 줄인다: u -= (v - cos u)
        active = cos > (1 - delta)
        return -(v - cos[:, None] * u), -(u - cos[:, None] * v), active

    def sa(u, v, cos, pairs):          # cos 를 늘린다
        active = (1 - cos) > gamma
        return (v - cos[:, None] * u), (u - cos[:, None] * v), active

    def vsp(u, v, cos, pairs):         # 원래보다 멀어졌으면 다시 당긴다
        active = cos < pairs[:, 2]
        return (v - cos[:, None] * u), (u - cos[:, None] * v), active

    for ep in range(epochs):
        G = np.zeros_like(X)
        C = np.zeros(n)
        for w, pairs, fn in ((w_ar, ant, ar), (w_sa, syn, sa), (w_vsp, nb, vsp)):
            Gt, Ct = np.zeros_like(X), np.zeros(n)
            accumulate(Gt, Ct, pairs, fn)
            Ct[Ct == 0] = 1
            G += w * Gt / Ct[:, None]
        X = _unit_rows(X + lr * G)
        if log and (ep % 10 == 0 or ep == epochs - 1):
            log(f"  epoch {ep + 1}/{epochs}: antonym mean cos {pair_cos(X, ant):.3f}, synonym mean cos {pair_cos(X, syn):.3f}")
    return X


def pair_cos(X, pairs) -> float:
    if len(pairs) == 0:
        return float("nan")
    i, j = pairs[:, 0].astype(int), pairs[:, 1].astype(int)
    return float(np.mean(np.einsum("ij,ij->i", X[i], X[j])))


# ====================================================================== 전후 비교
def eval_axes(kv, groups: dict, antonyms: list[dict], held_out: dict) -> list[dict]:
    """제약에 안 쓴 시험 어간을 '묶음 a 중심 − 묶음 b 중심' 축에 투영해 부호가 맞는지 센다 (W13-1 custom semantic axes)."""
    out = []
    for a in antonyms:
        va = [ex.stem_vector(kv, s)[0] for s in groups.get(a["a"], {})]
        vb = [ex.stem_vector(kv, s)[0] for s in groups.get(a["b"], {})]
        va, vb = [v for v in va if v is not None], [v for v in vb if v is not None]
        if not va or not vb:
            continue
        axis = ex.unit(ex.unit(np.mean(va, 0)) - ex.unit(np.mean(vb, 0)))
        tests = [(s, +1) for s in held_out.get(a["a"], [])] + [(s, -1) for s in held_out.get(a["b"], [])]
        rows = []
        for s, sign in tests:
            v, _ = ex.stem_vector(kv, s)
            if v is None:
                continue
            p = float(v @ axis)
            rows.append({"stem": s, "expect": sign, "proj": p, "ok": (p > 0) == (sign > 0)})
        out.append({"axis": f"{a['a']} − {a['b']}", "source": a.get("source"), "rows": rows, "ok": sum(r["ok"] for r in rows), "n": len(rows)})
    return out


def seed_silhouette(kv, seeds_path: Path) -> float | None:
    seeds = yaml.safe_load(seeds_path.read_text(encoding="utf-8"))
    cats = ex.category_vectors(kv, seeds["strength"], seeds.get("exclude_forms"))
    return ex.seed_silhouette(cats)


def antonym_stem_cos(kv, groups, antonyms) -> list[dict]:
    rows = []
    for a in antonyms:
        for sa_ in groups.get(a["a"], {}):
            for sb in groups.get(a["b"], {}):
                va, vb = ex.stem_vector(kv, sa_)[0], ex.stem_vector(kv, sb)[0]
                if va is not None and vb is not None:
                    rows.append({"pair": f"{sa_} ↔ {sb}", "axis": f"{a['a']} − {a['b']}", "cos": float(va @ vb)})
    return rows


def neighbours_of(kv, stem: str, topn: int = 8) -> list[str]:
    v, _ = ex.stem_vector(kv, stem)
    if v is None:
        return []
    seen, out = set(), []
    for tok, _s in kv.most_similar(positive=[v], topn=topn * 4):
        lemma = ex.lemmatize(tok)
        if lemma and lemma != stem and not lemma.startswith(stem) and lemma not in seen:
            seen.add(lemma)
            out.append(lemma)
        if len(out) >= topn:
            break
    return out


# ====================================================================== 실행
def run(kv, cfg: dict, *, top_vocab: int = 30000, epochs: int = 30, lr: float = 0.2, k_nb: int = 10, delta: float = 1.0, gamma: float = 0.0, log=print):
    groups = expand_groups(kv, cfg["synonyms"])
    syn_t, ant_t = make_pairs(groups, cfg["antonyms"], cfg.get("include_project_antonyms", True))
    constrained = sorted({t for p in syn_t + ant_t for t in p})
    # 다시 맞출 부분 어휘: 제약 토큰 + 빈도 상위 top_vocab (VSP 이웃과 후보 생성에 쓰이는 범위)
    sub = list(dict.fromkeys(constrained + kv.index_to_key[:top_vocab]))
    pos = {t: i for i, t in enumerate(sub)}
    X = _unit_rows(np.array([kv[t] for t in sub], dtype=np.float64))
    log(f"constraints: synonym pairs {len(syn_t):,}, antonym pairs {len(ant_t):,}, constrained tokens {len(constrained):,}, sub-vocab {len(sub):,}")
    nb = original_neighbours(X, k=k_nb)
    ant_set = {(pos[a], pos[b]) for a, b in ant_t} | {(pos[b], pos[a]) for a, b in ant_t}
    nb = np.array([r for r in nb if (int(r[0]), int(r[1])) not in ant_set]) if len(nb) else nb   # 반의어 쌍은 보존 대상에서 뺀다
    syn = np.array([(pos[a], pos[b]) for a, b in syn_t], dtype=np.int64)
    ant = np.array([(pos[a], pos[b]) for a, b in ant_t], dtype=np.int64)
    log(f"VSP neighbour pairs {len(nb):,}; before: antonym mean cos {pair_cos(X, ant):.3f}, synonym mean cos {pair_cos(X, syn):.3f}")
    X2 = counterfit(X, syn, ant, nb, epochs=epochs, lr=lr, delta=delta, gamma=gamma, log=log)
    from gensim.models import KeyedVectors
    kv2 = KeyedVectors(kv.vector_size)
    M = kv.vectors.astype(np.float32).copy()
    for t, i in pos.items():
        M[kv.key_to_index[t]] = (X2[i] * np.linalg.norm(kv[t])).astype(np.float32)   # 원래 크기 유지(코사인만 바뀜)
    kv2.add_vectors(kv.index_to_key, M)
    return kv2, groups, {"syn_pairs": len(syn_t), "ant_pairs": len(ant_t), "tokens": len(constrained), "sub": len(sub), "nb": len(nb),
                         "ant_cos_before": pair_cos(X, ant), "ant_cos_after": pair_cos(X2, ant), "syn_cos_before": pair_cos(X, syn), "syn_cos_after": pair_cos(X2, syn)}


def write_report(path: Path, kv, kv2, groups, cfg, stats, seeds_path: Path, meta: dict):
    ant = cfg["antonyms"]
    L = [f"# counter-fitting 전후 비교 ({meta['date']})\n",
         "Mrkšić et al. 2016 의 세 항(반의어 밀기 · 유의어 당기기 · 원 이웃 보존)을 `config/counterfit_constraints.yaml` 의 제약으로 돌린 결과다. "
         "제약 쌍은 사전 범주에서 손으로 만들었고(출처 lexicon/project), 우리말샘 유의어·반대말로 바꿔 넣을 수 있다.\n",
         "## 1. 실행 정보\n",
         f"- 벡터 `{meta['vectors']}` → `{meta['out']}`; epochs {meta['epochs']}, lr {meta['lr']}, δ {meta.get('delta', 1.0)}, γ {meta.get('gamma', 0.0)}, 부분 어휘 {stats['sub']:,}",
         f"- 유의어 쌍 {stats['syn_pairs']:,}, 반의어 쌍 {stats['ant_pairs']:,} (토큰 {stats['tokens']:,}), 보존 이웃 쌍 {stats['nb']:,}",
         f"- 프로젝트 반의 쌍(단정↔가능) 포함: {cfg.get('include_project_antonyms', True)}\n",
         "## 2. 제약에 쓴 쌍의 평균 코사인\n", "| | 전 | 후 |\n|---|---|---|",
         f"| 반의어 쌍 (목표 ≤ 0) | {stats['ant_cos_before']:.3f} | {stats['ant_cos_after']:.3f} |",
         f"| 유의어 쌍 (목표 → 1) | {stats['syn_cos_before']:.3f} | {stats['syn_cos_after']:.3f} |\n",
         "## 3. 씨앗 실루엣 (expand_lexicon 의 네 강도 범주, 코사인)\n"]
    s1, s2 = seed_silhouette(kv, seeds_path), seed_silhouette(kv2, seeds_path)
    L.append(f"| 전 | 후 |\n|---|---|\n| {ex._fmt(s1)} | {ex._fmt(s2)} |\n")
    L.append("## 4. 어간 쌍 코사인 (반의 묶음 사이)\n")
    L.append("| 쌍 | 축 | 전 | 후 |\n|---|---|---|---|")
    b, a = antonym_stem_cos(kv, groups, ant), antonym_stem_cos(kv2, groups, ant)
    for r1, r2 in zip(b, a):
        L.append(f"| {r1['pair']} | {r1['axis']} | {r1['cos']:.2f} | {r2['cos']:.2f} |")
    L.append("")
    L.append("## 5. 제약에 넣지 않은 시험 어간: 축 투영 부호 (held_out)\n")
    L.append("축 = 묶음 a 중심 − 묶음 b 중심. '+'면 a 쪽. 제약을 만들 때 쓰지 않은 단어이므로 일반화를 본다.\n")
    L.append("| 축 | 출처 | 전 (맞춘 수) | 후 (맞춘 수) | 어간별 (후) |\n|---|---|---|---|---|")
    for e1, e2 in zip(eval_axes(kv, groups, ant, cfg.get("held_out", {})), eval_axes(kv2, groups, ant, cfg.get("held_out", {}))):
        cells = ", ".join(f"{r['stem']} {r['proj']:+.2f}{'' if r['ok'] else ' ✗'}" for r in e2["rows"])
        L.append(f"| {e1['axis']} | {e1['source']} | {e1['ok']}/{e1['n']} | {e2['ok']}/{e2['n']} | {cells} |")
    L.append("")
    L.append("## 6. 씨앗의 최근접 이웃 (어간으로 접음, 자기 활용형 제외)\n")
    L.append("| 씨앗 | 전 | 후 |\n|---|---|---|")
    for s in ["유발", "높이", "낮추", "관련", "무관", "가능성", "확실"]:
        L.append(f"| {s} | {' '.join(neighbours_of(kv, s))} | {' '.join(neighbours_of(kv2, s))} |")
    L.append("")
    L.append("## 7. 읽는 법\n")
    L.append("- 2·4절은 제약에 직접 쓴 쌍이므로 내려가는 것이 당연하다. **증거는 3절(실루엣)과 5절(시험 어간)** 이다.")
    L.append("- 6절에서 '높이'의 이웃에 '낮추·감소'가 남아 있으면 제약이 활용형을 다 덮지 못한 것이다 (`max_forms` 를 늘리거나 묶음에 어간을 더한다).")
    L.append("- 단정↔가능 쌍은 국어사전의 반의 관계가 아니다(출처 project). 이 쌍을 빼고(`include_project_antonyms: false`) 돌린 결과도 함께 보고하는 것이 안전하다.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--vectors", required=True)
    ap.add_argument("--constraints", default=str(DEFAULT_CONSTRAINTS))
    ap.add_argument("--seeds", default=str(ex.DEFAULT_SEEDS))
    ap.add_argument("--out", required=True, help="다시 맞춘 벡터를 저장할 .kv 경로")
    ap.add_argument("--report", default=str(REPO / "docs" / "lexicon_expansion" / "counterfit_report.md"))
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--lr", type=float, default=0.2)
    ap.add_argument("--top-vocab", type=int, default=30000)
    ap.add_argument("--delta", type=float, default=1.0, help="반의어 밀기 여유: 코사인을 1-delta 이하로 (논문 기본 1.0)")
    ap.add_argument("--gamma", type=float, default=0.3, help="유의어 당기기 여유: 코사인 거리를 gamma 이하로. 논문 기본 0.0 은 묶음을 한 점으로 모아 이웃 탐색이 죽으므로 0.3 을 기본으로 둔다")
    ap.add_argument("--no-project-antonyms", action="store_true", help="출처 project 인 반의 쌍(단정↔가능)을 빼고 돌린다")
    a = ap.parse_args(argv)
    cfg = yaml.safe_load(Path(a.constraints).read_text(encoding="utf-8"))
    if a.no_project_antonyms:
        cfg["include_project_antonyms"] = False
    print("loading vectors …", flush=True)
    kv = ex.load_vectors(a.vectors)
    kv2, groups, stats = run(kv, cfg, top_vocab=a.top_vocab, epochs=a.epochs, lr=a.lr, delta=a.delta, gamma=a.gamma)
    kv2.save(a.out)
    meta = {"date": datetime.date.today().isoformat(), "vectors": Path(a.vectors).name, "out": Path(a.out).name, "epochs": a.epochs, "lr": a.lr, "delta": a.delta, "gamma": a.gamma}
    write_report(Path(a.report), kv, kv2, groups, cfg, stats, Path(a.seeds), meta)
    print("wrote", a.out, "and", a.report)


if __name__ == "__main__":
    main()
