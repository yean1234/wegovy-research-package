#!/usr/bin/env python3
"""우리말샘(국립국어원) 열린 API 에서 유의어·반대말을 받아 counter-fitting 제약 후보를 만든다.

상태: **키 없이 작성했고 실제 응답으로 검증하지 못했다.** 응답 JSON 의 필드 이름(relation_info / type / word)은
우리말샘 API 문서 기준이며, 바뀌었으면 --dump 로 원 응답을 저장해 보고 _walk_relations 를 고치면 된다.

키: https://opendict.korean.go.kr 에 로그인 → 열린 API → 키 발급. .env 에 OPENDICT_KEY=... 로 둔다.
라이선스: 우리말샘 자료는 CC BY-SA 2.0 KR. 제약 파일에 출처를 남긴다.

사용
  python scripts/fetch_opendict_constraints.py --stems 높이다 낮추다 관련 무관 유발하다 --dry-run     # 호출할 URL 만 출력
  python scripts/fetch_opendict_constraints.py --from-constraints config/counterfit_constraints.yaml --out scripts/opendict_relations.json
출력: {어간: {"synonyms": [...], "antonyms": [...], "senses": n}} — 사람이 보고 config/counterfit_constraints.yaml 에 옮긴다.
      (동음이의어가 섞이므로 자동으로 넣지 않는다. '높이'는 '높이다'와 '높이(height)'가 따로 있다.)
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time
import urllib.parse
import urllib.request

import yaml

REPO = pathlib.Path(__file__).resolve().parent.parent
SEARCH = "https://opendict.korean.go.kr/api/search"
VIEW = "https://opendict.korean.go.kr/api/view"
SYN_TYPES = ("비슷한말", "유의어", "동의어")
ANT_TYPES = ("반대말", "반의어")


def env_key() -> str | None:
    p = REPO / ".env"
    if not p.exists():
        return None
    for line in p.read_text(encoding="utf-8-sig").splitlines():
        k, _, v = line.partition("=")
        if k.strip() == "OPENDICT_KEY":
            return v.strip().strip("\"'")
    return None


def _get(url: str, timeout: int = 30):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "wegovy-research-package"}), timeout=timeout) as r:
        return json.load(r)


def search_url(key: str, word: str) -> str:
    return SEARCH + "?" + urllib.parse.urlencode({"key": key, "q": word, "req_type": "json", "advanced": "y", "method": "exact", "num": 20})


def view_url(key: str, target_code: str) -> str:
    return VIEW + "?" + urllib.parse.urlencode({"key": key, "method": "target_code", "q": target_code, "req_type": "json"})


def _walk_relations(obj, out: list[tuple[str, str]]):
    """응답 어디에 있든 {'type': ..., 'word': ...} 꼴의 관계 항목을 모은다 (필드 위치가 바뀌어도 견디도록)."""
    if isinstance(obj, dict):
        if "type" in obj and "word" in obj and isinstance(obj["word"], str):
            out.append((str(obj["type"]), obj["word"]))
        for v in obj.values():
            _walk_relations(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _walk_relations(v, out)


def relations_for(key: str, word: str, get=_get, sleep: float = 0.2, dump: dict | None = None) -> dict:
    res = get(search_url(key, word))
    if dump is not None:
        dump[f"search:{word}"] = res
    items = (res.get("channel") or {}).get("item") or []
    syn, ant, senses = set(), set(), 0
    for it in items:
        code = it.get("target_code") or (it.get("sense") or [{}])[0].get("target_code")
        if not code:
            continue
        time.sleep(sleep)
        view = get(view_url(key, str(code)))
        if dump is not None:
            dump[f"view:{word}:{code}"] = view
        senses += 1
        rel: list[tuple[str, str]] = []
        _walk_relations(view, rel)
        for t, w in rel:
            w = w.replace("-", "").replace("^", "").strip()
            if any(x in t for x in SYN_TYPES):
                syn.add(w)
            elif any(x in t for x in ANT_TYPES):
                ant.add(w)
    return {"synonyms": sorted(syn), "antonyms": sorted(ant), "senses": senses}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--stems", nargs="*", default=[], help="사전 표제어 형태로 적는다 (높이다, 무관하다, 가능성)")
    ap.add_argument("--from-constraints", help="counterfit_constraints.yaml 의 어간을 표제어로 바꿔(동사·형용사는 '다'를 붙여) 조회")
    ap.add_argument("--out", default=str(REPO / "scripts" / "opendict_relations.json"))
    ap.add_argument("--dump", help="원 응답을 이 JSON 파일에 저장 (필드 이름 확인용)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    words = list(a.stems)
    if a.from_constraints:
        cfg = yaml.safe_load(pathlib.Path(a.from_constraints).read_text(encoding="utf-8"))
        for g in cfg["synonyms"]:
            for s in g["stems"]:
                words.append(s if s[-1] in "성란지적명백실인증계개" else s + "다")
    if not words:
        sys.exit("조회할 표제어가 없다 (--stems 또는 --from-constraints).")
    key = env_key() or "KEY"
    if a.dry_run or key == "KEY":
        for w in words:
            print(search_url(key, w))
        if key == "KEY":
            print("OPENDICT_KEY 가 .env 에 없다. 위 URL 은 KEY 자리만 채우면 된다.", file=sys.stderr)
        return
    dump = {} if a.dump else None
    out = {}
    for w in words:
        out[w] = relations_for(key, w, dump=dump)
        print(w, out[w]["senses"], "senses;", len(out[w]["synonyms"]), "syn", len(out[w]["antonyms"]), "ant", flush=True)
    pathlib.Path(a.out).write_text(json.dumps({"source": "우리말샘 열린 API (CC BY-SA 2.0 KR)", "fetched": time.strftime("%Y-%m-%d"), "relations": out}, ensure_ascii=False, indent=1), encoding="utf-8")
    if dump is not None:
        pathlib.Path(a.dump).write_text(json.dumps(dump, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", a.out)


if __name__ == "__main__":
    main()
