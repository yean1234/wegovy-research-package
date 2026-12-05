# 한국어 기사를 영어로 옮겨 "영어 자 하나"로 재는 방법 (English pivot, 2026-12-05)

교수님 피드백(2안): 원본 영어 사전의 출처 논문이 믿을 만하면, 영어 초록은 영어 사전으로 재고 한국어 기사 쪽을 맞춘다.
이 문서는 그중 **"기사를 영어로 번역해서 같은 영어 사전으로 재는"** 경로의 절차와 근거다.
(사전을 한국어로 옮기는 경로는 `config/lexicon_ko.yaml` v3 + `scripts/analyze_rq.py` 이다.)

| 집단 | 언어 | 자 |
|---|---|---|
| 논문 초록 | 영어 원문 그대로 | `scripts/certainty_lexicon_en.json` (Sumner 2014) + 영어 조건 사전 |
| 기사 본문·제목 | 한국어 → **영어 번역** | 같은 영어 사전 |

## 1. 번역 절차 (`scripts/translate_articles.py`)

| 단계 | 하는 일 | 왜 | 근거 |
|---|---|---|---|
| ① 단위 맞추기 | 본문은 `claims.split_sentences`로 문장 분리, 제목은 1단위. 문장 단위로 번역 | 한국어 분석과 같은 단위라야 "원문 라벨 vs 번역 라벨"을 문장끼리 비교할 수 있다 | – |
| ② 용어 고정 | 약 이름(위고비·세마글루타이드·오젬픽…)과 네 묶음 진단명(췌장염·위마비·NAION)을 **번역 전에** 영어 표기로 바꿔 넣는다 (`TERMS`) | 주장 문장 필터가 읽는 단어다. 고정하지 않으면 NLLB-200 600M이 '위고비'를 hypoglycemia·whiplash로, '위마비'를 hemorrhoids로 옮겼다(2026-12-05 시험) | 용어 제약 번역: Dinu et al. 2019. 단, 그 논문은 모델을 그렇게 **학습**시킨다. 여기서는 학습 없이 원문에 목표어를 끼워 넣기만 한다 |
| ③ 후보 여러 개 | MADLAD-400 3B의 빔 후보 4개 + NLLB-200 distilled 1.3B의 빔 후보 2개 | 모델의 1순위 번역이 뜻을 가장 잘 보존한 번역이라는 보장이 없다 | N-best 재순위화: Fernandes et al. 2022; Freitag et al. 2022 |
| ④ 뜻이 가장 가까운 후보 고르기 | 각 후보와 **한국어 원문**의 LaBSE 문장 임베딩 코사인을 재고, 가장 높은 후보를 채택 (정답 번역 없이 고르는 방식) | 사람이 만든 정답 번역이 없으므로 원문과의 의미 유사도로 고른다 | LaBSE: Feng et al. 2022. 품질 추정 점수로 후보를 고르는 방식: Fernandes et al. 2022. 감정처럼 "보존하려는 속성"을 기준으로 후보를 고르면 그 속성이 더 잘 남는다: Troiano et al. 2020 |
| ⑤ 전부 저장 | 후보 6개, 점수, 채택본, 기준선(MADLAD 1순위)을 모두 저장 | 채택 규칙을 바꿔도 다시 번역하지 않고 비교할 수 있다 | – |

**일부러 하지 않은 것.** 후보를 고를 때 한국어 사전 라벨(단정/가능성/연관)을 보지 않는다.
라벨이 같은 후보를 골라 버리면 3절의 "라벨이 보존됐나" 확인이 순환 논증이 되기 때문이다.
Troiano et al. (2020)식의 속성 기반 선택은 그래서 채택하지 않고, 속성과 무관한 의미 유사도(LaBSE)만 썼다.

**모델 선택 근거.** 공개 가중치, 상업 API 불필요, 한국어→영어 공개 벤치마크 값이 있는 것만 후보로 봤다.

| 모델 | 라이선스 | FLORES-200 kor→eng | 비고 |
|---|---|---|---|
| `google/madlad400-3b-mt` | Apache-2.0 | BLEU 30.8 / chrF 58.6 (Kudugunta et al. 2023, 표 17) | 주 후보. 제목 같은 짧은 조각도 문장으로 옮김 |
| `facebook/nllb-200-distilled-1.3B` | CC-BY-NC-4.0 | chrF++ 55.0 (NLLB Team 2022) | 보조 후보. 비상업 연구용 |
| `facebook/nllb-200-distilled-600M` | CC-BY-NC-4.0 | chrF++ 52.5 | 시험에서 고유명사 오역이 많아 제외 |
| `Helsinki-NLP/opus-mt-tc-big-ko-en` | CC-BY-4.0 | BLEU 27.7 / chrF 56.6 (모델 카드) | 쓰지 않음 |

CPU에서 돌리려고 CTranslate2 int8로 변환했다(4코어에서 6후보 기준 분당 약 20~30단위).

## 2. 선행 연구에서 가져온 것과 가져오지 못한 것

- **기계번역 후 사전·분류기를 써도 되는가**: 여러 언어 문서를 영어로 기계번역해 하나의 모델로 분석해도 결과가 사람 번역과 크게 다르지 않다는 보고가 있다 (Lucas et al. 2015; de Vries et al. 2018; Windsor et al. 2019). 공개 번역 모델과 상용 번역기를 비교해도 분류 성능 차이가 작았다 (Licht et al. 2026, F1 0.009 차이; 단 한국어·일본어·중국어는 포함되지 않음).
- **번역이 뜻의 어느 부분을 흔드는가**: 양태·부정은 번역에서 잘 깨지는 요소로 따로 연구돼 왔다 (Baker et al. 2012; Hossain et al. 2020; Tang et al. 2021). 자동 품질 지표(COMET)는 숫자·고유명사 오류에 둔감하다는 지적이 있다 (Amrhein & Sennrich 2022). → 그래서 ②에서 고유명사를 고정했고, ④에서 COMET 대신 원문-번역 의미 유사도를 썼다.
- **역번역(왕복 번역)으로 품질을 볼 수 있는가**: 표면 일치(BLEU)로는 안 되지만 의미 임베딩으로 비교하면 품질 신호가 된다 (Moon et al. 2020; Zhuo et al. 2023). → 3절의 왕복 확인에 썼다.
- **찾지 못한 것**: 한국어 뉴스를 영어로 번역해 인과 강도·완화 표현 사전을 적용하고 사람 코딩으로 검증한 연구, 한국어 어미('~ㄹ 수 있다', '~로 나타났다')의 양태가 영어 번역에서 어떻게 바뀌는지 잰 연구는 찾지 못했다. 따라서 3절의 보존 확인은 선행 연구 값을 빌려 올 수 없고 이 프로젝트에서 직접 잰 값이다.

## 3. 뜻이 보존됐는지 확인 (`scripts/analyze_rq_en.py`의 `preservation`, `scripts/roundtrip_check.py`)

두 비교를 한다.

1. **원문(한국어 사전 v3) vs 번역문(영어 사전)**: 같은 문장에 두 자가 같은 라벨을 주는가. 불일치에는 (a) 번역이 바꾼 것과 (b) 두 사전이 원래 다르게 세는 것이 섞여 있다.
2. **원문(한국어 사전) vs 왕복 번역문(한국어 사전)**: 번역문을 다시 한국어로 옮겨(MADLAD, `<2ko>`) 같은 한국어 사전으로 잰다. 사전이 같으므로 남는 차이는 번역 두 번이 만든 것이다. 분석에 쓰는 번역은 한 번이므로 이 값은 번역 영향의 **상한**이다.

1번이 낮고 2번이 높으면 "번역은 뜻을 지켰고, 차이는 사전에서 온다"로 읽는다.

### 결과 (2026-12-05 실행, 기사 58건 · 제목 58 + 본문 문장 917 = 975단위)

| 확인 | 값 | 읽는 법 |
|---|---|---|
| 원문-번역문 LaBSE 유사도 | 본문 중앙값 .89 (하위 10% .83), 제목 중앙값 .82 (하위 10% .71) | 제목이 본문보다 낮다 |
| 주장 문장 필터(좁음) 일치 | 975단위 중 974 (κ = .997) | 용어 고정 덕분에 "어느 문장이 주장 문장인가"는 거의 그대로 |
| 주장 문장 필터(넓음) 일치 | 본문 κ = .95, **제목 κ = .58** | 제목에서는 '비만약', '실명' 같은 일반어가 번역에서 자주 깨진다 |
| ① 강도 라벨: 한국어 사전(원문) vs 영어 사전(번역문) | 199문장 중 102 (51%), κ = .30 | 번역 영향 + 사전 차이 |
| ② 강도 라벨: 한국어 사전(원문) vs 한국어 사전(왕복 번역문) | 190문장 중 152 (80%), κ = .72 | 번역 두 번의 영향만 (상한) |
| ②에서 방향 | 더 세짐 6 / 더 약해짐 7 | 한쪽으로 쏠리지 않음 |
| 기준선(MADLAD 1순위)으로 ①을 다시 재면 | 197문장 중 107 (54%), κ = .35 | LaBSE로 고른 번역이 라벨 일치를 **높이지 않았다** |

- **해석**: ①과 ②의 차이(51% → 80%)가 크다. 불일치의 대부분은 번역이 아니라 **두 사전이 다르게 세는 것**에서 온다.
- **LaBSE 선택의 효과**: 975단위 중 846단위에서 1순위와 다른 후보가 뽑혔지만, 강도 라벨 일치는 1순위(54%)보다 조금 낮았다(51%). 문장 전체 유사도는 양태 차이에 둔감하다는 6절의 한계와 맞는 결과다. 주 분석은 미리 정한 대로 LaBSE 선택본을 쓰고, 1순위 번역으로 다시 잰 값을 민감도 분석으로 함께 적는다(`sensitivity_first_beam`). 두 경우 결론은 같았다.
- **제목 번역은 약하다**: 제목 58개를 읽어 보니 약 12개에 뜻이 바뀐 오류가 있었다(예: '실명 유발 안질환' → *dementia-induced eye disease*, '美 연구진 "추가 연구 필요"' → *American researcher dies*). 한 사람이 눈으로 본 값이고 정식 검증은 아니다. 주어·조사가 생략된 제목체는 문장 단위 번역기가 잘 옮기지 못한다.
- **두 사전이 다르게 센 대표 사례** (영어 사전은 결과를 보고 고치지 않았다. 보완 후보로만 적는다):

| 한국어 원문 표현 | 번역문 | 한국어 사전 | 영어 사전 | 이유 |
|---|---|---|---|---|
| 위험이 4.28배 | a 4.28-fold risk | 연관 | 단서 없음 | 영어 사전에 'N-fold / N times' 항목이 없다 |
| 위험을 높인다는 연구 결과가 나왔다 | have been shown to increase the risk | 단정 | 단서 없음 | 영어 사전은 3인칭 단수 'increases the risk'만 잡고, 복수 주어·to 부정사는 놓친다 |
| 위험을 다소 높일 가능성이 있지만 | may slightly increase the risk | 가능성 | 단서 없음 (hedge 'may'만 기록) | 'may' 바로 뒤에 동사가 와야 잡힌다 |
| 위험이 증가할 가능성이 제기됐고 | may have an increased risk | 가능성 | 연관 (+ hedge) | 영어 사전은 'increased risk'를 연관으로 세고 'may'는 hedge로 따로 센다 |
| ~의 부작용으로 | as a side effect of | 단서 없음 | 연관 | 영어 사전은 'side effect'를 연관 단서로 센다 |
| 관계를 분석해 | analyzed the relationship between | 단서 없음 (탐구 문장 제외 규칙) | 연관 | 영어 사전에는 탐구 문장 제외 규칙이 없다 |
| 인과관계를 증명하지는 못했다 | did not prove a causal relationship | 가능성 | 단정 | 같은 문장의 'produces Ozempic'이 인과 동사로 잘못 잡혔다 |

### 조건 사전 선택 결과 (4절 규칙 적용)

한국어 사전 v3로 잰 원문과의 문서 단위 일치(기사 본문 58건, Cohen's κ):

| 조건 | 올려 둔 영어 사전 | 한국어 v3를 옮긴 영어 사전 |
|---|---|---|
| 대상 | .20 (`population_specific` 기준) | .55 |
| 용량 | .46 | .46 |
| 기간 | .33 | .48 |
| 설계 | .35 | .96 |
| 한계 | .44 | .85 |

→ 규칙대로 **한국어 v3를 옮긴 사전(`conditions_ext`)이 주 분석**, 올려 둔 사전이 민감도 분석이다.
옮긴 사전은 한국어 v3를 보고 만들었으니 일치가 높은 것은 당연한 면이 있다. "더 정확하다"는 뜻이 아니라 "한국어 분석과 같은 것을 센다"는 뜻이다.

## 4. 조건 사전 선택 규칙

영어 조건 사전은 두 개가 있다.

- `config/lexicon_en_conditions.yaml`: 선행 레포(`TextMining-med-claim-trace`)에 팀이 올려 둔 영어 조건 사전을 그대로 복사한 것.
- `scripts/claims_en.py`의 `COND`: 한국어 사전 v3의 조건 항목을 영어로 옮긴 프로젝트 조작화.

**결과를 보기 전에 정한 규칙**: 기사 본문에서 "한국어 사전 v3로 잰 원문"과 문서 단위 일치(Cohen's κ)가 더 높은 쪽을 주 분석으로, 다른 쪽을 민감도 분석으로 쓴다. 두 사전 모두 사람 코딩으로 검증되지 않았다.

## 5. 다시 돌리는 법

```bash
python scripts/translate_articles.py --models /path/to/models   # 기사 → 영어 (scripts/article_translations.json, 커밋하지 않음)
python scripts/roundtrip_check.py --models /path/to/models      # 영어 → 한국어 왕복 확인
python scripts/analyze_rq_en.py                                 # RQ1~RQ3 + 보존 확인 (results/rq_en_results.json)
python scripts/plot_rq_en.py                                    # 그림 (results/en_*.png)
```

모델 내려받기와 변환 명령은 `scripts/translate_articles.py` 머리말에 있다.
번역문은 기사 본문이므로 저장소에 올리지 않는다(README §7).

## 6. 한계

- 번역 후보 선택에 쓴 LaBSE는 문장 전체의 뜻을 보는 점수라, '~일 수 있다'와 '~이다' 같은 작은 양태 차이에는 둔감할 수 있다.
- 왕복 확인은 번역기 자신이 다시 옮긴 결과라, 같은 방향의 체계적 오류(예: 항상 완화 표현을 지움)는 왕복에서 서로 상쇄되어 보이지 않을 수 있다 (Zhuo et al. 2023의 주의점).
- 영어 사전은 Sumner et al. (2014)의 **사람용 코딩 매뉴얼**을 규칙으로 옮긴 것이다. 척도의 출처는 검증됐지만(`docs/certainty_lexicon_source.md`), 규칙 사전의 정밀도는 사람 코딩으로 재지 않았다.
- 번역 기사에 대한 사람 검증(이중 언어 코더가 원문·번역문 쌍을 보고 강도가 같은지 판정)은 하지 않았다.

## 참고문헌

- Amrhein C, Sennrich R. Identifying Weaknesses in Machine Translation Metrics Through Minimum Bayes Risk Decoding: A Case Study for COMET. *AACL-IJCNLP* 2022.
- Baker K et al. Modality and Negation in SIMT: Use of Modality and Negation in Semantically-Informed Syntactic MT. *Computational Linguistics* 2012;38(2):411–438.
- de Vries E, Schoonvelde M, Schumacher G. No Longer Lost in Translation: Evidence that Google Translate Works for Comparative Bag-of-Words Text Applications. *Political Analysis* 2018;26(4):417–430.
- Dinu G, Mathur P, Federico M, Al-Onaizan Y. Training Neural Machine Translation to Apply Terminology Constraints. *ACL* 2019:3063–3068. doi:10.18653/v1/P19-1294
- Feng F, Yang Y, Cer D, Arivazhagan N, Wang W. Language-agnostic BERT Sentence Embedding. *ACL* 2022:878–891. doi:10.18653/v1/2022.acl-long.62
- Fernandes P et al. Quality-Aware Decoding for Neural Machine Translation. *NAACL* 2022:1396–1412. doi:10.18653/v1/2022.naacl-main.100
- Freitag M, Grangier D, Tan Q, Liang B. High Quality Rather than High Model Probability: Minimum Bayes Risk Decoding with Neural Metrics. *TACL* 2022;10:811–825.
- Hossain MM, Anastasopoulos A, Blanco E, Palmer A. It's not a Non-Issue: Negation as a Source of Error in Machine Translation. *Findings of EMNLP* 2020.
- Kudugunta S et al. MADLAD-400: A Multilingual And Document-Level Large Audited Dataset. arXiv:2309.04662, 2023.
- Licht H, Sczepanski R, Laurer M, Bekmuratovna A. No More Cost in Translation: Validating Open-Source Machine Translation for Quantitative Text Analysis. *Political Science Research and Methods* 2026.
- Lucas C et al. Computer-Assisted Text Analysis for Comparative Politics. *Political Analysis* 2015;23(2):254–277.
- Moon J, Cho H, Park EL. Revisiting Round-Trip Translation for Quality Estimation. *EAMT* 2020:91–104.
- NLLB Team. No Language Left Behind: Scaling Human-Centered Machine Translation. arXiv:2207.04672, 2022.
- Sumner P et al. The association between exaggeration in health related science news and academic press releases. *BMJ* 2014;349:g7015.
- Tang G, Rönchen P, Sennrich R, Nivre J. Revisiting Negation in Neural Machine Translation. *TACL* 2021;9:740–755.
- Troiano E, Klinger R, Padó S. Lost in Back-Translation: Emotion Preservation in Neural Machine Translation. *COLING* 2020:4340–4354.
- Windsor LC, Cupit JG, Windsor AJ. Automated content analysis across six languages. *PLOS ONE* 2019;14(11):e0224425.
- Zhuo TY, Xu Q, He X, Cohn T. Rethinking Round-Trip Translation for Machine Translation Evaluation. *Findings of ACL* 2023:319–337.
