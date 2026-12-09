"""Steps 3 + 5: merge human validation into the paper / article sets and build the analysis corpus.

Papers (one document per PMID; a paper in two bundles is listed in both, criteria v3 "묶음마다 따로"):
  label source, in order: round-3 human codes (validation/round3_codes.json; majority of coders who finished
  the item, ties -> rule) > computer pre-label (collect_papers_full.py). eligible = a&b, main = eligible & c.
  Analysis text = abstract without background/objective: structured abstracts drop BG_HEAD sections,
  unstructured abstracts drop the first `bg` sentences (human ④ answer, else the rule's estimate).
  Korean text = cached translation (translate.py) when present; otherwise the paper has English only.
Round-3 export (2026-12-03): ../validation_codes_round3.csv (kept outside the repo: coder ids) is read when present,
  in place of validation/round3_codes.json. Papers: task P rows (q_a/q_b/q_c/q_bg). Articles: task A rows (pilot 30),
  derived_topic / derived_research; a field counts as human only when both coders agree, otherwise the rule decides.
  2026-12-09: the 248-row export (P 153, A 95, all coding finished) replaces the 192-row one; the path can be set
  with ROUND3_CSV=<path>. One rule for papers and articles: human majority of the coders who answered, a tie ->
  the computer judgement, and for papers team rule T1 last (it overrides the vote, team rule 2026-12-03).
Team rule T1 (gastric motility is not gastroparesis) is applied after the human majority as an adjudication rule:
  a GASTROPARESIS paper that collect_papers_full.motility_only() flags is not eligible, whatever the vote.
Articles: screened set from screen_articles.py (provisional) unless human article codes exist
  (validation/round4_codes.json: {article_id: {"topic": {bundle: yes|no}, "research": yes|no}}), which override.
  Cap: at most CAP articles per bundle (Notion plan: 20-40 per bundle, cap 40), drawn with a fixed seed.
Groups for the RQs: paper_abstract (en, and ko when translated), article_body, article_title.
Outputs: ../corpus/corpus_internal.json (text; not distributed) and ../results/corpus_manifest.json (counts, ids).
"""
import json,pathlib,re,random,collections,datetime,sys
from collect_papers_full import BG_HEAD,sentences as sent_en,motility_only
import csv
from textproc import sentences_ko,article_parts
from label_articles import TOPIC
ROOT=pathlib.Path(__file__).parent;REPO=ROOT.parent;CORP=REPO/'corpus';RES=REPO/'results'
CORP.mkdir(exist_ok=True);RES.mkdir(exist_ok=True)
SEED=20261129;CAP=int(sys.argv[1]) if len(sys.argv)>1 else 40
def clean_title(t):
 """og:title often keeps HTML entities and a trailing outlet name (' - 언론사', ' | 언론사', '-섹션ㅣ언론사')."""
 import html
 t0=t=' '.join(html.unescape(html.unescape(t or '')).split())
 t=re.sub(r'\s*ㅣ\s*[^ㅣ|]{1,15}$','',t)
 if t!=t0:t=re.sub(r'-[가-힣]{1,4}$','',t)
 t=re.sub(r'\s+[-|]\s+[^-|]{1,25}$','',t).strip()
 return t or t0
import os
ROUND3_CSV=pathlib.Path(os.environ.get('ROUND3_CSV') or REPO.parent/'validation_codes_round3.csv')
def vote(values):
 """Majority of the coders who answered; None on a tie or with no answer (the computer decides then)."""
 c=collections.Counter(v for v in values if v).most_common()
 if not c or (len(c)>1 and c[0][1]==c[1][1]):return None
 return c[0][0]
def _csv_rows(task):
 if not ROUND3_CSV.exists():return []
 return [r for r in csv.DictReader(open(ROUND3_CSV,encoding='utf-8-sig')) if r['task']==task]
def human_paper_codes():
 by=collections.defaultdict(list)
 rows=_csv_rows('P')
 if rows:
  for r in rows:
   a={k:r['q_'+k] for k in ('a','b','c') if r['q_'+k]}
   if r['q_bg']!='':a['bg']=int(r['q_bg'])
   by[(r['pmid_or_article_id'],r['group'])].append(a)
 else:
  p=REPO/'validation'/'round3_codes.json'
  if not p.exists():return {}
  for d in json.loads(p.read_text(encoding='utf-8'))['docs']:
   for k,a in d['answers'].items():
    _,g,pm=k.split('-',2);by[(pm,g)].append(a)
 out={}
 for key,ans in by.items():
  done=[a for a in ans if a.get('a')=='no' or (a.get('b') and (a['b']!='yes' or a.get('c')))]
  if not done:continue
  dec=[('main' if a.get('c')=='yes' else 'background') if a.get('a')=='yes' and a.get('b')=='yes' else 'ineligible' for a in done]
  c=collections.Counter(dec).most_common()
  if len(c)>1 and c[0][1]==c[1][1]:continue  # tie -> fall back to the rule
  bgs=[a['bg'] for a in done if isinstance(a.get('bg'),int)]
  out[key]={'decision':c[0][0],'bg':max(set(bgs),key=bgs.count) if bgs else None,'coders':len(done),'votes':dict(collections.Counter(dec))}
 return out
def paper_docs():
 P=json.loads((REPO/'paper_candidates_full.json').read_text(encoding='utf-8'))
 H=human_paper_codes();tr=json.loads((CORP/'translations.json').read_text(encoding='utf-8')) if (CORP/'translations.json').exists() else {}
 docs=[];flow=collections.defaultdict(collections.Counter)
 for p in P['papers']:
  bundles={}
  for g,v in p['groups'].items():
   flow[g]['retrieved']+=1
   if p['auto_exclusion']:flow[g]['auto_excluded']+=1;continue
   r=v['rule'];h=H.get((p['pmid'],g))
   rule_dec=('main' if r['c']=='yes' else 'background') if r['a']=='yes' and r['b']=='yes' else 'ineligible'
   dec=h['decision'] if h else rule_dec
   if g=='GASTROPARESIS' and dec!='ineligible':
    body=[t for hh,t in p['sections'] if not re.match(BG_HEAD,hh,re.I)] if any(hh for hh,_ in p['sections']) else [t for _,t in p['sections']]
    if motility_only(p['title'],body):dec='ineligible';flow[g]['team_rule_T1_motility']+=1
   flow[g]['human_coded' if h else 'rule_only']+=1;flow[g][dec]+=1
   if h:flow[g]['rule_agrees_with_human']+=int(h['decision']==rule_dec)
   bundles[g]={'decision':dec,'source':'human_round3' if h else 'rule','bg':(h or {}).get('bg') if (h or {}).get('bg') is not None else r.get('bg')}
  main=[g for g,b in bundles.items() if b['decision']=='main']
  if not main:continue
  structured=any(h for h,_ in p['sections'])
  if structured:keep=[t for h,t in p['sections'] if not re.match(BG_HEAD,h,re.I)];dropped=[h for h,_ in p['sections'] if re.match(BG_HEAD,h,re.I)]
  else:
   ss=sent_en(' '.join(t for _,t in p['sections']));nbg=max((bundles[g]['bg'] or 0) for g in main);keep=[' '.join(ss[nbg:])];dropped=[f'first {nbg} sentences']
  en=[s for t in keep for s in sent_en(t)]
  docs.append({'doc_id':'P'+p['pmid'],'kind':'paper','pmid':p['pmid'],'title':p['title'],'journal':p['journal'],'date':p['electronic_publication_date'] or p['first_publication_date'],
   'bundles':main,'label_sources':{g:bundles[g]['source'] for g in main},'dropped_background':dropped,'sentences_en':en,
   'sentences_ko':[tr[s]['ko'] for s in en] if en and all(s in tr for s in en) else None})
 return docs,{g:dict(c) for g,c in flow.items()}
def article_docs():
 S=json.loads((ROOT/'screened_internal.json').read_text(encoding='utf-8'))
 hum=json.loads((REPO/'validation'/'round4_codes.json').read_text(encoding='utf-8')) if (REPO/'validation'/'round4_codes.json').exists() else {}
 pilot=collections.defaultdict(lambda:{'topic':collections.defaultdict(list),'research':[]})
 for r in _csv_rows('A'):
  if not r['derived_topic']:continue
  pilot[r['pmid_or_article_id']]['topic'][r['group']].append(r['derived_topic'])  # one row per coder and bundle
  pilot[r['pmid_or_article_id']]['research'].append((r['coder'],r['derived_research']))
 bodies={r['article_id']:r for r in json.loads((ROOT/'screening_internal.json').read_text(encoding='utf-8'))}
 chosen={}
 for x in S:
  h=hum.get(x['article_id']);pl=pilot.get(x['article_id'])
  if h:b=[g for g,v in h['topic'].items() if v=='yes'] if h.get('research')=='yes' else [];src='human'
  elif pl:  # round-3 articles: human majority per field; a tie (or no answer) -> the screen decides
   res_h=vote(list(dict(pl['research']).values()))   # one vote per coder (a coder has one row per bundle)
   research=(res_h=='yes') if res_h else x['research']['pass']
   b=[]
   for g,bv in x['bundles'].items():
    t_h=vote(pl['topic'].get(g,[]))
    if (t_h=='yes') if t_h else bv['pass']:b.append(g)
   b=b if research else []
   src='human_round3' if res_h and all(vote(pl['topic'].get(g,[])) for g in x['bundles']) else 'human_round3_partial'
  else:b=[g for g,v in x['bundles'].items() if v['pass']] if x['pass'] else [];src='screen'
  if b:chosen[x['article_id']]={'bundles':b,'source':src,'meta':x}
 rng=random.Random(SEED);keep=set();capped={}
 for g in TOPIC:
  ids=sorted(i for i,c in chosen.items() if g in c['bundles']);rng.shuffle(ids)
  already=[i for i in ids if i in keep];room=max(0,CAP-len(already))
  add=[i for i in ids if i not in keep][:room];keep|=set(add);capped[g]={'eligible':len(ids),'kept':len(already)+len(add)}
 docs=[]
 for i in sorted(keep):
  c=chosen[i];r=bodies[i];parts=article_parts(r.get('title_verified') or r.get('title',''),r['body'])
  title=clean_title(parts['title'])
  docs.append({'doc_id':i,'kind':'article','title':title,'date':c['meta']['published_date'],'url':c['meta']['url'],'bundles':[g for g in c['bundles']],
   'label_source':c['source'],'sentences_body':[s for p in parts['paragraphs'] for s in sentences_ko(p)],'paragraphs':parts['paragraphs']})
 return docs,capped,len(chosen)
if __name__=='__main__':
 pd,flow=paper_docs();ad,capped,nchosen=article_docs()
 (CORP/'corpus_internal.json').write_text(json.dumps({'papers':pd,'articles':ad},ensure_ascii=False,indent=1),encoding='utf-8')
 man={'built_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'cap_per_bundle':CAP,'seed':SEED,
  'paper_flow':flow,'papers_main':{g:sum(g in d['bundles'] for d in pd) for g in TOPIC},'papers_unique':len(pd),
  'papers_translated':sum(d['sentences_ko'] is not None for d in pd),
  'papers_label_source':dict(collections.Counter(s for d in pd for s in d['label_sources'].values())),
  'articles_screened_in':nchosen,'articles_per_bundle':capped,'articles_unique':len(ad),
  'articles_label_source':dict(collections.Counter(d['label_source'] for d in ad)),
  'article_ids':[d['doc_id'] for d in ad],'paper_pmids':[d['pmid'] for d in pd],
  'provisional':any(d['label_source']!='human' for d in ad) or any(s!='human_round3' for d in pd for s in d['label_sources'].values())}
 (RES/'corpus_manifest.json').write_text(json.dumps(man,ensure_ascii=False,indent=1),encoding='utf-8')
 print(json.dumps({k:v for k,v in man.items() if k not in ('article_ids','paper_pmids')},ensure_ascii=False,indent=1))
