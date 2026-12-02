"""Adapter: the analysis code (analysis.py) talks to this module instead of lexicon.py since 2026-12-03.

Korean  -> config/lexicon_ko.yaml v3 through claims.py (the dictionary the team developed: 4 strength levels,
           negation / modal / conditional / contradicted-report rules, hedge-booster rules, 5 condition categories).
English -> lexicon.py (v1.1, frozen 2026-11-29) for the English abstracts (auxiliary analysis until translation).

Same interface as lexicon.py: is_claim, certainty, strength, conditions, matched_terms, CONDITION, digest,
check_frozen. Category names are mapped to lexicon.py's names so analysis.py, figures and reports stay as they were:
  direct -> DIRECT_CAUSAL, possible -> CAN_CAUSAL, association -> ASSOCIATION, none -> NO_ASSOCIATION, no cue -> NONE
  population/dose/duration/design/limitation -> POPULATION/DOSE/DURATION/DESIGN/LIMITATION,
  extra_conditions.sample_size -> SAMPLE (kept because the English column has it).

Claim filter: narrow by default (drug name AND that bundle's side-effect name in one sentence; config drug_terms /
outcome_terms). LEXICON_BROAD=1 switches both languages to the broad lists (GLP-1, 비만약, 실명 ...) for the
sensitivity analysis. Team rule T1: gastric emptying is not a gastroparesis term in either list.
Strength for Korean is the v3 sentence value (strongest counted cue after the rules). For English it is
lexicon.strength (unchanged).
"""
import hashlib,json,os,pathlib,re
import claims
import lexicon as en_lex

BROAD=os.environ.get('LEXICON_BROAD')=='1'
LEX=claims.load_lexicon()
YAML=pathlib.Path(claims.__file__).resolve().parent.parent/'config'/'lexicon_ko.yaml'
MAP={'direct':'DIRECT_CAUSAL','possible':'CAN_CAUSAL','association':'ASSOCIATION','none':'NO_ASSOCIATION'}
CONDITION={'POPULATION':'population','DOSE':'dose','DURATION':'duration','DESIGN':'design','SAMPLE':'sample_size','LIMITATION':'limitation'}
LEVEL_KEYS=('DIRECT_CAUSAL','CAN_CAUSAL','ASSOCIATION','NO_ASSOCIATION')
# English narrow filter = the paper search terms (collect_papers_full.TERM), without 'gastric emptying' (T1)
EN_DRUG_NARROW=r'semaglutide|wegovy|ozempic|rybelsus'
EN_AE_NARROW=r'NAION|ischa?emic optic neuropath|gastroparesis|pancreatitis|suicid|self-harm|self-injur'
EN_AE_BROAD=en_lex.CLAIM_AE['en'].replace('|gastric emptying','')

def is_claim(s,lang):
 if lang=='ko':return claims.is_claim_sentence(s,None,LEX,broad_outcome=BROAD,broad_drug=BROAD)
 if BROAD:return bool(re.search(en_lex.CLAIM_DRUG['en'],s,re.I) and re.search(EN_AE_BROAD,s,re.I))
 return bool(re.search(EN_DRUG_NARROW,s,re.I) and re.search(EN_AE_NARROW,s,re.I))

def certainty(s,lang):
 if lang!='ko':return en_lex.certainty(s,lang)
 c=claims.code_sentence(s,None,LEX,broad_outcome=True,broad_drug=True)  # filter is applied by is_claim; here: cues for any sentence passed in
 hits={k:0 for k in LEVEL_KEYS}
 for cue in c['cues']:
  if cue['category']:hits[MAP[cue['category']]]+=1
 hits['HEDGE']=len(c['hedges']);hits['_strength']=MAP.get(c['strength'],'NONE')
 hits['_direction']=c['direction'];hits['_attributed']=c['attributed']
 return hits

def strength(h):
 return h['_strength'] if '_strength' in h else en_lex.strength(h)

def matched_terms(s,lang):
 if lang!='ko':return en_lex.matched_terms(s,lang)
 found=claims.find_conditions(s,LEX,include_extra=True)
 return {k:found.get(v,[]) for k,v in CONDITION.items()}

def conditions(s,lang):
 if lang!='ko':return en_lex.conditions(s,lang)
 return {k:len(v) for k,v in matched_terms(s,lang).items()}

def digest():
 h=hashlib.sha256()
 h.update(YAML.read_bytes());h.update(en_lex.digest().encode());h.update(pathlib.Path(__file__).read_bytes())
 return h.hexdigest()

FROZEN=YAML.parent.parent/'dictionaries'/'lexicon_v3_frozen.json'
def check_frozen():
 en_lex.check_frozen()
 if not FROZEN.exists():raise SystemExit('v3 lexicon not frozen: run python scripts/lexicon_v3.py first')
 if json.loads(FROZEN.read_text(encoding='utf-8'))['sha256']!=digest():
  raise SystemExit('config/lexicon_ko.yaml or lexicon_v3.py changed after freezing; re-freeze deliberately and log it in docs/lexicon_changes.md')

if __name__=='__main__':
 FROZEN.parent.mkdir(exist_ok=True)
 FROZEN.write_text(json.dumps({'sha256':digest(),'ko':'config/lexicon_ko.yaml version %s'%LEX.data.get('version') if hasattr(LEX,'data') else 'config/lexicon_ko.yaml',
  'en':'dictionaries/lexicon_frozen.json (lexicon.py %s)'%en_lex.VERSION,'mapping':MAP,'conditions':CONDITION,
  'note':'frozen before the 2026-12-03 rerun; analysis.py refuses to run if this hash differs'},ensure_ascii=False,indent=1),encoding='utf-8')
 tests=[('위고비가 췌장염을 유발한다.','ko','DIRECT_CAUSAL'),('위고비는 췌장염을 유발하지 않는 것으로 나타났다.','ko','NO_ASSOCIATION'),
  ('세마글루타이드가 NAION 위험을 높일 수 있다는 분석이다.','ko','CAN_CAUSAL'),('위고비 사용과 자살 사고 사이에 연관성이 확인됐다.','ko','ASSOCIATION'),
  ('위고비가 췌장염을 유발한다면 처방을 줄여야 한다.','ko','NONE'),('Semaglutide was associated with an increased risk of NAION.','en','ASSOCIATION')]
 for s,l,want in tests:
  got=strength(certainty(s,l));print('OK ' if got==want else 'BAD',want,got,is_claim(s,l),s)
 print('frozen',FROZEN,digest()[:12])
