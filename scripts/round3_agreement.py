"""Round-3 human codes (../validation_codes_round3.csv, exported 2026-12-03): inter-coder agreement and the list of
disagreements, with how build_corpus.py resolves each one (majority > team rules > computer rule).

Krippendorff's alpha, nominal, for every item coded by >=2 coders (Krippendorff 2011, 'Computing Krippendorff's
alpha-reliability'; coincidence-matrix form, missing values allowed). Percent agreement is printed next to it
because alpha is unstable when one category dominates (few items, prevalence close to 0 or 1).
Output: ../results/round3_agreement.json (no coder ids, no text beyond titles).
"""
import csv,collections,json,pathlib
from build_corpus import ROUND3_CSV,human_paper_codes
REPO=pathlib.Path(__file__).resolve().parent.parent;RES=REPO/'results'
def alpha(units):
 """units: list of lists of values (one list per item, >=2 non-empty values counted)."""
 o=collections.Counter()
 for vals in units:
  v=[x for x in vals if x not in ('',None)];m=len(v)
  if m<2:continue
  for i,a in enumerate(v):
   for j,b in enumerate(v):
    if i!=j:o[(a,b)]+=1/(m-1)
 n_c=collections.Counter()
 for (a,b),w in o.items():n_c[a]+=w
 n=sum(n_c.values())
 if n<=1:return None
 do=sum(w for (a,b),w in o.items() if a!=b)
 de=sum(n_c[a]*n_c[b] for a in n_c for b in n_c if a!=b)/(n-1)
 return None if de==0 else round(1-do/de,3)
def pct(units):
 u=[[x for x in v if x not in ('',None)] for v in units];u=[v for v in u if len(v)>=2]
 return {'items':len(u),'all_agree':sum(len(set(v))==1 for v in u)}
def decision(r):
 if r['q_a']=='no':return 'ineligible'
 if not r['q_b']:return ''
 if r['q_b']!='yes':return 'ineligible'
 return {'yes':'main','no':'background'}.get(r['q_c'],'')
if __name__=='__main__':
 rows=list(csv.DictReader(open(ROUND3_CSV,encoding='utf-8-sig')))
 P=collections.defaultdict(list);A=collections.defaultdict(list);T={}
 for r in rows:
  key=(r['pmid_or_article_id'],r['group']);T[key]=r['title']
  (P if r['task']=='P' else A)[key].append(r)
 out={'source':'validation_codes_round3.csv','rows':len(rows),'coders':len({r['coder'] for r in rows}),
  'papers':{'items':len(P),'items_2plus_coders':sum(len(v)>=2 for v in P.values())},
  'articles':{'items':len(A),'items_2plus_coders':sum(len(v)>=2 for v in A.values())}}
 for name,f in (('q_a_semaglutide_named',lambda r:r['q_a']),('q_b_side_effect_measured',lambda r:r['q_b']),('q_c_semaglutide_result',lambda r:r['q_c']),('decision_main_background_ineligible',decision)):
  u=[[f(r) for r in v] for v in P.values()];out['papers'][name]={'alpha':alpha(u),**pct(u)}
 for name,f in (('topic_main_vs_not',lambda r:'yes' if r['topic_raw']=='main' else ('no' if r['topic_raw'] else '')),('lead_study',lambda r:r['lead_study']),('research_report',lambda r:r['derived_research'])):
  u=[[f(r) for r in v] for v in A.values()];out['articles'][name]={'alpha':alpha(u),**pct(u)}
 # disagreements and their resolution
 H=human_paper_codes();dis=[]
 for k,v in P.items():
  d=[decision(r) for r in v if decision(r)]
  if len(set(d))>1:
   h=H.get(k);dis.append({'kind':'paper','id':k[0],'bundle':k[1],'title':T[k][:120],'votes':dict(collections.Counter(d)),
    'resolved_by':'majority' if h else 'computer rule (tie)','result':h['decision'] if h else None})
 for k,v in A.items():
  d=[r['derived_research'] for r in v if r['derived_research']];t=['yes' if r['topic_raw']=='main' else 'no' for r in v if r['topic_raw']]
  if len(set(d))>1 or len(set(t))>1:
   dis.append({'kind':'article','id':k[0],'bundle':k[1],'title':T[k][:120],'research_votes':dict(collections.Counter(d)),'topic_votes':dict(collections.Counter(t)),
    'rule':{'fit':v[0]['rule_fit_or_paper_priority'],'research':v[0]['rule_research']},'resolved_by':'computer rule (2 coders disagree)'})
 out['disagreements']=dis
 RES.mkdir(exist_ok=True);(RES/'round3_agreement.json').write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
 print(json.dumps({k:v for k,v in out.items() if k!='disagreements'},ensure_ascii=False,indent=1));print('disagreements',len(dis))
 for x in dis:print(' ',x['kind'],x['id'],x['bundle'],x.get('votes') or (x['research_votes'],x['topic_votes']),x['resolved_by'],x.get('result'),'|',x['title'][:60])
