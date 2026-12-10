# RQ3 기사 유형 구분의 근거 (2026-12-10)

RQ3은 기사 유형에 따라 인과 서술 강도와 조건·한계 언급이 달라지는지를 본다. 유형은 사람이 아니라 `scripts/label_articles.py`의 규칙이 제목과 리드를 읽고 붙인다. 그래서 결과를 내놓기 전에 이 규칙을 믿을 근거가 필요하다. 이 문서는 그 근거와 한계를 정리한다. 수치는 모두 `scripts/rq3_type_validity.py`가 만든 `rq3_type_validity.json`에 있다.

## 1. 결과 (12/10 재계산, 기사 546건)

중복이 아닌 후보 845건의 본문을 12/10에 다시 받았다 (`RESPECT_AI_RULES=1`). 본문을 얻은 기사가 546건이다. 나머지는 robots 규칙으로 받지 못한 265건, 실패 20건, 본문 일부만 11건, 글자 수 부족 2건, 미수집 1건이다.

| 유형 | 기사 | 직접 인과 문장 | 한계를 언급한 기사 |
|---|---|---|---|
| 소송 | 32 | 7/108 (6%) | 15 (47%) |
| 연구 보도 | 105 | 17/226 (8%) | 43 (41%) |
| 기획·해설 | 168 | 11/156 (7%) | 36 (21%) |
| 규제기관 | 167 | 23/311 (7%) | 32 (19%) |
| 기업·시장 | 74 | 4/55 (7%) | 8 (11%) |

- 직접 인과 문장의 분모는 약과 이상사례가 한 문장에 함께 나온 문장 전체다. 유형 간 차이는 없다 (χ²=0.14, 기사를 단위로 한 순열검정 p>.99).
- 한계 언급은 유형에 따라 다르다 (χ²(4)=34.9, p<.001, V=.25).
- 12/8 시험판(439건)의 48·40·22·20·10%와 거의 같다.
- 연구 보도·소송 137건은 42%, 나머지 세 유형 409건은 19%다 (p<.001).

## 2. 근거 여섯 가지

**① 범주는 선행 틀에서 가져왔다.** 다섯 유형 중 넷은 Pew/PEJ ‘Story Trigger’ 범주다 (Research/Report Released, Judicial Action, Govt. Agency Action, Newsmaker Action or Event (non-govt)). 제목과 리드만 읽는 것은 van Dijk(1988)의 "Headline + Lead summarize the news text"에 기댄다. 우리 팀이 정한 부분은 §4에 적었다.

**② 유형은 부작용 종류를 다시 센 것이 아니다.** 같은 546건에서 유형×부작용 묶음의 Cramér's V는 .26이고(편향 보정 .24, 부트스트랩 95% 구간 .24~.32), K-means(k=5)×부작용 묶음은 .54다(보정 .53, 구간 .53~.57). 무작위로 섞었을 때의 V는 .11이다. 읽는 법은 §3에 있다.

**③ 부작용과 기사 길이를 맞춰도 차이가 남는다.** 한계 언급을 유형, 부작용 묶음, 기사 길이(로그)로 설명하는 로지스틱 회귀에서 유형의 우도비 검정은 χ²(4)=24.2, p<.001이다. 연구 보도와 비교한 오즈비는 기업·시장 0.18 (95% CI 0.07~0.44), 기획·해설 0.27 (0.14~0.51), 규제기관 0.36 (0.20~0.65), 소송 0.84 (0.35~2.04)다. 위장관 기사만 보아도 연구 보도 10/32, 기획·해설 10/76, 규제기관 9/68, 기업·시장 5/59다.

**④ 규칙을 바꿔도 결론이 같다.** 저장된 라벨(10/30 규칙)과 팀 규칙 T2·T3을 넣은 개정 규칙(`rerun-v3` 브랜치)은 546건 중 492건(90%)에서 같은 유형을 준다 (κ=.87). 개정 규칙으로 나눈 한계 언급은 45·39·21·20·15%이고 차이는 그대로다 (p<.001, 통제 후 p=.002).

**⑤ 규칙이 본 낱말을 지워도 유형이 되살아난다.** 규칙의 단서 낱말을 본문에서 모두 지우고 학습한 분류기(TF-IDF, 로지스틱 회귀, 5겹 교차검증)의 정확도는 .66이다. 가장 큰 범주만 찍으면 .31이다. 유형별 F1은 소송 .86, 연구 보도 .74, 규제기관 .71, 기획·해설 .61, 기업·시장 .48이다. 리드까지 지우면 정확도는 .60이다. 유형이 단서 낱말 몇 개가 아니라 본문 전체의 차이와 맞물려 있다는 뜻이다.

**⑥ 유형 단서와 한계 사전은 겹치지 않는다.** 유형을 정하는 단서 낱말(소송, 법원, FDA, 식약처, 주가, 연구팀, 논문 등) 가운데 한계 사전 항목과 일치하는 것은 없다. 유형과 한계 언급의 관계가 같은 낱말을 두 번 센 결과는 아니다.

**사람 판정과의 대조.** 끝난 것은 연구 보도 여부뿐이다. 개정 규칙과 1차 검증 3인 다수결 80건에서 정밀도 1.00, 재현율 .84다 (`rerun-v3`의 `results/screening_metrics.json`). 다섯 유형 전체를 규칙과 대조한 값은 아직 없다. 사람끼리의 일치도는 5분류 α=.55, 연구 보도 2분류 α=.80이었다 (README §10).

## 3. V 비교를 어떻게 읽나

아이디어는 K-means 군집에 대해 구한 V를 규칙 유형에 대해서도 구해 비교하자는 것이었다. 계산한 값은 다음과 같다.

| 나눈 방법 | 기사 | × 부작용 묶음 V |
|---|---|---|
| 규칙 유형 (5) | 546 | .26 |
| K-means k=5, 한국어 원문 | 546 | .54 |
| K-means k=5, 영어 번역문 (발표 자료의 값) | 연구 보도 121 | .68 |

- 이 V는 "부작용 종류와 얼마나 겹치는가"를 잰다. K-means의 V가 높은 것은 군집이 부작용 주제를 되찾았다는 뜻이다. 유형의 V가 그 절반인 것은 유형이 부작용과 다른 축을 자른다는 뜻이다.
- V가 낮다고 규칙이 맞다는 뜻은 아니다. 무작위 라벨도 V가 낮다. 규칙이 맞는지는 사람 판정과의 대조로만 말할 수 있다.
- .26이 0은 아니다. 소송 기사 32건 중 17건이 시신경 부작용 기사다. Cohen(1988)의 관례(w=.50이 큰 효과, 표의 작은 쪽 자유도 4에서 V=.25)로는 작지 않은 값이다. 그래서 근거 ③의 통제 분석이 필요하다.
- .68과 .26을 바로 견줄 수는 없다. 기사 집합(121건 대 546건)과 언어가 다르다. 같은 546건에서 견준 .54 대 .26을 써야 한다.
- 참고로 K-means 군집×유형의 V는 .34(k=5), 부작용 낱말을 지운 k=8에서 .46이다. 실루엣은 어느 k에서나 .05~.06으로 낮다.

## 4. 선행 문헌

확인 수준을 함께 적는다. "원문"은 본문에서 해당 대목을 읽었다는 뜻이고, "초록"은 초록이나 서지 레코드만 읽었다는 뜻이다.

**범주와 판정 단위**
- Project for Excellence in Journalism & Princeton Survey Research Associates. *Framing the News: The Triggers, Frames, and Messages in Newspaper Coverage.* (원문) https://www.pewresearch.org/journalism/1998/07/13/framing-the-news/ — "Trigger: What triggered the news organization to cover the story. In other words, what made the event or issue news in the first place?" 범주 표에 위 네 범주가 있다. Pew 사이트의 게시일은 1998-07-13이지만 분석 자료는 1999년 1~2월 1면 기사다. 인용할 때 URL과 함께 이 점을 적는다.
- PEJ & Shorenstein Center (2007). Methodology, *The Invisible Primary—Invisible No Longer.* (원문) https://www.pewresearch.org/journalism/2007/10/29/methodology-38-5/ — "Story trigger indicates who initiated the story". Story Trigger의 코더 간 일치 83%. "the first three paragraphs or first four sentences, whichever comes first"는 논조(tone) 변수의 규칙이다.
- PEJ (2008). Methodology, *Winning the Media Campaign.* (원문) https://www.pewresearch.org/journalism/2008/10/22/methodology-51-3/ — 50% 기준은 주제 포함과 주요 인물 판정에 쓴 규칙이다.
- van Dijk, T. A. (1988). *News as Discourse.* Lawrence Erlbaum. (원문, 43·53쪽) — "Headline + Lead summarize the news text and express the semantic macrostructure."
- Grenander, Dong, Cheung & Louis (2019). EMNLP-IJCNLP, 6019–6024. (초록) — "the lead often (but not always) summarizes the key points of the article."

**우리 팀이 정한 부분.** 다섯째 유형 ‘기획·해설’은 Pew 범주가 아니다. Pew의 Enterprise, Analysis/Interpretation, Preview, Other 등을 묶은 나머지 범주다. 50% 규칙과 리드 범위는 Pew가 다른 변수에 쓴 규칙을 계기 판정에 빌려 쓴 것이다. 단서 낱말 목록도 우리가 만들었다 (`criteria_sources.md` §5).

**사전·규칙 방법과 검증 요구**
- Grimmer, J., & Stewart, B. M. (2013). Text as Data. *Political Analysis*, 21(3), 267–297. (원문) — "Validate, Validate, Validate." 사전은 명시적 검증과 함께 써야 한다. 수치 기준은 주지 않는다.
- Boumans, J. W., & Trilling, D. (2016). Taking Stock of the Toolkit. *Digital Journalism*, 4(1), 8–23. (원문) — 미리 정한 범주·규칙으로 코딩하는 연역적 방법과 자료에서 패턴을 찾는 귀납적 방법을 구분한다. 규칙 기반은 신뢰도는 높지만 타당도는 검증해야 한다.
- van Atteveldt, W., van der Velden, M. A. C. G., & Boukes, M. (2021). The Validity of Sentiment Analysis. *Communication Methods and Measures*, 15(2), 121–140. (원문) — 검증 표본은 코더 2명 이상, 보통 100~300건. α와 함께 범주별 정밀도·재현율·F1을 보고한다.

**약·건강 뉴스의 한계 언급**
- Schwartz, L. M., Woloshin, S., Andrews, A., & Stukel, T. A. (2012). Influence of medical journal press releases on the quality of associated newspaper coverage. *BMJ*, 344, d8164. (초록) — 신문 기사 343건. 한계 언급은 보도자료에 한계가 없을 때 16%, 있을 때 48%, 보도자료가 없을 때 21%.
- Kuriya, B., Schneid, E. C., & Bell, C. M. (2008). Quality of pharmaceutical industry press releases based on original research. *PLoS ONE*, 3(7), e2828. (원문) — 제약사 보도자료 235건. "study limitations were rarely noted (6%)."
- Mahiny, D., KamaliZonouzi, S., Jafari, S., & Micieli, J. A. (2026). Media Coverage of NAION After Semaglutide Use. *Journal of Neuro-Ophthalmology*, 46(3), 369–375. (초록) — 기사 71건 중 21%가 인과 표현을 썼다.
- Moynihan 외 (2000, *NEJM* 342(22), 원문), Cassels 외 (2003, *CMAJ* 168(9), 초록과 동반 보고서 원문) — 약 뉴스의 위해 언급 연구. 두 연구 모두 사업·주가 기사를 표본에서 뺐다.
- 홍주현·차희원 (2018). 한국콘텐츠학회논문지, 18(4), 575–585. (원문) — 의약품 부작용 기사 262건. 경제지는 제약업계 관련 기사 중심이었다. 매체 유형 구분이고 한계 언급은 재지 않았다.

**찾지 못한 것.** 약 뉴스를 보도 계기(연구, 규제, 소송, 기업)로 나눠 한계 언급을 비교한 선행 연구는 영어와 한국어 모두에서 찾지 못했다. "기업·시장 기사는 한계를 덜 말한다"와 "소송 기사는 인과 미확정을 더 말한다"를 직접 보인 연구도 없다. 위 수치들은 같은 방향을 가리키는 간접 근거다. 우리 연구 보도의 41%는 Schwartz 외의 16~48% 범위 안에 있고, 기업·시장의 11%는 Kuriya 외의 6%와 가깝다. 다만 나라, 시기, 한계의 정의가 다르다.

## 5. 한계와 남은 일

- 유형은 컴퓨터 라벨이다. 다섯 유형 전체를 사람 다수결과 대조하는 일이 남았다. 1차 검증 코드 파일을 넣으면 `rq3_type_validity.py --codes validation_codes.csv`가 유형별 정밀도·재현율을 낸다.
- 기업·시장 유형이 가장 약하다 (F1 .48, 사람끼리도 기업 소식과 기타가 가장 많이 엇갈렸다).
- 소송이 연구 보도보다 높다는 것은 말할 수 없다. 통제하면 차이가 없다.
- 후보의 35%는 본문을 받지 못했다. 본문을 받은 비율은 유형별로 57~74%다 (기업·시장 57%, 기획·해설 60%, 연구 보도 63%, 규제기관 74%, 소송 74%).
- 12/8 자료의 의학 전문지 148건 대 일반 매체 291건 비교는 이번에 다시 계산하지 않았다.

## 6. 다시 돌리는 법

```bash
cd scripts
python - <<'PY'
import json
from crawl_common import article_id
live = {x['article_id'] for x in json.load(open('article_labels_internal.json')) if not x['duplicate_of']}
rows = [r for r in json.load(open('news_candidates_all.json')) if article_id(r['canonical_url']) in live]
json.dump(rows, open('window_candidates_rq3.json', 'w'), ensure_ascii=False)
PY
RESPECT_AI_RULES=1 python scrape_articles.py window_candidates_rq3.json
python rq3_type_validity.py --v3-rules <rerun-v3의 label_articles.py 경로>
```

본문(`scripts/raw_news/`)은 저장소에 올리지 않는다. 받는 날에 따라 본문 수가 달라질 수 있다.
