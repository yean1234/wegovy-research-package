"""Step 2: automatic screening of the full-period articles (topic fit + research report), classifier comparison.

Design (Notion '디벨롭 방향' §1, 2026-11-24):
- Clustering (LDA, K-means) is NOT used for screening: it separates topics, not "is this a research report".
- Ground truth = round-1 human codes (validation_codes.csv, 3 coders, majority vote; ties/unsure dropped):
  topic fit 81 (article, bundle) pairs, research report 80 articles. Round-1 used criteria v1, so the
  comparison measures agreement with v1 human judgement; v3 changes are reported as a limitation.
- Compared by repeated stratified 5-fold CV (10 repeats, seed 20261129):
    rule   label_articles.py rules (KFF topic rule; Pew trigger rule)  -- no training
    nb     multinomial Naive Bayes on Kiwi tokens of title+lead (+ rule-feature tokens)
    lr     logistic regression on TF-IDF of title+lead + rule numeric features
- Recall first: the screen keeps an article if the rule OR the LR (threshold chosen on out-of-fold
  probabilities for recall >= .90) says yes; false positives are removed by people (round-3/4 coding).
- Human check scope: every passing article + a random 40 of the excluded (seed fixed) to estimate misses.
Outputs: ../results/screening_metrics.json (numbers only), screened_internal.json (labels, no text),
         ../validation/round4_queue.json (ids, titles, urls; no body text).
"""
import json,pathlib,re,csv,collections,random,math,sys,datetime
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer,CountVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import MultinomialNB
from sklearn.model_selection import RepeatedStratifiedKFold
from scipy.sparse import hstack,csr_matrix
from label_articles import label,TOPIC
from textproc import tokens,article_parts
ROOT=pathlib.Path(__file__).parent;REPO=ROOT.parent;RES=REPO/'results';RES.mkdir(exist_ok=True)
SEED=20261129;END=datetime.date(2026,11,29)
CODES=REPO.parent/'validation_codes.csv'  # round-1 export (kept outside the repo: coder ids)
def wilson(k,n,z=1.96):
 if not n:return [None,None]
 p=k/n;d=1+z*z/n;c=(p+z*z/(2*n))/d;h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
 return [round(max(0,c-h),3),round(min(1,c+h),3)]
def prf(y,p):
 y=np.asarray(y);p=np.asarray(p);tp=int(((y==1)&(p==1)).sum());fp=int(((y==0)&(p==1)).sum());fn=int(((y==1)&(p==0)).sum());tn=int(((y==0)&(p==0)).sum())
 pr=tp/(tp+fp) if tp+fp else float('nan');rc=tp/(tp+fn) if tp+fn else float('nan')
 return {'tp':tp,'fp':fp,'fn':fn,'tn':tn,'precision':pr,'recall':rc,'f1':2*pr*rc/(pr+rc) if pr==pr and rc==rc and pr+rc else float('nan'),'accuracy':(tp+tn)/len(y),
  'precision_ci':wilson(tp,tp+fp),'recall_ci':wilson(tp,tp+fn)}
def majority(vals):
 c=collections.Counter(v for v in vals if v not in ('','unsure'))
 if not c:return None
 (a,n),*rest=c.most_common()
 return None if rest and rest[0][1]==n else a
def human_labels():
 sample=json.loads((REPO/'validation'/'sample.json').read_text(encoding='utf-8'))
 tgroup={x['id']:(x['article_id'],x['group']) for x in sample['v1_articles']}
 rows=list(csv.DictReader(open(CODES,encoding='utf-8-sig')))
 by=collections.defaultdict(list)
 for r in rows:by[(r['task'],r['item_id'])].append(r)
 topic={};research={}
 for (t,i),rs in by.items():
  if t=='T':
   m=majority([r['human_v'] for r in rs])
   if m:topic[tgroup[i]]=int(m=='yes')
  elif t=='R':
   m=majority(['research' if r['human_trig']=='research' else ('' if r['human_trig'] in ('','unsure') else 'other') for r in rs])
   if m:research[rs[0]['article_or_pmid']]=int(m=='research')
 return topic,research
def text_of(r):
 p=article_parts(r.get('title_verified') or r.get('title',''),r['body']);return p['title']+'\n'+p['lead']
def numeric(lab,g=None):
 if g:f=lab['bundle_fit'][g];return [float(f['in_headline_or_lead']),f['paragraph_share'],min(lab['eojeol'],2000)/2000]
 t=lab['trigger'];return [float(t['lead_research_cue']),t['research_paragraph_share'],float(bool(t['lead_other_cues'])),min(lab['eojeol'],2000)/2000]
def rule_tokens(num):return ' '.join(f'__f{i}_{int(v*4)}' for i,v in enumerate(num))
def cv_compare(texts,nums,y,rule_pred):
 y=np.array(y);out={'n':int(len(y)),'positives':int(y.sum()),'rule':prf(y,rule_pred)}
 rs=RepeatedStratifiedKFold(n_splits=5,n_repeats=10,random_state=SEED)
 scores={'nb':[],'lr':[]};oof=np.zeros((10,len(y)))
 for k,(tr,te) in enumerate(rs.split(texts,y)):
  rep=k//5
  cv=CountVectorizer(analyzer=lambda s:s.split());Xtr=cv.fit_transform([texts[i]+' '+rule_tokens(nums[i]) for i in tr]);Xte=cv.transform([texts[i]+' '+rule_tokens(nums[i]) for i in te])
  nb=MultinomialNB().fit(Xtr,y[tr]);scores['nb'].append(prf(y[te],nb.predict(Xte)))
  tf=TfidfVectorizer(analyzer=lambda s:s.split(),min_df=1,sublinear_tf=True);Ttr=tf.fit_transform([texts[i] for i in tr]);Tte=tf.transform([texts[i] for i in te])
  Ztr=hstack([Ttr,csr_matrix(np.array([nums[i] for i in tr])*3)]);Zte=hstack([Tte,csr_matrix(np.array([nums[i] for i in te])*3)])
  lr=LogisticRegression(C=2.0,class_weight='balanced',max_iter=2000).fit(Ztr,y[tr]);pp=lr.predict_proba(Zte)[:,1]
  oof[rep,te]=pp;scores['lr'].append(prf(y[te],(pp>=.5).astype(int)))
 for m in scores:
  out[m]={k:{'mean':float(np.nanmean([s[k] for s in scores[m]])),'sd':float(np.nanstd([s[k] for s in scores[m]]))} for k in ('precision','recall','f1','accuracy')}
 # recall-first threshold on mean out-of-fold probability
 mp=oof.mean(0);th=.5
 for t in np.arange(.5,.05,-.01):
  if prf(y,(mp>=t).astype(int))['recall']>=.90:th=float(round(t,2));break
 out['lr_recall_threshold']=th;out['lr_oof_at_threshold']=prf(y,(mp>=th).astype(int))
 out['rule_or_lr_oof']=prf(y,((mp>=th)|(np.array(rule_pred)==1)).astype(int))
 return out,th
def fit_lr(texts,nums,y):
 tf=TfidfVectorizer(analyzer=lambda s:s.split(),sublinear_tf=True);T=tf.fit_transform(texts)
 lr=LogisticRegression(C=2.0,class_weight='balanced',max_iter=2000).fit(hstack([T,csr_matrix(np.array(nums)*3)]),y)
 return lambda tx,nm:lr.predict_proba(hstack([tf.transform(tx),csr_matrix(np.array(nm)*3)]))[:,1]
if __name__=='__main__':
 rows={r['article_id']:r for r in json.loads((ROOT/'screening_internal.json').read_text(encoding='utf-8')) if r['crawl_status']=='body_extracted'}
 papers=[p for p in json.loads((REPO/'paper_dates.json').read_text(encoding='utf-8')) if p['selection_role']=='main' and p['side_effect'] in TOPIC]
 aliases=json.loads((ROOT/'paper_aliases.json').read_text(encoding='utf-8'))
 labs={i:label(r,papers,aliases) for i,r in rows.items()}
 tok={i:' '.join(tokens(text_of(r))) for i,r in rows.items()}
 topic_h,research_h=human_labels()
 # --- topic fit (article x bundle) ---
 tk=[k for k in topic_h if k[0] in labs and k[1] in labs[k[0]]['bundle_fit']]
 tm,tth=cv_compare([tok[a]+f' __bundle_{g}' for a,g in tk],[numeric(labs[a],g) for a,g in tk],[topic_h[k] for k in tk],[int(labs[a]['bundle_fit'][g]['fit']) for a,g in tk])
 # --- research report (article) ---
 rk=[a for a in research_h if a in labs]
 rm,rth=cv_compare([tok[a] for a in rk],[numeric(labs[a]) for a in rk],[research_h[a] for a in rk],[int(labs[a]['research_report']=='yes') for a in rk])
 f_topic=fit_lr([tok[a]+f' __bundle_{g}' for a,g in tk],[numeric(labs[a],g) for a,g in tk],[topic_h[k] for k in tk])
 f_res=fit_lr([tok[a] for a in rk],[numeric(labs[a]) for a in rk],[research_h[a] for a in rk])
 # --- apply to every live article (no near-duplicate, >=1 priority bundle term, >=100 eojeol, date in range) ---
 live=[i for i,l in labs.items() if not l['duplicate_of'] and l['exact_groups'] and l['eojeol']>=100 and l['published_date'] and '2021-01-01'<=l['published_date']<=str(END)]
 out=[]
 for i in live:
  l=labs[i];bund={}
  for g in l['exact_groups']:
   p=float(f_topic([tok[i]+f' __bundle_{g}'],[numeric(l,g)])[0])
   bund[g]={'rule':bool(l['bundle_fit'][g]['fit']),'lr_p':round(p,3),'pass':bool(l['bundle_fit'][g]['fit'] or p>=tth)}
  pr=float(f_res([tok[i]],[numeric(l)])[0]);rr=l['research_report']=='yes'
  out.append({'article_id':i,'title':l['title'],'url':l['url'],'published_date':l['published_date'],'eojeol':l['eojeol'],'bundles':bund,
   'research':{'rule':rr,'lr_p':round(pr,3),'pass':bool(rr or pr>=rth),'trigger_rule':l['trigger']['category']},
   'collection_paths':l['collection_paths'],'pass':any(b['pass'] for b in bund.values()) and bool(rr or pr>=rth)})
 passing=[x for x in out if x['pass']];excluded=[x for x in out if not x['pass']]
 rng=random.Random(SEED);miss_sample=rng.sample(excluded,min(40,len(excluded)))
 per={g:sum(1 for x in passing if x['bundles'].get(g,{}).get('pass')) for g in TOPIC}
 (ROOT/'screened_internal.json').write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
 q=[{'queue':'pass',**{k:x[k] for k in ('article_id','title','url','published_date')},'bundles':[g for g,b in x['bundles'].items() if b['pass']]} for x in passing]
 q+=[{'queue':'excluded_random',**{k:x[k] for k in ('article_id','title','url','published_date')},'bundles':list(x['bundles'])} for x in miss_sample]
 (REPO/'validation'/'round4_queue.json').write_text(json.dumps({'seed':SEED,'note':'all screened-in articles + random excluded sample; coders judge with criteria v3','items':q},ensure_ascii=False,indent=1),encoding='utf-8')
 metrics={'run_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'ground_truth':'round-1 human majority (criteria v1), 3 coders',
  'topic_fit':tm,'research_report':rm,
  'population':{'body_extracted':len(rows),'live_articles':len(live),'pass':len(passing),'pass_per_bundle':per,'excluded':len(excluded),'excluded_sample':len(miss_sample),
   'pass_by_rule_only':sum(1 for x in passing if x['research']['rule'] and any(b['rule'] for b in x['bundles'].values())),
   'research_rule_yes':sum(x['research']['rule'] for x in out),'research_pass':sum(x['research']['pass'] for x in out)}}
 (RES/'screening_metrics.json').write_text(json.dumps(metrics,ensure_ascii=False,indent=1,default=float),encoding='utf-8')
 f=lambda d:{k:(round(v,3) if isinstance(v,float) else v) for k,v in d.items() if k in('precision','recall','f1','accuracy','precision_ci','recall_ci')}
 for name,m in (('TOPIC',tm),('RESEARCH',rm)):
  print(name,'n',m['n'],'pos',m['positives']);print(' rule',f(m['rule']))
  for k in ('nb','lr'):print(' ',k,{a:round(b['mean'],3) for a,b in m[k].items()})
  print(' lr threshold',m['lr_recall_threshold'],f(m['lr_oof_at_threshold']));print(' rule|lr',f(m['rule_or_lr_oof']))
 print(json.dumps(metrics['population'],ensure_ascii=False))
