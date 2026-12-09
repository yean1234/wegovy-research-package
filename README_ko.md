# 위고비 검색어 정규화 및 조사 묶음 파일럿

수집일: 2026-10-12. 이 자료는 최종 분석 코퍼스가 아니라, 조사할 묶음을 고르기 위한 검색·본문 추출·자동 선별 결과다.

## 1. 위고비의 다른 이름 처리

| 표현 | 관계 | 처리 |
|---|---|---|
| Wegovy, 위고비, 상표기호·대소문자 변형 | 같은 브랜드 표기 | WEGOVY 라벨로 정규화 |
| semaglutide, 세마글루타이드, 세마글루티드 | 유효성분 | SEMAGLUTIDE로 별도 저장. 논문 검색에 사용 |
| Ozempic, 오젬픽 / Rybelsus, 리벨서스·라이벨서스 | 같은 성분의 다른 브랜드 | 위고비로 바꾸지 않음. 적응증·용량·제형 확인 |
| GLP-1 receptor agonist, GLP-1 RA | 약물군 | 관련 검색 확장어. 위고비의 동의어가 아님 |
| GLP-1 | 호르몬 자체 또는 약물군 줄임말 | 문맥 확인 전 약물군 확정 금지 |
| tirzepatide, Mounjaro, Zepbound / liraglutide, Saxenda | 다른 성분·브랜드 | 위고비 동의어에서 제외 |

브랜드·성분 관계 근거: [EMA](https://www.ema.europa.eu/en/news/prac-concludes-eye-condition-naion-very-rare-side-effect-semaglutide-medicines-ozempic-rybelsus-wegovy).

원문은 보존하고 별도 필드에 표준 라벨을 붙인다. 위고비 기사 검색은 브랜드 이름을 중심으로, 논문 검색은 성분 이름을 중심으로 확장한다. 같은 성분이라는 사실만으로 모든 결과를 위고비 비만 치료에 일반화하지 않는다. 사전은 검색·후보 탐지 도구이며 모든 변형을 포괄하는 검증된 의학 용어집은 아니다.

## 2. 부작용 검색어와 동의어의 구분

| 묶음 | 표준 용어·표기 | 함께 검색하되 자동으로 합치지 않을 표현 |
|---|---|---|
| NAION | nonarteritic anterior ischemic optic neuropathy, 비동맥염성 전방 허혈성 시신경병증 | 실명·시력 상실은 증상 표현. NAION 확인 필요 |
| 위마비 | gastroparesis, 위마비, 위무력증 | 위 배출 지연은 기전·측정치일 수 있음. 구토와 별개 |
| 장폐색·장마비 | bowel obstruction, intestinal obstruction / ileus | 기계적 폐색과 기능적 장마비를 하위유형으로 분리. 변비는 동의어 아님 |
| 췌장염 | pancreatitis, acute pancreatitis | 췌장암·효소 수치 상승은 다른 결과 |
| 자살사고 관련 안전성 | suicidal ideation, suicidal thoughts | 자살행동·자해는 하위유형, 우울증은 별도 결과 |
| 갑상선암 | thyroid cancer, 갑상샘암 | 수질암·유두암과 동물·사람을 구분. 양성 결절과 합치지 않음 |
| 담석·담낭질환 | cholelithiasis / cholecystitis | 담석과 담낭염은 다른 질환. 절제술은 동의어 아님 |
| 흔한 위장관 증상 | nausea / vomiting / diarrhea / constipation | 각 증상을 따로 기록. 위마비·장폐색으로 자동 분류 금지 |

‘위험 증가 없음’, ‘연관성 미확인’, ‘가능성’도 보존한다. 주제 라벨은 그 문서가 해당 문제를 다룬다는 뜻이지, 약물이 그 부작용을 일으켰다는 판정이 아니다. FDA는 2026-01-13 검토에서 자살사고·행동의 위험 증가를 확인하지 못했다며 관련 경고 삭제를 요청했다. 따라서 이 묶음은 확정 부작용 대신 안전성 논쟁·보도 주제로 명명한다. [FDA 원문](https://www.fda.gov/drugs/drug-safety-communications/fda-requests-removal-suicidal-behavior-and-ideation-warning-glucagon-peptide-1-receptor-agonist-glp)

## 3. 노션 방식 적용과 실제 수집 결과

기준 문서: [학부 팀플 계획 v2](https://app.notion.com/p/3f4ed99f9ad58155b677c8806780e7a4).

논문과 기사를 부작용 묶음별로 수집하고 개별 기사–논문을 강제로 1:1 연결하지 않았다. 논문은 Europe PMC, 기사는 네이버 공개 뉴스 검색으로 URL을 확보한 뒤 언론사 본문을 추출했다. 네이버 API 키를 사용한 수집은 수행하지 않았다. 공개 검색 결과의 순위·페이지 구성이 API 결과와 같다고 가정할 수 없다.

검색 기간은 2021-01-01부터 2026-10-12까지로 지정했다. 최초 24개 검색식 각각 두 시작 위치를 조회하고, 최근 보도 쏠림을 완화하기 위해 7개 묶음의 2023–2024년 및 2025년 구간을 추가 조회했다. 일부 페이지는 동일 결과를 반환했다. 검색 결과 전체를 전수 수집한 것은 아니다. 논문 초기 검색 후 2021–2025년 제목 중심 보완 검색을 수행했다. 검색 날짜 및 색인 날짜는 논문의 온라인 최초 공개일과 구분해야 한다.

중복 URL을 통합한 후보는 345건이며, 자동 본문 추출 성공 330건, 본문 부족 12건, 접근·추출 실패 3건이다. 330건 모두가 연구 적합 기사라는 뜻은 아니다. 본문 지문 기반 유사 중복 3건을 추가 표시했다.

| 묶음 | 해당 검색식으로 확보한 고유 URL | 전체 수집분 중 자동 선별 후보 |
|---|---:|---:|
| 비동맥염성 앞허혈시신경병증 | 67 | 42 |
| 위마비 | 40 | 21 |
| 장폐색·장마비 | 55 | 33 |
| 췌장염 | 67 | 59 |
| 자살사고·자살행동 관련 안전성 | 64 | 32 |
| 갑상선암 | 44 | 16 |
| 담석·담낭질환 | 46 | 37 |
| 흔한 위장관 증상(확장 후보) | 29 | 59 |

자동 선별 조건: 본문 700자 이상, 위고비 언급, 전용 본문 영역 추출, 기간 내 날짜 파싱 성공, 질환 언급 주변 450자에 논문·연구 결과 등의 표현 존재, 유사 중복 제외. 날짜는 메타데이터·본문에서 추출한 값으로 사람이 검증했다는 의미가 아니다. 한 기사가 여러 묶음에 포함될 수 있어 행을 합하면 전체 기사 수가 되지 않는다. 다른 묶음 검색에서 발견한 문서도 검사했기 때문에 두 번째 수가 첫 번째보다 클 수 있다.

이 조건은 연구 관련성을 완전히 판정하지 못한다. 비교약물만 다룬 연구, 일반 부작용 나열, 광고, 다른 연구가 가까이에 언급된 기사 등을 추가 확인해야 한다. 언론사명은 아직 일괄 검증하지 않아 source_domain과 outlet_verified를 구분했다. 기사 제목·본문 차원의 전재·재서술 중복도 남아 있을 수 있다.

## 4. 묶음 선정

| 우선순위 | 묶음 | 선정 판단 |
|---|---|---|
| 우선 | NAION | 논문 후보 3편, 자동 기사 후보 42건. 실명이라는 제목 표현과 구체적 진단·집단 범위를 비교하기 좋음 |
| 우선 | 자살사고 관련 안전성 | 논문 후보 3편, 자동 기사 후보 32건. 관찰연구·자발보고·시험 사후분석의 서로 다른 근거와 위험 증가 부정 보도까지 포함 가능 |
| 조건부 추가 | 위마비 | 성분이 확인되는 논문 후보 2편, 자동 기사 후보 21건. 단순 위 배출 지연과 증례·코호트 구분 필요. 탈락 후 20건 미만일 수 있음 |
| 조건부 추가 | 췌장염 | 논문 후보 3편, 자동 기사 후보 59건. 일반 경고 나열을 제외하고 신규 발생·재발·증례를 구분해야 함 |
| 예비 | 장폐색·장마비 | 성분 관련 증례 2편과 계열 고찰. 자동 기사 후보 33건이나 증례 중심이고 위마비와 중복 보도가 많음 |
| 예비 | 갑상선암 | 성분 관련 고찰 2편. 자동 기사 후보 16건으로 목표 20–40건에 미달 |
| 예비 | 담석·담낭질환 | 자동 기사 후보 37건. 성분별 논문·기사 내용 확인이 필요하고 계열 전체 결과가 섞임 |
| 확장 | 흔한 위장관 증상 | 성분 관련 논문 후보 2편, 자동 기사 후보 59건. 범위가 넓어 증상별로 좁혀야 전달 표현 비교가 해석 가능 |

우선 4개 묶음(NAION·자살사고·위마비·췌장염)의 자동 후보를 합친 고유 기사는 110건이다. 이는 노션의 최종 100–150건 목표를 달성했다는 뜻이 아니다. 내용 검토 후 줄어들며, 전체 8개 묶음의 자동 후보 합집합도 133건이다. 따라서 현재 결론은 ‘조사할 후보 묶음 선정’까지이며, 4개 묶음 모두 충분한 최종 표본을 확보했다고 확정할 수 없다. 본 수집에서는 같은 포함 기준으로 검색을 확장하고 검토 후 묶음별 20–40건 및 전체 고유 100–150건을 확인해야 한다. 부족한 묶음을 수량만 맞추려고 서로 다른 질환으로 합치지 않는다.

## 5. 선정한 논문과 연구 범위

main은 성분·주제상 주 분석 후보, conditional은 추가 확인 필요, background는 계열·기전 등 배경 자료다. 모두 초록 기반 후보이며 최종 논문 선정·분석 섹션 정제는 별도 단계다. 배경 자료를 주 분석 논문 2–3편 충족에 포함하지 않는다.

| 묶음 | 역할 | PMID·원문 | 해석상 보존할 범위 |
|---|---|---|---|
| 비동맥염성 앞허혈시신경병증 | main | [38958939](https://doi.org/10.1001/jamaophthalmol.2024.2296) | 후향적 관찰연구. 당뇨병 및 과체중·비만 집단을 구분. 연관성을 인과관계로 바꾸지 않는다. |
| 비동맥염성 앞허혈시신경병증 | main | [39976940](https://doi.org/10.1001/jamaophthalmol.2024.6555) | 여러 데이터베이스를 이용한 관찰연구. 당뇨병 집단과 비교약물·질환 정의를 함께 기록한다. |
| 비동맥염성 앞허혈시신경병증 | main | [39491755](https://doi.org/10.1016/j.ophtha.2024.10.030) | 다국가 관찰연구. 유의한 연관성을 발견하지 못한 결과도 포함해 보도 방향을 한쪽으로 선정하지 않는다. |
| 위마비 | main | [40175094](https://doi.org/10.1136/bmjgast-2024-001704) | 비만 치료 방식별 후향적 비교. 세마글루타이드와 다른 약물·수술의 비교이며 무작위시험이 아니다. |
| 위마비 | main | [38371020](https://doi.org/10.7759/cureus.52564) | 세마글루타이드 관련 위마비 증례. 발생률이나 상대위험 추정 근거로 사용하지 않는다. |
| 위마비 | background | [34663102](https://doi.org/10.1177/23247096211051919) | 약물 유발 위마비 증례. 초록에 세마글루타이드가 명시되지 않아 본문에서 약물 확인 전까지 본 분석 논문으로 세지 않는다. |
| 췌장염 | main | [38555109](https://doi.org/10.1016/j.endien.2024.03.012) | 세마글루타이드 무작위시험 메타분석. 위험 증가가 확인되지 않은 결과와 투여 방식 차이를 기록한다. |
| 췌장염 | main | [39332263](https://doi.org/10.1016/j.dsx.2024.103116) | 급성 췌장염 병력이 있는 환자의 재발을 다룬 관찰연구. 신규 발생과 재발을 구분하고 티르제파타이드 결과를 분리한다. |
| 췌장염 | main | [37731423](https://doi.org/10.7759/cureus.43773) | 세마글루타이드 복용 환자의 급성 췌장염 증례. 개별 사례를 일반적인 발생위험으로 확대하지 않는다. |
| 자살사고·자살행동 관련 안전성 | main | [38182782](https://doi.org/10.1038/s41591-023-02672-2) | 실사용 관찰 코호트. 자살사고와의 연관성을 다루며 인과관계 확정 연구가 아니다. |
| 자살사고·자살행동 관련 안전성 | main | [39163046](https://doi.org/10.1001/jamanetworkopen.2024.23385) | WHO 자발보고 불균형 분석. 보고 오즈비는 발생률 또는 임상적 상대위험이 아니다. 동반 약물과 보고 편향을 기록한다. |
| 자살사고·자살행동 관련 안전성 | main | [39226070](https://doi.org/10.1001/jamainternmed.2024.4346) | STEP 시험 사후분석. 주요 정신병리가 알려지지 않은 참가자라는 범위 제한과 세마글루타이드 2.4mg을 기록한다. |
| 갑상선암 | main | [38673931](https://doi.org/10.3390/ijms25084346) | 세마글루타이드의 갑상선 발암 위험과 안전성 문헌고찰. 드문 사건과 추적기간의 한계를 확인한다. |
| 갑상선암 | main | [37531876](https://doi.org/10.1016/j.dsx.2023.102834) | 세마글루타이드와 암 메타분석. 전체 암과 갑상선암을 분리하고 드문 사건의 불확실성을 기록한다. |
| 갑상선암 | background | [38683947](https://doi.org/10.1136/bmj-2023-078225) | GLP-1 계열 코호트. 계열 전체의 결과를 위고비 단독 결과로 바꾸지 않는다. |
| 담석·담낭질환 | main | [39633496](https://doi.org/10.1186/s13098-024-01526-2) | 당뇨병 환자의 담석 관련 실사용 연구. 세마글루타이드 하위집단과 다른 GLP-1 약물을 분리한다. |
| 담석·담낭질환 | conditional | [40697657](https://doi.org/10.3389/fphar.2025.1557691) | FAERS에서 여러 GLP-1 약물의 담석·담낭염 신호 분석. 본문 세마글루타이드 하위결과 확인이 필요하다. |
| 담석·담낭질환 | background | [35344001](https://doi.org/10.1001/jamainternmed.2022.0338) | GLP-1 계열 무작위시험 메타분석. 계열 단위 배경 자료로 보관한다. |
| 장폐색·장마비 | main | [39469548](https://doi.org/10.1007/s13340-024-00751-4) | 세마글루타이드의 부적절한 사용 상황에서 발생한 음식 유발 소장폐색 증례. 사용 적응증과 폐색 원인을 보존한다. |
| 장폐색·장마비 | main | [40861748](https://doi.org/10.7759/cureus.88589) | 복부 수술력이 있는 환자의 소장폐색 증례. 수술력과 교란 가능성을 기록한다. |
| 장폐색·장마비 | background | [39964295](https://doi.org/10.1080/14740338.2025.2465870) | GLP-1 계열 장폐색·장마비 체계적 고찰. 계열 결과와 개별 성분 결과를 구분한다. |
| 흔한 위장관 증상(확장 후보) | main | [34514682](https://doi.org/10.1111/dom.14551) | 과체중·비만 성인의 세마글루타이드 2.4mg 위장관 내약성. 오심·구토·설사·변비를 별도 결과로 유지한다. |
| 흔한 위장관 증상(확장 후보) | main | [36339230](https://doi.org/10.3389/fpubh.2022.996179) | 세마글루타이드 위장관 이상사례 FAERS 분석. 자발보고 신호를 발생률로 해석하지 않는다. |

논문 원문 초록은 수집 과정에서 확인했으나 이 배포 파일에는 제목·DOI·출처·작성한 범위 메모를 제공한다. 본 분석에서는 원문 초록과 번역을 별도 저장하고, Background·Importance·Objectives 등의 배경 섹션은 제외한 Methods·Results·Conclusions 중심 분석 텍스트를 만들어야 한다. 비구조화 초록의 섹션은 자동 추정으로 확정하지 않는다.

## 6. RQ3 순환 논리와 라벨

수집할 때 라벨을 저장해도 된다. K-means는 데이터 표의 모든 열을 자동으로 참고하는 것이 아니라, 코드가 전달한 수치 행렬만 사용한다. 기사유형·부작용·단정 비율·조건 유무를 별도 메타데이터로 저장하되 군집 입력 X에는 넣지 않는다. 원문 텍스트로 만든 TF-IDF 또는 주제 분포를 입력하고 군집을 만든 뒤 메타데이터로 비교한다.

‘논문/기사/기사제목’은 서로 독립적인 세 종류의 문서라기보다 논문 초록과 기사 본문·제목의 관계로 관리하는 편이 낫다. 제목과 본문은 같은 article_id에 연결한다. 단정 비율로 먼저 나눈 군집의 단정 비율 차이는 새로운 결과가 아니다. 내용 군집이 특정 부작용에 몰리면 전달 유형이라고 단정하지 않고 주제 중심 군집일 가능성을 함께 보고한다. 한 기사의 다중 부작용 라벨 때문에 RQ1·RQ3 입력에 문서를 복제하지 않는다.

## 7. 파일과 재사용

- normalization.json: 브랜드·성분·관련 약물군, 질환별 동의어·확장어 사전.
- article_candidates.json: 345개 URL의 제목·수집일·날짜·추출 상태·잠정 라벨. final_side_effect_labels는 미확정으로 남김.
- paper_candidates.json: 논문 후보 23편의 식별자와 범위 메모. 배경 자료 포함.
- pilot_counts.json / collection_summary.json: 중복을 구분한 집계.
- search_audit.json: 실제 실행한 뉴스 검색 URL과 반환 URL.
- scripts/: 실행한 수집·정규화·선별 스크립트. Python과 lxml 필요.

공개 검색 및 언론사 HTML은 바뀔 수 있어 재실행 결과가 같다고 보장되지 않는다. scripts에서 collect_papers.py, target_papers.py, collect_news.py, scrape_news.py, extend_historical.py, analyze_pilot.py 순으로 실행한다. 현재 스크립트 날짜는 파일럿 기간으로 고정되어 있다. 검색 감사 파일은 최초 수집 당시 쿼리의 근거다. 네트워크 재실행에는 원문 제공처의 접근 조건이 적용된다. 현재 검색 코드는 API 키를 읽거나 사용하지 않는다.

기사 전문·논문 초록 전문은 재배포 패키지에 포함하지 않았다. 최종 분석용 본문·번역·정제 결과가 준비됐다고 해석하면 안 된다.

## 8. API 키를 공개하지 않고 사용하기

키나 Client Secret을 채팅·노션·공개 저장소에 붙이지 않는다. 사용자 PC의 환경변수 또는 접근을 제한한 .env에 저장하고 코드는 환경변수를 읽도록 구성한다. .env는 암호화 보관함이 아니므로 파일 공유도 피한다. .gitignore에 등록해도 이미 커밋한 비밀이 삭제되는 것은 아니다. 예시 파일의 YOUR_... 값은 자리표시자이며 실제 키가 없다. 이미 외부에 공개된 키는 발급 서비스에서 폐기·교체한다.

네이버는 Client Secret을 외부에 노출하지 않도록 안내한다. [네이버 공식 FAQ](https://developers.naver.com/products/intro/faq/faq.md). 발급 서비스가 확인되면 그 서비스의 설정 방식에 맞춰 연결한다. 이 패키지의 공개 검색 파일럿에는 키가 필요하지 않았다.

## 9. 시기별 수집과 사람 검증 (2026-10-29)

판정 기준과 근거는 `docs/criteria_sources.md`에 있다. 우선 4개 묶음의 주 분석 논문 11편을 대상으로 했다.

1. `fix_paper_dates.py` → `paper_dates.json`: 온라인 최초 공개일과 그 출처를 기록한다. 레포 날짜와 달라진 논문은 5편이다. 예를 들어 NAION 38958939는 2024-08-01에서 2024-07-03으로 바뀌었다.
2. 기간은 온라인 공개일부터 +90일로 정했고, 민감도 분석은 30일과 180일로 한다. 수집은 가장 넓은 183일 창으로 했다.
3. `rescrape_existing.py`: 기존 345건의 본문을 그대로의 코드로 다시 추출한다. 결과는 추출 323, 본문 부족 10, 실패 12다. 언론사 페이지가 바뀌어 파일럿(330/12/3)과 차이가 있다.
4. `collect_windows.py`: 네이버 API를 최신순으로 받고, 기간 시작일보다 오래된 기사가 나오면 멈춘다. 1,000건 상한에 걸리거나 API가 실패하면 웹 검색의 날짜 범위로 보충한다. 기사마다 `collection_paths`와 `web_fallback_reason`을 남긴다. 검색 API는 NAVER API HUB(`naverapihub.apigw.ntruss.com/search/v1/news`, 헤더 `X-NCP-APIGW-API-KEY-ID`/`X-NCP-APIGW-API-KEY`)를 쓴다. 키는 `.env`의 `NAVER_CLIENT_ID`/`NAVER_CLIENT_SECRET`에서 읽는다. 옛 개발자센터 주소(`openapi.naver.com`)에서는 이 키가 401로 거부된다. 2026-10-29 실행 결과, 질의·기간 21건 가운데 19건은 API만으로 기간 시작일까지 도달했다. '위고비 췌장염' 2건은 1,000건 상한에 걸려 웹 날짜 범위로 보충했다(`api_1000_cap_before_window_start`). 고유 URL은 714개다. 앞선 웹 전용 실행 결과(638개)는 `scripts/*_webonly_20261029.json`에 남겨 두었다.
5. `scrape_windows.py` → `merge_candidates.py` → 기존 `analyze_pilot.py`를 그대로 실행한다. 대상은 946건이고, 본문 추출 867건, 본문 부족 34건, 실패 46건, 유사 중복 22건이다. Windows에서는 `PYTHONUTF8=1`을 설정한다. `analyze_pilot.py`는 수집 경로를 처음 본문을 추출할 때의 값으로 남긴다. 그래서 `label_articles.py`가 병합 파일에서 경로를 다시 읽는다.
6. `label_articles.py`: 기간 배정, 묶음 적합성, 계기, 연구 보도 여부, 인용한 논문을 판정한다. `summarize_windows.py`는 `window_summary.json`을 만든다.
7. `make_validation_sample.py` → `validation/build_site.py`: 검증 표본(검증 1 기사 N=456에서 81쌍, 논문 23편, 검증 2 N=424에서 80건)을 뽑고 검증 페이지를 만든다.

기사 본문과 발췌가 든 파일(`screening_internal.json`, `validation/sample.json`, `validation/index.html`)은 배포하지 않는다.

## 10. 2차 사람 검증 (2026-11-16)

1차 검증(§9)은 코더 3명의 일치도가 낮았다. Krippendorff α는 기사 주제 0.709, 계기 5분류 0.549, 연구 보도 여부(2분류) 0.795, 논문 적격성 −0.217, 논문 역할 −0.007이다. 그래서 판정 기준을 고치고 새 표본으로 다시 검증한다.

1. `make_validation_sample_round2.py` → `validation/sample_round2.json`: 1차와 같은 무작위 순서(seed 20261029)를 재현해 1차 표본 뒤에서 이어 뽑는다. 1차에 나온 기사 150건은 제외한다. 표본 크기는 1차와 같다(기사 주제 81쌍, 연구 보도 80건, 논문 23편 전부).
2. 기사 본문은 저장소에 없으므로 후보 기사를 다시 받아 발췌를 만든다. 본문을 받지 못한 후보는 건너뛴다(기사 주제 5건, 연구 보도 7건). 컴퓨터 판정은 `article_labels_internal.json`의 값(10월 29일 본문 기준)을 그대로 쓴다.
3. `validation/build_site_round2.py`: `site_template_round2.html`에 표본을 넣어 `index_round2.html`을 만든다.

1차와 달라진 점은 세 가지다. "어떤 논문을 보도했나" 문항을 뺐다. 계기 문항은 "제목·리드에 사건이 있는가 → 누가 했는가" 두 단계로 묻는다. 논문은 적격성과 역할을 따로 묻는다. 논문 23편은 1차와 같은 논문이라 "기준 수정 후 재판정"으로 보고한다.

`sample_round2.json`, `index_round2.html`, `scripts/round2_bodies.json`은 기사 발췌·본문이 들어 있어 배포하지 않는다.

## 11. 교수님 피드백 반영: 전체 기간 수집, 논문 확장, 3차 검증, 분석 (2026-11-24)

피드백(11/17)에 따라 논문 집단을 늘리고, 기사는 논문별 기간 창 대신 전체 기간으로 수집한다. 논문과 기사의 직접 연결은 한계로 보고한다. 90일 창은 민감도 분석으로만 남는다. 묶음은 우선 4개(NAION, 췌장염, 자살사고·자살행동, 위마비)다.

### 실행 순서

| 단계 | 스크립트 | 산출물 | 이 저장소에 포함 |
|---|---|---|---|
| 논문 검색·선별 대상 추출 | `collect_papers_v2.py` | `paper_flow_v2.json`, `paper_screening_v2.json`, `scripts/papers_v2_internal.json` | 앞의 둘만 (초록은 제외) |
| 기사 전체 기간 수집 | `collect_fullperiod.py` | `scripts/news_candidates_fullperiod.json` | 아니오 |
| 본문 추출 | `scrape_articles.py` | `scripts/raw_news/`, `scripts/raw_html/` | 아니오 |
| 병합·중복·규칙 선별 | `merge_candidates.py` → `analyze_pilot.py` → `label_articles.py` | `scripts/article_labels_internal.json` | 예 (본문 없음) |
| 3차 검증 표본·사이트 | `make_validation_sample_round3.py` → `validation/build_site_round3.py` | `validation/index_round3.html` | 아니오 |
| 논문 판정 정리 | `summarize_paper_screening.py <판정 CSV>` | `validation/final_papers.json`, `paper_screening_validation.json` | 뒤의 것만 |
| 규칙 대 분류기 비교 | `compare_classifiers.py <판정 CSV>` | `classifier_comparison.json` | 예 |
| 초록 번역 | `translate_abstracts.py --provider deepl --include validation/final_papers.json` (키 없이 오픈소스 모델로: `--provider nllb`) | `scripts/abstract_translations.json` | 아니오 |
| 사전 확장 후보 | `expand_lexicon.py --vectors <cc.ko.300.top400k.kv> [--bodies scripts/raw_news --abstracts scripts/abstract_translations.json]` | `docs/lexicon_expansion/` (후보표·요약·덴드로그램) | 예 (제목만으로 돌린 결과) |
| 벡터 counter-fitting (선택) | `counterfit_vectors.py --vectors <.kv> --out <cf.kv>`; 제약은 `config/counterfit_constraints.yaml`, 우리말샘에서 받으려면 `fetch_opendict_constraints.py` (키 필요) | `docs/lexicon_expansion/counterfit_report.md` | 예 |
| RQ1~3 | `analyze_rq.py --articles <확정 목록>` | `results/rq_results.json`, 그림 2장 | 확정 목록으로 돌린 결과만 |

수집 코드의 검토 내용과 바뀐 점은 `docs/crawling_review.md`, 논문 선별 절차와 근거는 `docs/paper_selection_sources.md`, 사전의 수정 내역은 `docs/lexicon_changes.md`, 사전 확장 방법(임베딩·공출현·사람 검토)은 `docs/lexicon_expansion_method.md`에 있다. 필요한 패키지는 `requirements.txt`다. 테스트는 `python -m pytest scripts/tests -q`로 돌린다(네트워크 불필요).

### 2026-11-24에 실제로 돌린 것

- **논문:** Europe PMC 검색 280건(NAION 82, 위마비 21, 췌장염 105, 자살사고 72). 출판 유형이 연구 보고가 아닌 61건을 뺀 219건이 선별 대상이다. 컴퓨터는 내용을 보고 탈락시키지 않고 우선순위(high 161, low 58)만 매긴다. 사람 검증 대상은 93건(고유 91편)이다. 위마비는 18건 전부, 나머지 세 묶음은 high 20건과 low 5건씩 층화 무작위 추출했다. 1차 분석의 주 분석 논문 11편은 모두 포함했다.
- **기사 본문 재추출:** 기존 후보 158건 가운데 89건을 받았다. 결과와 추출 방법 비교는 `docs/crawling_review.md` 5장에 있다.
- **3차 검증 사이트:** 논문 93건과 기사 파일럿 30건으로 만들었다. 구획이 없는 초록 27건에는 배경·목적 문장이 어디까지인지 묻는 문항이 붙는다.
- **분석:** `analyze_rq.py`는 컴퓨터가 통과시킨 기사 49건으로 시험 실행만 했다. 사람이 확정한 목록이 아니고 초록 번역도 없으므로 결과로 쓰지 않는다.

### 돌리지 못한 것

- 네이버 검색 API를 쓰는 `collect_fullperiod.py`: 이 환경에 API 키가 없다.
- `translate_abstracts.py`의 실제 번역: 번역 API 키가 없다. 문장 분리까지만 돌렸다(사람 검증 대상 91편 기준 971문장, 약 14만 6천 자. 실제 번역 대상은 사람이 적격으로 판정한 논문뿐이다). 2026-12-03에 키가 필요 없는 오픈소스 모델 경로(`--provider nllb`, NLLB-200 1.3B)를 추가하고 시험 문장 6개로만 확인했다. 초록 파일이 이 환경에 없어 실제 번역은 아직이다.
- `compare_classifiers.py`: 1차 사람 판정 파일(`validation_codes.csv`)이 저장소에 없어 모의 판정으로 실행 여부만 확인했다.

### 시험 실행에서 보인 것 (결과 아님, 설계 참고용)

- 제목에는 약 이름과 진단명이 함께 나오는 경우가 적다. 좁은 주장 문장 필터로는 제목 49개 가운데 11개만 남는다. 넓은 용어 목록('비만약', '실명' 등)을 쓴 민감도 분석을 세 집단 모두에 함께 낸다.
- 본문 군집은 대부분 부작용 묶음을 그대로 따라간다. 그래서 부작용 단어를 뺀 군집화를 함께 낸다.

## 12. 사전 v3 이후: 분석 연결과 4차 검증 준비 (2026-12-03)

사전 v3(`docs/lexicon_changes.md` 6절)까지 규칙을 세 번 고쳤다. 사전의 정확도는 아직 한 번도 재지 않았고, v3가 붙이는 방향·인용 표시는 분석 코드가 읽지 않았다. 이번에는 규칙을 더 넣지 않고 아래 세 가지를 했다. 자세한 내용과 숫자는 `docs/lexicon_changes.md` 7절에 있다.

| 한 일 | 스크립트 | 산출물 | 이 저장소에 포함 |
|---|---|---|---|
| v2와 v3를 같은 문장에 돌려 비교 | `compare_lexicon_versions.py --base ad461d7^` | `results/lexicon_diff.json` | 아니오 (`results/`) |
| 방향·인용·물음표 문장을 뺀 RQ1 비율 | `analyze_rq.py` (`rq1_annotation_sensitivity`) | `results/rq_results.json` | 확정 목록으로 돌린 결과만 |
| 4차 검증 표본 | `make_lexicon_validation_sample.py` | `validation/sample_lexicon.json` | 아니오 (기사 문장) |
| 4차 검증 페이지 | `validation/build_site_lexicon.py` | `validation/index_lexicon.html` | 템플릿만 |
| 4차 채점 | `score_lexicon_validation.py <CSV>` | `lexicon_validation.json` | 예 (문장 없음) |
| 강도 사전 검증 표본 (짧은 양식) | `make_strength_validation_sample.py` → `validation/build_site_strength.py` | `validation/sample_strength.json`, `index_strength.html` | 아니오 (문장 포함) |
| 강도 사전 검증 채점 | `score_strength_validation.py <CSV>` | `strength_validation.json` | 예 (문장 없음) |
| 외부 말뭉치 대조 (Yu 외 2019) | `benchmark_yu2019.py --corpus <CSV>` | `results/yu2019_benchmark.json` | 아니오 (results/) |
| 기사별 주된 서술, 제목 우선 (Yu 외 2020 방식, 탐색) | `main_statement.py --corpus-dir <dir>` | `results/main_statement.json` | 아니오 (results/) |
| 제목의 부작용 표현 키니스 (탐색) | `title_keyness.py [--mesh]` | `results/title_keyness.json` | 아니오 (results/) |

### 2026-12-03에 실제로 돌린 것

- **본문 재수집:** 컴퓨터가 통과시킨 98건을 `RESPECT_AI_RULES=1`로 다시 받았다. 본문 추출 56건, robots.txt로 받지 않음 40건, 실패 2건이다.
- **v2 → v3 비교:** 제목 845개에서 강도가 바뀐 것은 0개, 본문 909문장에서 8개다. 8개 모두 새 어휘 '잠재적 위험' 때문이다. v3에서 더한 부정·반박·가정·이중 부정 규칙은 이 자료에서 한 번도 쓰이지 않았다.
- **분석 시험 실행:** 위 56건으로 `analyze_rq.py`를 돌렸다. 사람이 확정한 목록이 아니고 초록 번역이 없으므로 결과로 쓰지 않는다.
- **4차 검증 도구:** 같은 자료로 표본 148문장을 만들고, 페이지를 브라우저에서 모의 답으로 채운 뒤 CSV를 채점해 끝까지 도는지 확인했다. 사람 코딩은 아직 없다.

### 시험 실행에서 보인 것 (결과 아님, 설계 참고용)

- 본문의 강도 붙은 주장 문장 114개 가운데 31개가 남의 말을 옮긴 문장이다("~다는 연구 결과가 나왔다"). 이를 빼면 본문의 direct 비율이 0.114에서 0.072로 내려간다. 논문 초록과 비교할 때 옮긴 말을 뺀 비율을 함께 내야 한다.
- 기본 필터에서 제목의 direct는 1개이고 그것은 위험이 줄어든다는 주장이다. 제목 집단은 방향을 나눠 보지 않으면 해석이 뒤집힐 수 있다.

### 남은 일 (팀 PC 또는 키가 필요한 것)

1. 3차 검증 판정을 정리해 `validation/final_papers.json`과 확정 기사 목록을 만든다 (§11).
2. 초록을 번역한다 (`translate_abstracts.py`, 번역 API 키 필요).
3. 본문 전체가 있는 PC에서 `make_lexicon_validation_sample.py` → `build_site_lexicon.py`로 4차 페이지를 만들고 코딩한다. 번역이 끝난 뒤에 만들어야 초록 문장이 표본에 들어간다.
4. `score_lexicon_validation.py`의 결과를 보고 사전을 고칠지 정한다. 고칠 후보는 `docs/lexicon_changes.md` 7.4절에 적어 두었다.
5. 확정 목록으로 `analyze_rq.py`를 돌린다.

## 13. 영어 사전 하나로 세 집단 재기: 기사를 영어로 번역 (2026-12-05)

교수님 피드백(영어 사전의 출처 논문이 믿을 만하면 영어 사전을 기준으로 삼기)에 따라, 초록은 영어 원문 그대로, 기사 본문·제목은 영어로 번역해 **같은 영어 사전**으로 잰다. 절차·근거·보존 확인 결과는 `docs/translation_method.md`에 있다.

| 파일 | 하는 일 |
|---|---|
| `scripts/translate_articles.py` | 용어 고정 → 공개 번역 모델 2개의 후보 6개 → 원문과 뜻이 가장 가까운 후보(LaBSE) 선택. 출력 `scripts/article_translations.json`은 올리지 않는다 |
| `scripts/claims_en.py` | 영어 주장 문장 필터, Sumner 2014 강도(`certainty_lexicon_en.json`), 영어 조건 사전 2종 |
| `config/lexicon_en_conditions.yaml` | 선행 레포에 있던 영어 조건 사전(그대로 복사). 민감도 분석용 |
| `scripts/analyze_rq_en.py` | RQ1~RQ3 + "원문 라벨 vs 번역문 라벨" 보존 확인. 출력 `results/rq_en_results.json` |
| `scripts/roundtrip_check.py` | 번역문을 다시 한국어로 옮겨 한국어 사전으로 재는 왕복 확인 |
| `scripts/plot_rq_en.py` | 그림 3장 (`results/en_*.png`) |

2026-12-05 실행은 **시험 실행**이다. 컴퓨터 판정을 통과한 연구 보도 98건 중 본문을 받을 수 있었던 58건(AI 수집 규칙 `RESPECT_AI_RULES=1`로 40건 제외)과 컴퓨터 선별 논문 153편을 썼다. 사람이 확정한 목록으로 다시 돌려야 한다.

## 14. 크롤링 이후 단계: 전체 기간 수집과 팀 규칙 (2026-11-29·12-03, `post-crawl-v2`에서 합침)

노션 '디벨롭 방향'(2026-11-24)의 파이프라인을 따른다. 결과와 해석은 `results/REPORT_ko.md`에 있다. 모든 수치는 사람 검증·번역 전 잠정값이다.

| 단계 | 스크립트 | 산출물 |
|---|---|---|
| 1 수집 | `collect_fullperiod.py` → `scrape_fullperiod.py` → `merge_candidates.py` → `analyze_pilot.py` | 기사 후보 3,032건, 본문 2,693건 |
| 1 논문 | `collect_papers_full.py` | `paper_candidates_full_meta.json` (초록 포함본은 배포하지 않음) |
| 2 선별 | `screen_articles.py` | `results/screening_metrics.json`, `scripts/screened_internal.json`, `validation/round4_queue.json` |
| 4 사전 | `lexicon.py` | `dictionaries/lexicon_frozen.json` (해시가 다르면 분석이 멈춘다) |
| 3·5 코퍼스 | `build_corpus.py [상한]`, `translate.py` | `results/corpus_manifest.json` (본문은 `corpus/`, 배포하지 않음) |
| 6 분석 | `analysis.py` | `results/rq1_certainty.json`, `rq2_conditions.json`, `rq3_types.json`, 그림 3장 |
| 7 지표 | `report.py`, `report.py queue` | `results/metrics_summary.json`, `validation/dictionary_check_queue.json` |

- 사람 판정 반영: 논문은 `validation/round3_codes.json`(3차 사이트 판정), 기사는 `validation/round4_codes.json`. 둘 다 있으면 컴퓨터 판정 대신 쓴다.
- 1차 판정 파일(`validation_codes.csv`)은 레포 바깥 상위 폴더에 둔다(코더 ID 포함).
- 번역 키는 `.env`의 `DEEPL_API_KEY` 또는 `NCP_PAPAGO_KEY_ID`/`NCP_PAPAGO_KEY`에서 읽는다. 번역기는 하나만 쓴다.
- Windows에서는 `PYTHONUTF8=1`을 설정한다. 형태소 분석에는 `kiwipiepy`가 필요하다.

### 2026-12-03 재실행 (팀 규칙 T1–T3, 3차 판정 CSV, 사전 v3)

- 팀 규칙 T1(위장 운동은 위마비가 아님)·T2(규제기관 기사는 연구 보도가 아님)·T3(수치가 있으면 특정 연구): `docs/team_rules_20261203.md`, 테스트 `scripts/tests/test_team_rules.py`.
- 3차 판정은 상위 폴더의 `validation_codes_round3.csv`(코더 ID 포함, 레포 밖)를 `build_corpus.py`가 직접 읽는다. 일치도: `round3_agreement.py` → `results/round3_agreement.json`.
- 분석 사전: `analysis.py`는 `lexicon_v3.py`를 쓴다. 한국어는 `config/lexicon_ko.yaml` v3(`claims.py`), 영어 초록은 `lexicon.py`. `python scripts/lexicon_v3.py`로 해시를 고정한다(`dictionaries/lexicon_v3_frozen.json`).
- 주장 문장 필터는 좁은 목록이 주 분석이고, `LEXICON_BROAD=1 python analysis.py`가 넓은 목록 민감도 분석을 `results/sensitivity_broad/`에 쓴다.
- 실행 순서: `label_articles.py` → `screen_articles.py` → `build_corpus.py` → `round3_agreement.py` → `analysis.py` (두 번) → `report.py`, `report.py queue` → `report_figs.py`.

## 15. 전체 재분석: 사람 판정 248행 + 합친 묶음 + 세 자 (2026-12-09, 브랜치 `rerun-v3`)

`main` + `post-crawl-v2`(전체 기간 자료, 팀 규칙 T1–T3) + `claude/peaceful-cray-cicvqr`(영어 번역 분석, 강도 검증)를 합친 판이다. 기사는 다시 수집하지 않았다(11/28까지, 후보 3,032 → 본문 2,693).

| 단계 | 명령 | 결과 |
|---|---|---|
| 0 외부 정답으로 자 학습 | `benchmark_yu2019.py --corpus <Yu2019 CSV> --bert bert-base-cased --save ../models/yu2019 --no-apply` | 5겹 Macro-F1 사전 .507 · SVM .725 · BERT .862, 모델 저장 |
| 0 검증 문장 세 자 판정 | `strength_classifiers.py validation` | `validation/strength_classifier_preds.json` |
| 0 채점(5차 판정 후) | `score_strength_validation.py <5차 CSV>` | `rq1_ruler_choice` (규칙: 노션 12/09) |
| 1 논문 재수집 | `collect_papers_full.py 2026-11-28` | 987건 |
| 1 다시 고르기 | `build_corpus.py` (상위 폴더 `validation_codes_round3.csv` 248행) | 논문 136편 · 기사 121건 |
| 2 번역 | `translate_articles.py --models <dir> --articles ../corpus/corpus_internal.json --device cuda` | 2,845단위 |
| 2 왕복 확인 | `roundtrip_check.py --models <dir> --device cuda` | `results/roundtrip_results.json` |
| 2 분석 | `analyze_rq_en.py` → `plot_rq_en.py` | `results/rq_en_results.json`, `results/en_*.png` |

- 사람 판정: 논문·기사 모두 코더 다수결 → 동점이면 컴퓨터 판정 → (논문) 팀 규칙 T1이 마지막에 투표보다 우선.
- 묶음: 위마비 + 췌장염 = 위장 부작용(GI)이 주 분석. 위마비 제외, 논문 뒤 90일 안의 기사, 원래 4묶음은 민감도 분석.
- RQ1 강도는 세 자(영어 사전, SVM, BERT)로 모두 계산한다. 주 자는 5차 판정 채점으로 정하고 나머지는 민감도로 보고한다. RQ2(조건·hedge·무관)는 영어 사전으로만 잰다.
- Windows에서 CTranslate2를 GPU로 쓸 때는 PyTorch를 먼저 불러야 `cublas64_12.dll`을 찾는다(`translate_articles._ct2`가 처리).
- 결과 요약과 해석은 노션 보고서에 있다.
