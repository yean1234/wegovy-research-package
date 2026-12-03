#!/usr/bin/env python3
"""우리말샘(국립국어원) 열린 API 에서 유의어·반대말을 받아 counter-fitting 제약 후보를 만든다.

상태: 2026-12-04 실제 응답으로 확인했다(높이다, 무관하다). view 응답은 channel.item.senseInfo.relation_info[]
에 {type, word, link} 가 있고 type 은 '비슷한말'·'반대말'·'방언'·'참고 어휘' 등이다. word 에는 붙임표와 동형어 번호가
붙어 온다('낮-추다001'). 필드가 바뀌면 --dump 로 원 응답을 저장해 보고 _walk_relations / _sense_info 를 고친다.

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
import re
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
        if k.strip() in ("OPENDICT_KEY", "URIMALSAEM_API_KEY"):  # 두 이름 모두 받는다 (.env.example 참고)
            return v.strip().strip("\"'")
    return None


def _get(url: str, timeout: int = 30):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "wegovy-research-package"}), timeout=timeout) as r:
        return json.load(r)


def search_url(key: str, word: str) -> str:
    return SEARCH + "?" + urllib.parse.urlencode({"key": key, "q": word, "req_type": "json", "advanced": "y", "method": "exact", "num": 100})  # num 은 10~100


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


def norm_word(w: str) -> str:
    """'낮-추다001' → '낮추다'. 우리말샘 표제어의 붙임표·띄어쓰기 표시(^)와 동형어 번호(뒤 3자리)를 지운다."""
    return re.sub(r"\d{3}$", "", w.replace("-", "").replace("^", "").strip())


def _sense_info(view) -> dict:
    item = ((view or {}).get("channel") or {}).get("item") or {}
    if isinstance(item, list):
        item = item[0] if item else {}
    s = item.get("senseInfo") or item.get("sense_info") or {}
    w = item.get("wordInfo") or item.get("word_info") or {}
    return {"word": w.get("word", ""), "pos": s.get("pos", ""), "definition": s.get("definition", "")}


def relations_for(key: str, word: str, get=_get, sleep: float = 0.2, dump: dict | None = None) -> dict:
    """뜻(target_code)마다 비슷한말·반대말을 따로 남긴다. 동음이의어('무관하다' 無關/無官/無間)가 섞이므로
    synonyms/antonyms 합집합은 참고용이고, 제약에 옮길 때는 sense_relations 의 definition 을 보고 고른다."""
    res = get(search_url(key, word))
    if dump is not None:
        dump[f"search:{word}"] = res
    items = (res.get("channel") or {}).get("item") or []
    self_word = norm_word(word)
    syn, ant, detail = set(), set(), []
    for it in items:
        code = it.get("target_code") or (it.get("sense") or [{}])[0].get("target_code")
        if not code:
            continue
        time.sleep(sleep)
        view = get(view_url(key, str(code)))
        if dump is not None:
            dump[f"view:{word}:{code}"] = view
        rel: list[tuple[str, str]] = []
        _walk_relations(view, rel)
        s_syn, s_ant = set(), set()
        for t, w in rel:
            w = norm_word(w)
            if not w or w == self_word:  # 같은 표제어의 다른 동형어를 가리키는 항목은 버린다
                continue
            if any(x in t for x in SYN_TYPES):
                s_syn.add(w)
            elif any(x in t for x in ANT_TYPES):
                s_ant.add(w)
        syn |= s_syn
        ant |= s_ant
        detail.append({"target_code": str(code), **_sense_info(view), "synonyms": sorted(s_syn), "antonyms": sorted(s_ant)})
    return {"synonyms": sorted(syn), "antonyms": sorted(ant), "senses": len(detail), "sense_relations": detail}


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
            print("OPENDICT_KEY (또는 URIMALSAEM_API_KEY) 가 .env 에 없다. 위 URL 은 KEY 자리만 채우면 된다.", file=sys.stderr)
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
