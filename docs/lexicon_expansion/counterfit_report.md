# counter-fitting 전후 비교 (2026-12-03)

Mrkšić et al. 2016 의 세 항(반의어 밀기 · 유의어 당기기 · 원 이웃 보존)을 `config/counterfit_constraints.yaml` 의 제약으로 돌린 결과다. 제약 쌍은 사전 범주에서 손으로 만들었고(출처 lexicon/project), 우리말샘 유의어·반대말로 바꿔 넣을 수 있다.

## 1. 실행 정보

- 벡터 `cc.ko.300.top400k.kv` → `cc.ko.300.cf.kv`; epochs 30, lr 0.2, δ 1.0, γ 0.3, 부분 어휘 30,534
- 유의어 쌍 31,625, 반의어 쌍 30,520 (토큰 691), 보존 이웃 쌍 44,998
- 프로젝트 반의 쌍(단정↔가능) 포함: True

## 2. 제약에 쓴 쌍의 평균 코사인

| | 전 | 후 |
|---|---|---|
| 반의어 쌍 (목표 ≤ 0) | 0.183 | -0.398 |
| 유의어 쌍 (목표 → 1) | 0.265 | 0.830 |

## 3. 씨앗 실루엣 (expand_lexicon 의 네 강도 범주, 코사인)

| 전 | 후 |
|---|---|
| 0.15 | 0.41 |

## 4. 어간 쌍 코사인 (반의 묶음 사이)

| 쌍 | 축 | 전 | 후 |
|---|---|---|---|
| 높이 ↔ 낮추 | increase − decrease | 0.68 | -0.42 |
| 높이 ↔ 줄이 | increase − decrease | 0.50 | -0.44 |
| 높이 ↔ 감소시키 | increase − decrease | 0.41 | -0.46 |
| 높이 ↔ 감소 | increase − decrease | 0.39 | -0.45 |
| 높이 ↔ 저하 | increase − decrease | 0.44 | -0.40 |
| 높이 ↔ 억제 | increase − decrease | 0.39 | -0.43 |
| 늘리 ↔ 낮추 | increase − decrease | 0.68 | -0.44 |
| 늘리 ↔ 줄이 | increase − decrease | 0.84 | -0.44 |
| 늘리 ↔ 감소시키 | increase − decrease | 0.56 | -0.48 |
| 늘리 ↔ 감소 | increase − decrease | 0.56 | -0.47 |
| 늘리 ↔ 저하 | increase − decrease | 0.40 | -0.43 |
| 늘리 ↔ 억제 | increase − decrease | 0.53 | -0.45 |
| 증가시키 ↔ 낮추 | increase − decrease | 0.62 | -0.42 |
| 증가시키 ↔ 줄이 | increase − decrease | 0.66 | -0.43 |
| 증가시키 ↔ 감소시키 | increase − decrease | 0.79 | -0.44 |
| 증가시키 ↔ 감소 | increase − decrease | 0.69 | -0.44 |
| 증가시키 ↔ 저하 | increase − decrease | 0.58 | -0.40 |
| 증가시키 ↔ 억제 | increase − decrease | 0.63 | -0.42 |
| 증가 ↔ 낮추 | increase − decrease | 0.44 | -0.48 |
| 증가 ↔ 줄이 | increase − decrease | 0.50 | -0.49 |
| 증가 ↔ 감소시키 | increase − decrease | 0.53 | -0.51 |
| 증가 ↔ 감소 | increase − decrease | 0.84 | -0.48 |
| 증가 ↔ 저하 | increase − decrease | 0.57 | -0.45 |
| 증가 ↔ 억제 | increase − decrease | 0.50 | -0.47 |
| 상승 ↔ 낮추 | increase − decrease | 0.50 | -0.45 |
| 상승 ↔ 줄이 | increase − decrease | 0.32 | -0.47 |
| 상승 ↔ 감소시키 | increase − decrease | 0.35 | -0.49 |
| 상승 ↔ 감소 | increase − decrease | 0.57 | -0.47 |
| 상승 ↔ 저하 | increase − decrease | 0.56 | -0.42 |
| 상승 ↔ 억제 | increase − decrease | 0.43 | -0.45 |
| 증대 ↔ 낮추 | increase − decrease | 0.50 | -0.43 |
| 증대 ↔ 줄이 | increase − decrease | 0.52 | -0.44 |
| 증대 ↔ 감소시키 | increase − decrease | 0.58 | -0.46 |
| 증대 ↔ 감소 | increase − decrease | 0.71 | -0.44 |
| 증대 ↔ 저하 | increase − decrease | 0.65 | -0.39 |
| 증대 ↔ 억제 | increase − decrease | 0.60 | -0.42 |
| 연관 ↔ 무관 | related − unrelated | 0.62 | -0.50 |
| 연관 ↔ 상관없 | related − unrelated | 0.37 | -0.49 |
| 연관 ↔ 관계없 | related − unrelated | 0.51 | -0.48 |
| 연관 ↔ 관련없 | related − unrelated | 0.46 | -0.41 |
| 연관 ↔ 별개 | related − unrelated | 0.55 | -0.48 |
| 관련 ↔ 무관 | related − unrelated | 0.61 | -0.48 |
| 관련 ↔ 상관없 | related − unrelated | 0.34 | -0.47 |
| 관련 ↔ 관계없 | related − unrelated | 0.54 | -0.46 |
| 관련 ↔ 관련없 | related − unrelated | 0.51 | -0.38 |
| 관련 ↔ 별개 | related − unrelated | 0.51 | -0.46 |
| 상관관계 ↔ 무관 | related − unrelated | 0.37 | -0.46 |
| 상관관계 ↔ 상관없 | related − unrelated | 0.20 | -0.45 |
| 상관관계 ↔ 관계없 | related − unrelated | 0.31 | -0.45 |
| 상관관계 ↔ 관련없 | related − unrelated | 0.18 | -0.40 |
| 상관관계 ↔ 별개 | related − unrelated | 0.26 | -0.45 |
| 연결 ↔ 무관 | related − unrelated | 0.30 | -0.48 |
| 연결 ↔ 상관없 | related − unrelated | 0.24 | -0.46 |
| 연결 ↔ 관계없 | related − unrelated | 0.33 | -0.46 |
| 연결 ↔ 관련없 | related − unrelated | 0.28 | -0.40 |
| 연결 ↔ 별개 | related − unrelated | 0.29 | -0.45 |
| 관계있 ↔ 무관 | related − unrelated | 0.42 | -0.45 |
| 관계있 ↔ 상관없 | related − unrelated | 0.25 | -0.44 |
| 관계있 ↔ 관계없 | related − unrelated | 0.36 | -0.44 |
| 관계있 ↔ 관련없 | related − unrelated | 0.34 | -0.36 |
| 관계있 ↔ 별개 | related − unrelated | 0.30 | -0.44 |
| 불분명 ↔ 입증 | hedge − booster | 0.34 | -0.49 |
| 불분명 ↔ 증명 | hedge − booster | 0.30 | -0.50 |
| 불분명 ↔ 확실 | hedge − booster | 0.62 | -0.51 |
| 불분명 ↔ 명백 | hedge − booster | 0.51 | -0.50 |
| 불분명 ↔ 분명 | hedge − booster | 0.62 | -0.48 |
| 불분명 ↔ 확인 | hedge − booster | 0.37 | -0.49 |
| 불확실 ↔ 입증 | hedge − booster | 0.33 | -0.46 |
| 불확실 ↔ 증명 | hedge − booster | 0.29 | -0.47 |
| 불확실 ↔ 확실 | hedge − booster | 0.61 | -0.48 |
| 불확실 ↔ 명백 | hedge − booster | 0.49 | -0.46 |
| 불확실 ↔ 분명 | hedge − booster | 0.54 | -0.45 |
| 불확실 ↔ 확인 | hedge − booster | 0.33 | -0.46 |
| 논란 ↔ 입증 | hedge − booster | 0.24 | -0.44 |
| 논란 ↔ 증명 | hedge − booster | 0.18 | -0.45 |
| 논란 ↔ 확실 | hedge − booster | 0.17 | -0.48 |
| 논란 ↔ 명백 | hedge − booster | 0.25 | -0.46 |
| 논란 ↔ 분명 | hedge − booster | 0.22 | -0.45 |
| 논란 ↔ 확인 | hedge − booster | 0.21 | -0.44 |
| 여지 ↔ 입증 | hedge − booster | 0.34 | -0.45 |
| 여지 ↔ 증명 | hedge − booster | 0.31 | -0.46 |
| 여지 ↔ 확실 | hedge − booster | 0.35 | -0.48 |
| 여지 ↔ 명백 | hedge − booster | 0.40 | -0.46 |
| 여지 ↔ 분명 | hedge − booster | 0.41 | -0.44 |
| 여지 ↔ 확인 | hedge − booster | 0.22 | -0.45 |
| 회의적 ↔ 입증 | hedge − booster | 0.28 | -0.47 |
| 회의적 ↔ 증명 | hedge − booster | 0.27 | -0.48 |
| 회의적 ↔ 확실 | hedge − booster | 0.36 | -0.50 |
| 회의적 ↔ 명백 | hedge − booster | 0.32 | -0.48 |
| 회의적 ↔ 분명 | hedge − booster | 0.38 | -0.47 |
| 회의적 ↔ 확인 | hedge − booster | 0.18 | -0.47 |
| 모호 ↔ 입증 | hedge − booster | 0.31 | -0.49 |
| 모호 ↔ 증명 | hedge − booster | 0.29 | -0.49 |
| 모호 ↔ 확실 | hedge − booster | 0.46 | -0.52 |
| 모호 ↔ 명백 | hedge − booster | 0.54 | -0.49 |
| 모호 ↔ 분명 | hedge − booster | 0.55 | -0.48 |
| 모호 ↔ 확인 | hedge − booster | 0.27 | -0.49 |
| 유발 ↔ 가능성 | cause − possible | 0.33 | -0.44 |
| 유발 ↔ 우려 | cause − possible | 0.51 | -0.47 |
| 유발 ↔ 의심 | cause − possible | 0.41 | -0.47 |
| 유발 ↔ 의혹 | cause − possible | 0.26 | -0.46 |
| 유발 ↔ 추정 | cause − possible | 0.31 | -0.47 |
| 유발 ↔ 추측 | cause − possible | 0.31 | -0.47 |
| 초래 ↔ 가능성 | cause − possible | 0.31 | -0.45 |
| 초래 ↔ 우려 | cause − possible | 0.55 | -0.47 |
| 초래 ↔ 의심 | cause − possible | 0.34 | -0.48 |
| 초래 ↔ 의혹 | cause − possible | 0.21 | -0.47 |
| 초래 ↔ 추정 | cause − possible | 0.28 | -0.47 |
| 초래 ↔ 추측 | cause − possible | 0.30 | -0.47 |
| 야기 ↔ 가능성 | cause − possible | 0.36 | -0.44 |
| 야기 ↔ 우려 | cause − possible | 0.59 | -0.46 |
| 야기 ↔ 의심 | cause − possible | 0.36 | -0.47 |
| 야기 ↔ 의혹 | cause − possible | 0.31 | -0.46 |
| 야기 ↔ 추정 | cause − possible | 0.32 | -0.47 |
| 야기 ↔ 추측 | cause − possible | 0.35 | -0.46 |
| 일으키 ↔ 가능성 | cause − possible | 0.27 | -0.45 |
| 일으키 ↔ 우려 | cause − possible | 0.39 | -0.48 |
| 일으키 ↔ 의심 | cause − possible | 0.36 | -0.48 |
| 일으키 ↔ 의혹 | cause − possible | 0.23 | -0.47 |
| 일으키 ↔ 추정 | cause − possible | 0.20 | -0.48 |
| 일으키 ↔ 추측 | cause − possible | 0.24 | -0.48 |
| 촉발 ↔ 가능성 | cause − possible | 0.34 | -0.44 |
| 촉발 ↔ 우려 | cause − possible | 0.52 | -0.46 |
| 촉발 ↔ 의심 | cause − possible | 0.36 | -0.47 |
| 촉발 ↔ 의혹 | cause − possible | 0.38 | -0.44 |
| 촉발 ↔ 추정 | cause − possible | 0.30 | -0.46 |
| 촉발 ↔ 추측 | cause − possible | 0.36 | -0.46 |
| 불러일으키 ↔ 가능성 | cause − possible | 0.29 | -0.43 |
| 불러일으키 ↔ 우려 | cause − possible | 0.43 | -0.45 |
| 불러일으키 ↔ 의심 | cause − possible | 0.33 | -0.46 |
| 불러일으키 ↔ 의혹 | cause − possible | 0.26 | -0.45 |
| 불러일으키 ↔ 추정 | cause − possible | 0.18 | -0.46 |
| 불러일으키 ↔ 추측 | cause − possible | 0.24 | -0.46 |

## 5. 제약에 넣지 않은 시험 어간: 축 투영 부호 (held_out)

축 = 묶음 a 중심 − 묶음 b 중심. '+'면 a 쪽. 제약을 만들 때 쓰지 않은 단어이므로 일반화를 본다.

| 축 | 출처 | 전 (맞춘 수) | 후 (맞춘 수) | 어간별 (후) |
|---|---|---|---|---|
| increase − decrease | lexicon | 4/7 | 4/7 | 악화 -0.13 ✗, 가중 -0.11 ✗, 높아지 +0.18, 하락 +0.15 ✗, 경감 -0.30, 완화 -0.25, 예방 -0.27 |
| related − unrelated | lexicon | 4/4 | 4/4 | 밀접 +0.35, 연계 +0.28, 무방하 -0.31, 상관없이 -0.81 |
| hedge − booster | lexicon | 6/6 | 6/6 | 미지수 +0.02, 불투명 +0.17, 의문 +0.21, 자명 -0.18, 틀림없 -0.30, 확정 -0.10 |
| cause − possible | project | 6/6 | 5/6 | 주범 +0.16, 원흉 +0.10, 개연성 -0.28, 염려 -0.04, 잠재적 +0.06 ✗, 시사 -0.05 |

## 6. 씨앗의 최근접 이웃 (어간으로 접음, 자기 활용형 제외)

| 씨앗 | 전 | 후 |
|---|---|---|
| 유발 | 초래 야기 일으키 | 야기 초래 일으키 불러일으키 |
| 높이 | 낮추 높혀 | 증가 증대 늘리 상승 |
| 낮추 | 높이 상승 | 감소 줄이 억제 저하 |
| 관련 | 연관 관계 무관 사안 더불 관계없 연계 밀접히 | 연관 연결 관계있 |
| 무관 | 관련 정치 상관 상관없 상관없이 달리 관계없 별개 | 상관없 상관없이 관계없이 관계없 별개 |
| 가능성 | 확률 여지 희박하 위험성 희박 점치 현실화 개연성 | 우려 추측 의혹 추정 |
| 확실 | 분명 불확실 확신 나오 자명 | 분명 증명 입증 확인 |

## 7. 읽는 법

- 2·4절은 제약에 직접 쓴 쌍이므로 내려가는 것이 당연하다. **증거는 3절(실루엣)과 5절(시험 어간)** 이다.
- 6절에서 '높이'의 이웃에 '낮추·감소'가 남아 있으면 제약이 활용형을 다 덮지 못한 것이다 (`max_forms` 를 늘리거나 묶음에 어간을 더한다).
- 단정↔가능 쌍은 국어사전의 반의 관계가 아니다(출처 project). 이 쌍을 빼고(`include_project_antonyms: false`) 돌린 결과도 함께 보고하는 것이 안전하다.
