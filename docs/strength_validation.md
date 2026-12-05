# 강도 표현 사전 검증 (짧은 양식, 2026-12-05)

4차 검증(`docs/lexicon_changes.md` §7.3, 문장당 4문항)을 실제로 돌리기 전에 줄인 양식이다.
RQ1이 쓰는 것만 묻는다.

| | |
| --- | --- |
| 검증 대상 | 사전이 문장에 준 강도(직접 인과 / 가능성 / 연관 / 무관 / 없음)가 사람이 읽은 것과 같은가 |
| 사람이 답하는 것 | ① 약과 부작용의 관계를 말하는가 (예 / 관계 서술 없음 / 대상 아님) ② 얼마나 강하게 |
| 묻지 않는 것 | 방향(증가·감소), 인용 여부. 보고하는 결과에 쓰이지 않는다 |
| 한 번의 판정으로 채점하는 자 | 한국어 사전 v3(기사 원문), 영어 사전(초록 원문·기사 번역문), 영어 사전 + 배수·비 규칙 |
| 판정 기준 | 사전에서 만들지 않고 Sumner 외(2014) 코딩 매뉴얼과 Yu 외(2019) 표 1에서 가져왔다. 팀이 정한 규칙은 [팀 결정]으로 표시 (노션 "판정 기준 · 강도 표현 사전 검증") |

## 표본

`scripts/make_strength_validation_sample.py` → `validation/sample_strength.json` (재배포하지 않음).

- 모집단: 분석에 쓰는 기사 58건의 제목·본문 문장, 초록 153편의 분석 문장 가운데 네 부작용 가운데 하나를 (좁은 또는 넓은 용어로) 말하는 문장.
- 층: 집단(제목 / 본문 / 초록) × {effect_measure, direct, possible, association, none, uncoded, broad_only}.
  집단 자신의 자(기사: 한국어 사전, 초록: 영어 사전)가 준 값으로 나눈다. `effect_measure`는 영어 사전에 단서가 없고
  "N배" 또는 HR·OR·RR이 있는 주장 문장이다.
- 층마다 최대 8문장, 시드 고정. 132문장(제목 20, 본문 56, 초록 56). 30 %는 코더 전원, 나머지는 3개 번호에 배분(한 사람 67–85문장).
- 층별 모집단 크기와 표본 크기를 문항에 싣는다. 채점에서 가중치로 쓴다.

## 사이트

`validation/site_template_strength.html` + `validation/build_site_strength.py [기준 문서 URL]` → `validation/index_strength.html` (재배포하지 않음).
연습 12문항(지어낸 문장), 판정, 결과(코더 간 α, 내 몫을 끝낸 뒤 사전 대 사람), CSV 내보내기.

## 채점

    python scripts/score_strength_validation.py validation_codes_strength.csv

→ `strength_validation.json` (숫자와 문항 id만).

- 코더 간 일치도: Krippendorff α (.800 이상 채택, .667–.800 잠정, 그 아래는 기준을 고쳐 다시).
- 기준값: 문장별 코더 다수의 답(동률은 제외하고 개수를 보고).
- 자별: 필터 정밀도·재현율, 사람 × 사전 5 × 5 표, 범주별 정밀도·재현율(층 가중, 층 안 부트스트랩 구간), 둘 다 강도를 준 문장의 일치율.
- `effect_measure_rule`: 규칙이 채우는 문장을 사람이 "연관"이라고 본 비율. 이 값으로 규칙을 민감도 분석에서 주 분석으로 옮길지 정한다.

## 배수·비 규칙 (선택 규칙, 기본값은 꺼짐)

`claims_en.code_sentence(..., effect_measure_rule=True)`: 강도 단서가 없는 주장 문장에 "N-fold / N times / twice" + 위험 명사, 또는
hazard / odds / risk ratio, HR·OR·RR + 숫자가 있으면 `association`. 근거: 위험비·오즈비는 역학에서 "measures of association"
(CDC, *Principles of Epidemiology* 3과 5절), Sumner 2단계 예시 "have higher/lower rates of". 단서가 이미 있는 문장은 바꾸지 않는다.
`analyze_rq_en.py`가 규칙을 켠 결과를 `sensitivity_effect_measure`로 함께 낸다.

## 외부 말뭉치 대조와 두 번째 자

`scripts/benchmark_yu2019.py --corpus <pubmed_causal_language_use.csv> [--bert bert-base-cased]` → `results/yu2019_benchmark.json`.
Yu 외(2019)의 사람 라벨 3,061문장(저장소에 넣지 않음)으로 영어 사전을 채점하고, 같은 말뭉치로 학습한 분류기(TF-IDF + 선형 SVM, 선택: BERT)를
영어 피벗의 주장 문장(초록과 기사 번역문 양쪽)에 적용한다. 분류기는 초록의 결론 문장으로 학습했으므로 번역된 기사 문장에는 영역 밖이다. 강건성 확인용이다.

## 탐색: Sumner 단위

`analyze_rq_en.py`의 `exploratory_sumner_unit`: 문서마다 가장 강한 서술 하나(기사 = 제목 + 본문 첫 두 문장, 논문 = 초록).
제목만으로는 단서가 거의 없다는 것을 본 뒤에 고른 단위이므로 탐색 결과로만 보고한다.
