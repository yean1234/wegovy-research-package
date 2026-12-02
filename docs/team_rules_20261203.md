# 팀 추가 판정 규칙 (2026-12-03)

3차 검증에서 코더끼리 판정이 갈린 논문·기사를 맞추다가 정한 규칙 세 가지다. 판정 기준 v3(노션 '판정 기준 v3', 2026-11-24)에 덧붙인다. 사람이 판정할 때도, 코드가 판정할 때도 같은 규칙을 쓴다.

| 번호 | 원래 메모 (팀 채팅) | 다듬은 규칙 | 코드 위치 |
|---|---|---|---|
| T1 | 위마비를 유발하는 원인인 '위장 운동'에 대해 분석한 건 위마비 부작용 묶음으로 넣지 않겠다 | 위 배출 속도, 위장 운동, 위 내용물 잔류만 측정한 연구는 위마비 묶음에 넣지 않는다. 이 셋은 위마비의 기전이거나 대리 측정치다. 그런 연구를 전한 기사도 넣지 않는다. 위마비(gastroparesis)라는 진단이나 사건을 결과로 보고해야 들어간다. | 논문: `collect_papers_full.motility_only()`, `build_corpus.py`(사람 판정 뒤 조정 규칙). 기사: `label_articles.py` 묶음 적합성 |
| T2 | 규제기관 보도(예: 식약처)는 논문 보도가 아님 | 규제기관이 행위 주체인 기사는 연구 보도가 아니다. 경고, 허가사항 변경, 검토 착수, 성명 발표 등이 이에 해당한다. 규제기관이 근거로 연구를 인용해도 마찬가지다(v3 B-2). 예외는 두 가지다. (가) 제목 자체가 특정 연구(학술지, 연구팀, 논문)를 내세우는 경우. (나) 'FDA 이상사례 보고 자료(FAERS)를 분석한 연구'처럼 규제기관 자료가 데이터 출처일 뿐인 경우. | `label_articles.py`: `AGENCY_ACTION`, `AGENCY_DATA`, `agency_action()` |
| T3 | 특정 수치가 나오면 '연구에 따르면'이라고 적혀도 특정 연구의 수치를 가져온 것이므로 논문을 보도한 기사라 할 수 있음 | 제목과 리드(파란 상자) 안에 '연구에 따르면', '연구 결과', '최근 연구' 같은 일반 표현이 있을 때 판정 방법: 같은 상자 안에 그 연구의 수치가 있으면 특정 연구로 보고 1단계 "예"를 준다. 수치는 위험 N배, N%, 위험비·오즈비·HR·OR·RR, 'N명을 대상으로/N명 중'이다. 수치가 없으면 특정되지 않은 언급으로 보고 "아니오"를 준다. 다만 '~다는 연구 결과가 나왔다/발표됐다'처럼 새 연구 발표 자체를 전하는 문장은 수치가 없어도 "예"다. 시장·처방·매출 수치(처방 40만 건, 매출 30%)는 연구 수치가 아니다. | `label_articles.py`: `SPECIFIC_CUE`, `ANNOUNCE`, `GENERIC_CUE`, `STUDY_FIGURE`, `research_cue()` |

**적용 순서**: T2 → T3. 규제기관 기사는 수치가 있어도 연구 보도가 아니다.

## 사람 판정과의 관계

- 논문: 3차 판정의 다수결을 먼저 쓴다. 동점이면 컴퓨터 규칙을 쓴다. T1은 다수결 뒤에도 적용하는 조정 규칙이다. 그래서 사람이 "예"라고 했어도 위장 운동만 잰 논문은 위마비 묶음에서 빠진다. 이번 실행에서 이 규칙으로 빠진 논문은 4편이다(`results/corpus_manifest.json`의 `team_rule_T1_motility`).
- 기사(3차 파일럿 30건): 코더 2명이 같은 답을 준 항목만 사람 판정으로 쓴다. 답이 갈린 항목은 T1–T3가 들어간 컴퓨터 규칙으로 정한다.

## 규칙을 넣기 전과 후 (기사 2,693건, 컴퓨터 판정)

- 연구 보도 판정이 바뀐 기사는 28건이다. 예 → 아니오 22건(T3 21건, T2 1건), 아니오 → 예 6건(T3)이다.
  - 예 → 아니오로 바뀐 기사 대부분은 연구 보도가 아니었다. 기업 과제 선정, 학술대회·심포지엄 안내, 연말 결산, 칼럼처럼 '연구' 단어만 있던 기사다.
- 3차 파일럿에서 두 코더가 같은 답을 준 29건과의 일치: 규칙 전 23건, 규칙 후 24건.
- 남은 불일치 5건:
  - 사람 판정끼리 어긋난 1건: 같은 Cureus 사망 증례를 전한 기사 두 건을 한쪽은 "예", 한쪽은 "아니오"로 판정했다. 기준 v3의 B-3에 따르면 둘 다 "예"다.
  - 본문 추출이 깨진 1건.
  - 기업 기사 1건, 칼럼 1건, 상륙 기사 1건.
- 함께 고친 버그: 언론사 이름 '시사저널'의 '저널'이 학술지 단서로 잡히던 문제. 제목 끝의 ' - 언론사'를 떼고 판정한다.

## 논문 (T1)

규칙이 위마비 묶음에서 뺀 논문(컴퓨터 판정 기준):

| PMID | 제목(앞부분) | 이유 |
|---|---|---|
| 42989430 | Similar Tolerance of GLP-1 Agonist Therapy in Patients With Delayed and Normal Gastric Emptying | 위 배출 지연 여부로 나눈 내약성 비교 |
| 41650160 | 18F-FDG PET/CT Five Days Post First Administration of Semaglutide | 영상의 위 잔류 소견("suggestive of gastroparesis") |
| 40761333 | Impact of GLP-1 RA on Whole-Gut GI Motility Using Wireless Motility Capsule | 위장관 통과 시간 측정 |
| 40342457 | GLP-1 RA in Diabetes and Obesity: A Case Report and Review of Bowel Obstruction Risks | 장폐색 증례. 위마비는 기전 설명 |
| 38126547 | Risk of pulmonary aspiration during semaglutide use and anesthesia in a fasting patient | 금식 중 위 내용물 잔류 |
| 36198436 | Frequency of GLP-1 RA use in diabetic patients diagnosed with delayed gastric emptying | 위 배출 지연 진단 환자의 약물 사용 빈도 |

제목에 gastroparesis가 있는 논문은 T1 대상이 아니다(41054677, 42594084 등).
