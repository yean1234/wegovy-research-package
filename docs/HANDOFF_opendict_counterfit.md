# 인계: 우리말샘 유의어·반대말로 counter-fitting 제약 만들기 → 사전 확장 후보 다시 뽑기

작성 2026-12-03 (클라우드 세션 → 로컬 VS Code 세션). 브랜치 `claude/charming-knuth-31j2iv`.
이 문서는 로컬 Claude Code 에게 그대로 주는 작업 지시서다. 아래 "시작 프롬프트"를 붙여 넣으면 된다.

## 왜 로컬에서 하나

- 우리말샘 열린 API 키가 로컬 `.env`(`OPENDICT_KEY=...`)에만 있다. 클라우드 세션은 로컬 파일을 못 본다.
- 기사 본문(`scripts/raw_news/`)과 번역 초록(`scripts/abstract_translations.json`)도 로컬에만 있다(재배포 금지).
- `.env`, `scripts/raw_news/`, `scripts/opendict_dump.json`, 벡터 파일(`*.kv`, `*.vec`)은 **커밋하지 않는다**.

## 지금까지 된 것 (읽을 문서)

| 문서 | 내용 |
|---|---|
| `docs/lexicon_expansion_method.md` | 사전 확장 방법론(강의 W11–W13 근거), 6절에 counter-fitting 실험 결과와 역할 분담(찾기=원 벡터, 가르기=반의어 축/counter-fitting, 결정=사람) |
| `docs/lexicon_expansion/summary.md` | 제목 843개로 뽑은 후보표 (원 벡터) |
| `docs/lexicon_expansion/counterfit_report.md` | 손으로 만든 제약으로 돌린 counter-fitting 전후 비교 (실루엣 0.15→0.41) |
| `config/counterfit_constraints.yaml` | 제약 묶음. 출처 `lexicon`(사전 범주에서 손으로) / `project`(단정↔가능, 반의 관계 아님) |
| `scripts/fetch_opendict_constraints.py` | 우리말샘 API 조회 스크립트. **키 없이 작성해 응답 필드를 검증 못 했다** |
| `docs/lexicon_changes.md` 8절 | v4 준비 메모 |

## 할 일 (순서대로)

### 1. 환경

```bash
pip install -r requirements.txt
pip install gensim scipy kiwipiepy scikit-learn matplotlib
python -m pytest scripts/tests -q        # 127 passed, 2 xfailed 이어야 한다
```

벡터(약 900MB, 한 번만):

```bash
curl -sS https://dl.fbaipublicfiles.com/fasttext/vectors-crawl/cc.ko.300.vec.gz | zcat | head -n 400001 > cc.ko.300.top400k.vec
```

`.vec` 는 그대로 `--vectors` 에 줘도 된다(로딩 1분 남짓). `.kv` 로 바꾸는 명령은 `scripts/expand_lexicon.py` 머리말에 있다. 벡터 파일은 레포 루트에 두되 `.gitignore` 에 `*.vec`, `*.kv` 를 추가한다.

### 2. 우리말샘 응답 확인 (어간 두 개만)

```bash
python scripts/fetch_opendict_constraints.py --stems 높이다 무관하다 --dump scripts/opendict_dump.json --out scripts/opendict_relations.json
```

- 출력에 `syn`/`ant` 가 0 이 아니면 정상. 0 이면 `scripts/opendict_dump.json` 을 열어 관계 항목이 어떤 키(`relation_info`? `type`? `word`?)에 있는지 보고 `_walk_relations` / `SYN_TYPES` / `ANT_TYPES` 를 고친다. 우리말샘의 관계 유형 이름은 '비슷한말', '반대말' 이 기본이고 '높임말', '참고 어휘' 등은 제약에 넣지 않는다.
- 동음이의어 주의: '높이다'와 '높이(height)'가 따로 있다. `method=exact` 로 표제어만 받지만, 뜻풀이(`definition`)를 같이 저장해 사람이 고를 수 있게 하면 좋다.

### 3. 전체 조회

```bash
python scripts/fetch_opendict_constraints.py --from-constraints config/counterfit_constraints.yaml --out scripts/opendict_relations.json
```

API 호출 간격은 0.2초다. 표제어 50개 안팎이라 몇 분이면 끝난다. `scripts/opendict_relations.json` 은 커밋한다(CC BY-SA 2.0 KR, 출처 필드가 들어 있다).

### 4. 제약 파일에 반영 (사람이 보고)

`config/counterfit_constraints.yaml` 의 `synonyms` 묶음에 우리말샘 유의어를 더하고, `antonyms` 에 우리말샘 반대말로 확인된 쌍은 `source: opendict` 로 표시한다. 규칙:

- 강도 범주(direct/possible/association/none)와 무관한 뜻의 유의어(예: '높이다'의 '올리다'는 넣되, '관계'의 '사이'는 빼기)는 사람이 거른다. 넣고 뺀 이유를 파일 주석에 한 줄씩 남긴다.
- `held_out` 에는 제약에 안 넣은 단어를 남겨 둔다(전후 비교의 유일한 일반화 증거).
- 단정↔가능(`source: project`)은 우리말샘에 없을 것이다. 그대로 project 로 둔다.

### 5. counter-fitting 다시 돌리고 전후 비교

```bash
python scripts/counterfit_vectors.py --vectors cc.ko.300.top400k.vec --out cc.ko.300.cf.kv
```

```bash
python scripts/counterfit_vectors.py --vectors cc.ko.300.top400k.vec --out cc.ko.300.cf_noproj.kv --no-project-antonyms --report docs/lexicon_expansion/counterfit_report_noproject.md
```

보고서에서 볼 것: 3절 실루엣, **5절 held_out 축 부호**(이게 올라야 일반화가 된 것), 6절 이웃.

### 6. 후보표 두 벌 (본문·초록 포함)

```bash
python scripts/expand_lexicon.py --vectors cc.ko.300.top400k.vec --bodies scripts/raw_news --abstracts scripts/abstract_translations.json
```

```bash
python scripts/expand_lexicon.py --vectors cc.ko.300.cf.kv --bodies scripts/raw_news --abstracts scripts/abstract_translations.json --out docs/lexicon_expansion_cf
```

- 첫 번째(원 벡터)가 **찾기** 용, 두 번째(counter-fitting)가 **가르기** 참고용이다. `docs/lexicon_expansion/summary.md` 6절 "프로젝트 추가 항목 재점검"에서 본문·초록을 넣어도 0건인 항목은 빼는 쪽을 제안한다.
- 후보표의 예문에 기사 본문이 들어간다. 커밋 전에 `candidates.csv`/`candidates.json`/`summary.md` 의 `example` 이 140자 이내로 잘린 것만 있는지 확인한다(본문 전문 재배포 금지).

### 7. 기록

- `docs/lexicon_expansion_method.md` 6절 표에 "우리말샘 제약" 열을 더해 숫자를 적는다.
- `docs/lexicon_changes.md` 8절에 한 문단 추가.
- 사전(`config/lexicon_ko.yaml`)은 **사람이 후보를 읽고 정하기 전에는 바꾸지 않는다.**
- 커밋 메시지에 모델 이름을 넣지 않는다.

## 시작 프롬프트 (로컬 Claude Code 에 붙여 넣기)

```
docs/HANDOFF_opendict_counterfit.md 를 읽고 그 순서대로 진행해 줘. 먼저 1번(환경·테스트)과 2번(우리말샘 응답 확인, 어간 두 개)만 하고 결과를 보고해. 응답 필드가 짐작과 다르면 scripts/opendict_dump.json 을 보고 fetch_opendict_constraints.py 의 파서를 고친 뒤 다시 2번을 해. .env, scripts/raw_news/, opendict_dump.json, *.vec, *.kv 는 커밋하지 마.
```

2번이 정상이면 이어서:

```
3번부터 7번까지 진행해. 4번(제약 파일 반영)은 넣고 뺀 항목을 표로 먼저 보여 주고 내가 확인한 뒤에 파일을 바꿔. 6번 후보표는 example 길이를 확인하고 커밋해.
```
