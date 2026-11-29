"""Step 4: certainty (RQ1) and condition (RQ2) dictionaries, one category table with a Korean and an English column.

Decisions (Notion '디벨롭 방향', 2026-11-24, after the professor's feedback of 2026-11-17):
- The same dictionary and the same filters are applied to papers and articles ("같은 조건").
  Main analysis: Korean dictionary on Korean text (articles; translated abstracts once translation runs).
  Auxiliary analysis: the English column on the English abstracts.
- Claim-sentence filter: a sentence counts only if it names the drug AND a side-effect term (CLAIM_DRUG/CLAIM_AE).
  "부작용 사례가 보고됐다"-type sentences without a drug–AE pair are therefore not counted.
- Korean uncertainty is carried by endings and constructions, so entries are regular expressions over
  surface text (conjugations: 유발한/유발해/유발했다 ...), not translated English words.
- Negation: a causal/association cue followed within a short span by a negator (않/없/아니/못/not/no) is counted
  as NO_ASSOCIATION instead (rule applied identically to both languages).
- Strength levels follow Adams et al. (2017): readers separate direct causal > can-causal > everything else, so the
  7 Sumner et al. (2014) categories collapse to DIRECT_CAUSAL / CAN_CAUSAL / ASSOCIATION, plus NO_ASSOCIATION.
  HEDGE (uncertainty markers) is counted separately from the strength level.
Sources per category are listed in SOURCES; everything else is the team's own construction (see REVISIONS).
The dictionary is frozen before RQ results are looked at: `python lexicon.py` writes
../dictionaries/lexicon_frozen.json with a SHA-256 of the patterns; analysis scripts refuse to run on a
lexicon whose hash differs from the frozen file.
"""
import re,json,hashlib,pathlib
VERSION='1.1 (2026-11-29)'

# ---------- claim-sentence filter ----------
CLAIM_DRUG={'ko':r'위고비|세마글루[타티]이드|세마글루티드|오젬픽|리벨서스|라이벨서스|GLP-?1|글루카곤\s*유사\s*펩타이드|비만\s*치료제|비만\s*주사|비만약',
            'en':r'semaglutide|wegovy|ozempic|rybelsus|GLP-?1|glucagon-like peptide'}
AE={  # bundle terms (Korean = analyze_pilot.PATTERNS; English = collect_papers_full.TERM)
 'NAION':{'ko':r'NAION|비동맥.{0,18}(?:시신경|허혈)|허혈성.{0,8}시신경|시신경\s*(?:병증|손상|질환)|실명|시력\s*(?:상실|손실|저하)',
          'en':r'NAION|ischa?emic optic neuropath|optic neuropath|vision loss|blindness'},
 'GASTROPARESIS':{'ko':r'위\s*마비|위장?\s*무력증|위\s*배출\s*지연','en':r'gastroparesis|gastric emptying'},
 'PANCREATITIS':{'ko':r'췌장염','en':r'pancreatitis'},
 'SUICIDALITY':{'ko':r'자살|자해','en':r'suicid|self-harm|self-injur'},
}
CLAIM_AE={l:'|'.join(v[l] for v in AE.values())+('|부작용|이상\s*반응|이상\s*사례' if l=='ko' else r'|adverse (?:event|effect|reaction)s?|side effects?') for l in ('ko','en')}

NEG={'ko':r'(?:지\s*(?:않|못)|(?:이|가|은|는)?\s*없|(?:이|가)?\s*아니|않)','en':r"(?:\bnot\b|\bno\b|n't|\bneither\b|\bnor\b|without)"}
NEG_SPAN=12  # characters after the cue in which a negator flips it
QUESTION={'ko':re.compile(r'^\s*(?:는|하는|한|ㄴ)?지(?!\s*(?:않|못))'),'en':re.compile(r'^(?!)')}  # '높이는지', '유발하는지': embedded question, not a claim

# ---------- RQ1 certainty categories ----------
CERTAINTY={
 'DIRECT_CAUSAL':{
  'ko':[r'유발(?:하|해|했|한|된|되|시[키켜])',r'일으[키켜킨켰]',r'야기(?:한|했|하|된|되|시)',r'초래(?:한|했|하|된|되)',
        r'(?:위험|발생률?|확률)을?\s*(?:높인|높였|높이는|높여|키운|키웠|키우는|끌어올)',r'증가시[키켜]',r'(?:때문|탓)(?:에|이다|으로)',
        r'원인(?:이\s*(?:된|됐|되)|으로\s*(?:작용|지목))',r'주범',r'(?:을|를)\s*(?:부른|불러|부르는)',r'(?:로|으로)\s*인한'],
  'en':[r'\bcaus(?:e|es|ed|ing)\b',r'\binduc(?:e|es|ed|ing)\b',r'\blead(?:s)? to\b',r'\bled to\b',r'\bresult(?:s|ed)? in\b',r'\btrigger(?:s|ed)?\b',
        r'\bincrease(?:s|d)? the (?:risk|incidence|odds)\b',r'\bdue to\b',r'\bresponsible for\b',r'-induced\b']},
 'CAN_CAUSAL':{
  'ko':[r'(?:ㄹ|을|를|할|일으킬|유발할|높일|생길|발생할|올|키울)\s*수\s*(?:도\s*)?있(?!었)',r'가능성',r'우려',r'잠재(?:적|된)',r'위험\s*(?:이|도)\s*있'],
  'en':[r'\b(?:can|may|might|could)\s+(?:cause|induce|lead|result|trigger|increase|raise|contribute)',r'\bpotential(?:ly)?\b',r'\bpossib(?:le|ly|ility)\b']},
 'ASSOCIATION':{
  'ko':[r'연관(?:성|돼|되|된|이)?',r'관련(?:성|이\s*있|돼|된|이\s*있)',r'상관(?:관계|성)?',r'관계(?:가|를)?\s*(?:있|보였|나타)',r'연결(?:돼|된|되)',
        r'(?:에서|군에서|그룹에서)\s*(?:더\s*)?(?:많이|높게|자주)\s*(?:발생|나타|보고)'],
  'en':[r'\bassociat(?:ed|ion|ions)\b',r'\blink(?:ed|s)?\b',r'\bcorrelat(?:ed|ion)\b',r'\brelationship\b',r'\b(?:higher|increased|elevated) (?:risk|incidence|odds|hazard)\b']},
 'NO_ASSOCIATION':{
  'ko':[r'(?:관련|연관|상관)(?:성|관계)?\s*(?:이|은|는)?\s*(?:없|확인되지\s*않|발견되지\s*않|입증되지\s*않)',r'위험(?:을|이)?\s*(?:높이지|증가시키지|키우지)\s*않',
        r'(?:증가|차이)(?:가|는)?\s*(?:없|하지\s*않|나타나지\s*않)',r'위험(?:은|이|도)?\s*(?:나타나지|관찰되지|확인되지|발견되지)\s*않',r'유의(?:한|미한)\s*(?:차이|증가|연관)(?:가|는|이)?\s*없',r'유의하지\s*않'],
  'en':[r'\bnot (?:significantly )?associated\b',r'\bno (?:significant |increased |clear )?(?:association|risk|difference|increase|link)',r'\bdid not (?:increase|differ|find)\b',
        r'\bnot (?:statistically )?significant\b',r'\bsimilar risk\b']},
}
HEDGE={  # uncertainty markers (Korean hedge studies: 이준호 2012, 도성경·진송수 2018, 이찬영·유현경 2022; English: Hyland 1998 via Yu et al. 2019)
 'ko':[r'(?:것|거)\s*(?:으로|로)\s*(?:보인|보여|보이|추정|예상|분석|풀이|해석|전망|알려)',r'(?:라는|이라는)\s*(?:분석|설명|지적|평가|해석|관측)(?:이다|이)',
       r'시사(?:한|했|하|점)',r'(?:추정|추측)(?:된|되|한|했)',r'(?:것|거)\s*같',r'듯(?:하|한|싶|이)?',r'(?:아직|여전히)\s*(?:불|명확|확실|분명)',
       r'(?:명확|확실|분명)(?:하지|치)\s*않',r'(?:입증|증명|규명|확인)(?:되지|하지)\s*(?:않|못)',r'단정(?:할|하기)\s*(?:수\s*없|어렵)',
       r'추가\s*(?:적인\s*)?(?:연구|조사|분석)(?:가|이)?\s*필요',r'(?:논란|불확실)'],
 'en':[r'\bmay\b',r'\bmight\b',r'\bcould\b',r'\bsuggest(?:s|ed|ing)?\b',r'\bappear(?:s|ed)?\b',r'\blikely\b',r'\bunclear\b',r'\buncertain(?:ty)?\b',
       r'\bwarrant(?:s|ed)?\b',r'\bfurther (?:research|studies|study|investigation)\b',r'\bcannot be (?:excluded|ruled out)\b',r'\bpossibly\b',r'\bremains? to be\b'],
}
# ---------- RQ2 condition categories ----------
CONDITION={
 'POPULATION':{  # EBM-NLP Participants (Nye et al. 2018): age, sex, condition subgroup; bare '비만'/'환자' removed (REVISIONS r2)
  'ko':[r'\d+\s*세\s*(?:이상|이하|미만|초과|부터|~|∼|-)',r'\d+\s*[~∼-]\s*\d+\s*세',r'\d+\s*대\s*(?:이상|환자|여성|남성)?(?=\s|$|[,.])',r'(?:성인|노인|고령(?:자|층)?|청소년|소아|어린이|임신부|임산부|수유부)',
        r'(?:제?2형\s*)?당뇨(?:병)?\s*(?:환자|이\s*있는|을\s*앓는|가\s*없는)',r'비당뇨',r'체질량\s*지수|BMI\s*\d+',r'(?:과체중|고도\s*비만)',r'(?:여성|남성)\s*(?:환자|참가자|에서|만)'],
  'en':[r'\baged? (?:≥|>=|>|<|≤)?\s*\d+',r'\b\d+\s*(?:–|-|to)\s*\d+\s*years?\b',r'\b(?:adults?|older|elderly|adolescents?|children|pediatric|pregnan\w+)\b',
        r'\b(?:type 2 diabetes|T2D|without diabetes|non-?diabetic|with diabetes)\b',r'\bBMI\b|\bbody mass index\b',r'\boverweight\b',r'\b(?:women|men|female|male) (?:patients|participants)\b']},
 'DOSE':{  # EBM-NLP Interventions + Pei & Jurgens (2021) Number aspect
  'ko':[r'\d+(?:\.\d+)?\s*(?:mg|㎎|밀리그램)',r'(?:고|저|최대|유지)\s*용량',r'(?:투여|복용|처방)\s*(?:량|용량)',r'용량\s*(?:을|에\s*따라|별|의존)',r'증량'],
  'en':[r'\b\d+(?:\.\d+)?\s*mg\b',r'\b(?:high|low|maintenance|maximum)[- ]dose\b',r'\bdos(?:e|es|age|ing)\b',r'\bdose[- ](?:escalation|dependent|response)\b']},
 'DURATION':{  # Pei & Jurgens (2021) Extent; follow-up in EBM-NLP Outcomes
  'ko':[r'\d+(?:\.\d+)?\s*(?:주|개월|달|년|일)\s*(?:간|동안|이상|이내|후|만에|째)',r'(?:장기|단기)\s*(?:간|적|사용|복용|투여|추적)?',r'추적\s*(?:관찰|기간|조사)',r'누적'],
  'en':[r'\b\d+(?:\.\d+)?\s*(?:weeks?|months?|years?|days?)\b',r'\blong-term\b|\bshort-term\b',r'\bfollow-?up\b',r'\bcumulative\b',r'\bmedian (?:duration|exposure)\b']},
 'DESIGN':{  # CONSORT 2010 Korean translation (Lee et al. 2014) terms; OCEBM design levels
  'ko':[r'무작위\s*(?:배정|대조|임상)?',r'위약',r'코호트',r'관찰\s*연구',r'(?:후향|전향)\s*적?',r'메타\s*분석',r'(?:체계적\s*)?문헌\s*고찰',r'증례(?:\s*보고)?',
        r'(?:자발|이상\s*사례)\s*보고\s*(?:시스템|자료|데이터)?',r'FAERS|VigiBase|비지베이스',r'(?:의료|건강|보험|청구)\s*(?:기록|데이터|자료)',r'(?:\d\s*상|3상|2상)\s*임상',r'사후\s*분석',r'대조군'],
  'en':[r'\brandomi[sz]ed\b',r'\bplacebo\b',r'\bcohort\b',r'\bobservational\b',r'\bretrospective\b|\bprospective\b',r'\bmeta-?analys[ie]s\b',r'\bsystematic review\b',
        r'\bcase (?:report|series)\b',r'\bpharmacovigilance\b|\bdisproportionality\b|\bspontaneous report',r'\bFAERS\b|\bVigiBase\b|\bTriNetX\b',r'\b(?:claims|electronic health record|EHR|registry) ',r'\bphase [123I]{1,3}\b',r'\bpost hoc\b',r'\bcontrol group\b|\bcomparator\b']},
 'SAMPLE':{  # EBM-NLP Participants: sample size
  'ko':[r'\d[\d,]*\s*(?:만\s*)?\d*\s*명',r'(?:참가자|대상자|환자)\s*\d[\d,]*',r'표본'],
  'en':[r'\b\d[\d,]*\s*(?:patients|participants|individuals|subjects|people|adults|cases)\b',r'\bn\s*=\s*\d']},
 'LIMITATION':{  # Sumner et al. (2014, 2016) caveats; CONSORT 'limitations'; Wührl et al. (2024) generalisation
  'ko':[r'한계',r'인과\s*(?:관계|성)(?:를|은|는|이)?\s*(?:입증|증명|확인|규명|단정|밝히)(?:하지|되지|할\s*수|하기)\s*(?:않|못|없|어렵)',r'(?:확대|과잉)\s*해석',r'일반화',
        r'해석(?:에|할\s*때)\s*주의',r'추가\s*(?:적인\s*)?(?:연구|조사|분석)(?:가|이)?\s*필요',r'(?:교란|편향|편의)'],
  'en':[r'\blimitation',r'\bcausal(?:ity)? (?:cannot|could not|was not)\b|\bdoes not (?:establish|prove|imply) caus',r'\bgenerali[sz]',r'\binterpret(?:ed)? with caution\b|\bcautious\b',
        r'\bfurther (?:research|studies|study) (?:is|are)? ?(?:needed|warranted|required)\b',r'\bconfound',r'\bbias\b']},
}
SOURCES={
 'strength_levels':'Adams et al. 2017 (PLOS ONE 12:e0184655) reader study; Sumner et al. 2014 (BMJ 349:g7015) 7-level coding',
 'HEDGE.ko':'이준호 2012 (이중언어학 49); 도성경·진송수 2018 (이중언어학 70); 이찬영·유현경 2022 (언어사실과 관점 56) — 원문 표 대조 전 (🔶)',
 'HEDGE.en':'Hyland 1998 hedges, as used by Yu et al. 2019 (EMNLP) for health-science claims',
 'POPULATION/DOSE/SAMPLE':'EBM-NLP PICO spans (Nye et al. 2018, ACL)',
 'DOSE/DURATION':'Pei & Jurgens 2021 (EMNLP) certainty aspects Number / Extent / Condition',
 'DESIGN':'CONSORT 2010 Korean translation (Lee et al. 2014)',
 'LIMITATION':'Sumner et al. 2014/2016 caveats; Wührl et al. 2024 generalisation',
}
REVISIONS=[  # 수정 내역 (교수님 피드백 7번: 선행연구 사전을 어떻게 수정했는지 표로)
 ('r1','CERTAINTY','Sumner 7범주를 Adams 3단계(직접 인과·가능성·연관)+무관으로 묶음','Adams 2017: 독자는 3단계만 구분'),
 ('r2','POPULATION',"'비만','환자' 단독 표현 제외; 연령·당뇨 유무·BMI 등 한정 표현만 남김",'위고비 기사 대부분이 "비만 치료제"를 써서 집단 차이가 사라짐 (11/17 질문 7)'),
 ('r3','POPULATION/DURATION/DOSE',"'65세 이상','68주간','2.4mg' 같은 숫자 패턴 추가",'교수님 피드백 7: 합성어·패턴 사전 가능'),
 ('r4','CLAIM filter','약물+부작용이 같은 문장에 있을 때만 셈','11/17 질문 4: "부작용 사례가 보고됐다"가 약한 인과로 잡히는 문제'),
 ('r5','NEGATION','인과·연관 단서 뒤 12자 안에 부정어가 오면 무관(NO_ASSOCIATION)으로 셈','"유발하지 않는다"를 직접 인과로 세지 않기 위함'),
 ('r6','HEDGE.ko',"'~라는 분석이다','~것으로 알려졌다' 등 기사 특유 표현 추가",'디벨롭 방향 5: 한국어 기사에만 있는 표현'),
 ('r8','CAN/DIRECT/NO_ASSOCIATION',"'~할 수 있었다'(과거 능력) 제외; '~는지'(의문·내포절) 제외; '위험은 나타나지 않았다' 무관 추가",'2026-11-29 문장 점검(사람 정밀도 판정 전)에서 발견. v1.0 RQ 결과를 한 번 본 뒤의 수정이라 보고서에 밝힘'),
 ('r7','ASSOCIATION',"관찰연구 문형 '~군에서 더 많이 발생' 추가 / 영어 'increased risk'는 연관으로 셈",'Sumner 2014: 관찰 결과의 위험 증가 서술은 연관'),
]
def _compile(lst):return [re.compile(p,re.I) for p in lst]
C={l:{k:_compile(v[l]) for k,v in CERTAINTY.items()} for l in ('ko','en')}
HC={l:_compile(HEDGE[l]) for l in ('ko','en')}
K={l:{k:_compile(v[l]) for k,v in CONDITION.items()} for l in ('ko','en')}
NEGC={l:re.compile(NEG[l],re.I) for l in ('ko','en')}
def is_claim(s,lang):return bool(re.search(CLAIM_DRUG[lang],s,re.I) and re.search(CLAIM_AE[lang],s,re.I))
def certainty(s,lang):
 """Category hits for one sentence. DIRECT/ASSOCIATION cues followed by a negator count as NO_ASSOCIATION."""
 hits={k:0 for k in CERTAINTY}
 spans={k:[m.span() for p in pats for m in p.finditer(s)] for k,pats in C[lang].items()}
 # a cue inside a longer, weaker or explicit-negative cue is not counted twice ("may cause" is CAN, not DIRECT;
 # "관련성이 없" is NO_ASSOCIATION, not ASSOCIATION)
 inside=lambda sp,others:any(o[0]<=sp[0] and sp[1]<=o[1] and o!=sp for o in others)
 spans['DIRECT_CAUSAL']=[sp for sp in spans['DIRECT_CAUSAL'] if not inside(sp,spans['CAN_CAUSAL']) and not any(o[0]<=sp[0]<o[1] for o in spans['CAN_CAUSAL'])]
 for k in ('DIRECT_CAUSAL','CAN_CAUSAL','ASSOCIATION'):
  spans[k]=[sp for sp in spans[k] if not any(o[0]<=sp[0]<o[1] for o in spans['NO_ASSOCIATION'])]
 for k,sps in spans.items():
  for a,b in sps:
   if k!='NO_ASSOCIATION' and NEGC[lang].search(s[b:b+NEG_SPAN]):hits['NO_ASSOCIATION']+=1
   elif k!='NO_ASSOCIATION' and QUESTION[lang].match(s[b:b+4]):continue
   else:hits[k]+=1
 hits['HEDGE']=sum(len(p.findall(s)) for p in HC[lang])
 return hits
def strength(h):
 """Strongest certainty level expressed in a sentence (Adams 2017 order); NONE if no cue."""
 for k in ('NO_ASSOCIATION','DIRECT_CAUSAL','CAN_CAUSAL','ASSOCIATION'):
  if h[k]:return k
 return 'NONE'
def conditions(s,lang):return {k:sum(len(p.findall(s)) for p in pats) for k,pats in K[lang].items()}
def matched_terms(s,lang):
 return {k:[m.group(0) for p in pats for m in p.finditer(s)] for k,pats in K[lang].items()}
def payload():return {'version':VERSION,'CLAIM_DRUG':CLAIM_DRUG,'CLAIM_AE':CLAIM_AE,'AE':AE,'NEG':NEG,'NEG_SPAN':NEG_SPAN,
 'CERTAINTY':CERTAINTY,'HEDGE':HEDGE,'CONDITION':CONDITION}
def digest():return hashlib.sha256(json.dumps(payload(),ensure_ascii=False,sort_keys=True).encode()).hexdigest()
FROZEN=pathlib.Path(__file__).resolve().parent.parent/'dictionaries'/'lexicon_frozen.json'
def check_frozen():
 if not FROZEN.exists():raise SystemExit('lexicon not frozen: run python scripts/lexicon.py first')
 if json.loads(FROZEN.read_text(encoding='utf-8'))['sha256']!=digest():raise SystemExit('lexicon.py differs from dictionaries/lexicon_frozen.json; re-freeze deliberately and log it in REVISIONS')
if __name__=='__main__':
 FROZEN.parent.mkdir(exist_ok=True)
 FROZEN.write_text(json.dumps({'sha256':digest(),**payload(),'sources':SOURCES,'revisions':[dict(zip(('id','category','change','reason'),r)) for r in REVISIONS]},ensure_ascii=False,indent=1),encoding='utf-8')
 tests=[('GLP-1 제제로 인한 자살 또는 자해 사례 위험은 나타나지 않았다.','ko','NO_ASSOCIATION'),('세마글루타이드가 NAION 위험을 높이는지 근거는 제한적이다.','ko','NONE'),
  ('위고비 환자의 췌장염 진단률이 높게 나타났다는 결과를 도출할 수 있었다.','ko','NONE'),('위고비가 췌장염을 유발한다는 연구 결과가 나왔다.','ko','DIRECT_CAUSAL'),('위고비는 췌장염을 유발하지 않는 것으로 나타났다.','ko','NO_ASSOCIATION'),
  ('세마글루타이드가 시신경 질환 위험을 높일 수 있다는 분석이다.','ko','CAN_CAUSAL'),('위고비 사용과 자살 사고 사이에 연관성이 확인됐다.','ko','ASSOCIATION'),
  ('Semaglutide was associated with an increased risk of NAION.','en','ASSOCIATION'),('Semaglutide was not associated with suicidal ideation.','en','NO_ASSOCIATION'),
  ('GLP-1 receptor agonists may cause gastroparesis.','en','CAN_CAUSAL')]
 for s,l,want in tests:
  got=strength(certainty(s,l));print('OK ' if got==want else 'BAD',want,got,is_claim(s,l),s)
 print('frozen',FROZEN,digest()[:12])
