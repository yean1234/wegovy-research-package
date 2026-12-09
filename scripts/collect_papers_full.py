"""Step 1b (2026-11 redesign): expand the paper group from 11 main papers to every eligible abstract.

Search (Notion '디벨롭 방향' §2): Europe PMC, MEDLINE records (SRC:MED, peer-reviewed), title/abstract contains
semaglutide (or a brand) AND the bundle's side-effect term, FIRST_PDATE 2021-01-01 .. END.
Automatic exclusion (recorded per record in `auto_exclusion`): no abstract; publication type that is not
primary research or a systematic review (narrative Review, Editorial, Comment, Letter, Erratum, News,
Retraction). Systematic reviews and meta-analyses stay: criteria v3 counts them as main analysis.

Computer pre-label = criteria v3 questions (Notion '판정 기준 v3', 2026-11-24), answered from the abstract only:
  a  semaglutide / Wegovy / Ozempic / Rybelsus named in title or abstract
  b  the side effect is reported as a measured result: AE term appears outside background/objective sections
  c  a semaglutide-specific result: a non-background sentence names semaglutide together with the AE term,
     or the record is a semaglutide-only design (case report / title names semaglutide and no other GLP-1 drug)
  bg for unstructured abstracts: number of leading background/objective sentences (heuristic, see BG_CUE)
eligible = a and b; role = main if c else background. Human answers (validation round 3) override these
labels in build_corpus.py; the pre-labels are reported only to measure the rule.
Output: ../paper_candidates_full.json (with abstract sections; not distributed) and ../paper_candidates_full_meta.json (no abstract text).
"""
import json,pathlib,re,sys,time,urllib.parse,urllib.request,datetime,html as H
ROOT=pathlib.Path(__file__).parent;REPO=ROOT.parent
END=sys.argv[1] if len(sys.argv)>1 else datetime.date.today().isoformat()
UA={'User-Agent':'AcademicTextMining/1.0'}
DRUG=r'semaglutide|wegovy|ozempic|rybelsus'
TERM={  # Europe PMC query terms (as collect_papers.py) and the regex used on the abstract (criteria v3 '그 부작용')
 'NAION':('NAION OR "nonarteritic anterior ischemic optic neuropathy" OR "non-arteritic anterior ischemic optic neuropathy" OR "non-arteritic anterior ischaemic optic neuropathy" OR "ischemic optic neuropathy"',
          r'NAION|ischa?emic optic neuropath'),
 'GASTROPARESIS':('gastroparesis','gastroparesis'),
 'PANCREATITIS':('pancreatitis','pancreatitis'),
 'SUICIDALITY':('"suicidal ideation" OR suicidality OR suicide OR suicidal OR "self-harm"',r'suicid|self-harm|self-injur'),
}
EXCLUDE_TYPES=r'^(review|editorial|comment|letter|news|published erratum|retraction of publication|retracted publication|historical article|lecture|interview|biography)$'
KEEP_TYPES=r'systematic review|meta-analysis'
BG_HEAD=r'background|introduction|importance|objective|objectives|aim|aims|purpose|context|rationale|hypothesis'
BG_CUE=r'^(semaglutide|glp-1|glucagon|obesity|type 2 diabetes|the (use|prevalence|incidence)|there (is|are|have been)|recent(ly)?|although|despite|however, (the|little|data)|concerns?|reports?|we (aimed|sought|investigated whether|evaluated whether|assessed whether)|this (study|review) (aimed|aims|sought)|the (aim|objective|purpose) of)'
OTHER_GLP1=r'liraglutide|dulaglutide|exenatide|lixisenatide|tirzepatide|albiglutide|efpeglenatide'
def get(u):
 for k in range(4):
  try:
   with urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60) as r:return json.load(r)
  except Exception:
   if k==3:raise
   time.sleep(3)
def search(g):
 q=f'(TITLE_ABS:semaglutide OR TITLE_ABS:wegovy OR TITLE_ABS:ozempic OR TITLE_ABS:rybelsus) AND ({TERM[g][0]}) AND FIRST_PDATE:[2021-01-01 TO {END}] AND SRC:MED'
 out=[];cur='*'
 while True:
  d=get('https://www.ebi.ac.uk/europepmc/webservices/rest/search?'+urllib.parse.urlencode({'query':q,'format':'json','resultType':'core','pageSize':1000,'cursorMark':cur}))
  res=d['resultList']['result'];out+=res
  if not res or d.get('nextCursorMark') in (None,cur):break
  cur=d['nextCursorMark']
 return q,d.get('hitCount'),out
def sections(abs_html):
 """Split a Europe PMC abstract into [(heading, text)]. Structured abstracts use <h4>/<b> headings."""
 s=re.sub(r'<(sup|sub|i|em)>(.*?)</\1>',r'\2',abs_html or '')
 parts=re.split(r'<h4>(.*?)</h4>|<b>([^<]{2,60})</b>\s*:?',s)
 secs=[];head=''
 for i,p in enumerate(parts):
  if i%3==0:
   t=' '.join(H.unescape(re.sub('<[^>]+>',' ',p or '')).split())
   if t:secs.append([head,t])
  elif p:head=' '.join(H.unescape(p).split()).rstrip(':')
 if len(secs)==1 and not secs[0][0]:  # inline "BACKGROUND: ... METHODS: ..." style
  m=re.split(r'\b([A-Z][A-Z ,&/]{3,40}):\s',secs[0][1])
  if len(m)>3:secs=[[m[i].title(),m[i+1].strip()] for i in range(1,len(m)-1,2)]
 return secs
def sentences(t):
 return [x.strip() for x in re.split(r'(?<=[.!?])\s+(?=[A-Z0-9(\[])',t) if x.strip()]
# Team rule T1 (2026-12-03, docs/team_rules_20261203.md): a study that measured gastric emptying / gut motility /
# retained gastric content (the mechanism or a surrogate of gastroparesis) is not a GASTROPARESIS paper unless the
# title names gastroparesis. Applied to the computer label here and, as an adjudication rule, in build_corpus.py.
MOTILITY=r'gastric emptying|motility|gastric (?:retention|residu|content)|residual gastric|retained (?:gastric|food|solid)|scintigraph|breath test|transit time'
def motility_only(title,body):
 if re.search('gastroparesis',title,re.I):return False
 return bool(re.search(MOTILITY,title+' '+' '.join(body),re.I))
def prelabel(g,title,secs):
 pat=TERM[g][1];text=title+' '+' '.join(t for _,t in secs)
 a=bool(re.search(DRUG,text,re.I))
 structured=any(h for h,_ in secs)
 if structured:
  body=[t for h,t in secs if not re.match(BG_HEAD,h,re.I)];bg=None
 else:
  ss=sentences(' '.join(t for _,t in secs));bg=0
  for s in ss[:-1]:
   if re.match(BG_CUE,s,re.I) and not re.search(r'\b(we|this case|here)\b.*\b(report|present|describe|analy[sz]ed|included|identified)',s,re.I):bg+=1
   else:break
  body=ss[bg:]
 case=bool(re.search(r'case report|we (report|present|describe) a',text,re.I))
 # a case report's title names the event that happened to the patient (criteria v3 ②: "증례 보고에서 환자에게 생긴 경우")
 b=a and bool(re.search(pat,' '.join(body)+(' '+title if case else ''),re.I))
 sema_sent=any(re.search(DRUG,s,re.I) and re.search(pat,s,re.I) for t in body for s in sentences(t))
 only_sema=bool(re.search(DRUG,title,re.I)) and not re.search(OTHER_GLP1,text,re.I)
 c=b and (sema_sent or only_sema or case)
 if g=='GASTROPARESIS' and b and motility_only(title,body):b=False;c=False  # team rule T1 (2026-12-03)
 return {'a':'yes' if a else 'no','b':('yes' if b else 'bg') if a else None,'c':('yes' if c else 'no') if b else None,'bg':bg if (b and not structured) else None,'structured':structured}
if __name__=='__main__':
 rows={};audit=[]
 for g in TERM:
  q,hits,res=search(g);kept=0
  for e in res:
   pmid=e.get('pmid') or e.get('id');types=[t.lower() for t in e.get('pubTypeList',{}).get('pubType',[])]
   abs_=e.get('abstractText','');secs=sections(abs_)
   excl=''
   if not abs_.strip():excl='no_abstract'
   elif any(re.match(EXCLUDE_TYPES,t) for t in types) and not any(re.search(KEEP_TYPES,t) for t in types):excl='publication_type:'+'|'.join(types)
   title=' '.join(H.unescape(re.sub('<[^>]+>','',e.get('title',''))).split())
   ji=e.get('journalInfo',{})
   rec=rows.setdefault(pmid,{'pmid':pmid,'doi':e.get('doi',''),'title':title,'journal':ji.get('journal',{}).get('title',''),
    'first_publication_date':e.get('firstPublicationDate',''),'electronic_publication_date':e.get('electronicPublicationDate',''),
    'pub_types':types,'authors_first':(e.get('authorList',{}).get('author',[{}])[0] or {}).get('lastName',''),
    'sections':secs,'groups':{},'auto_exclusion':excl})
   rec['groups'][g]={'rule':prelabel(g,title,secs) if not excl else None}
   kept+=not excl
  audit.append({'group':g,'query':q,'hitCount':hits,'downloaded':len(res),'after_auto_exclusion':kept})
  print(g,'hits',hits,'downloaded',len(res),'kept',kept,flush=True)
 out={'end':END,'run_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'audit':audit,'papers':list(rows.values())}
 (REPO/'paper_candidates_full.json').write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
 # distributable copy without abstract text (README §7: abstracts are not redistributed)
 meta={**out,'papers':[{k:v for k,v in p.items() if k!='sections'} for p in out['papers']]}
 (REPO/'paper_candidates_full_meta.json').write_text(json.dumps(meta,ensure_ascii=False,indent=1),encoding='utf-8')
 for g in TERM:
  L=[p['groups'][g]['rule'] for p in rows.values() if g in p['groups'] and p['groups'][g]['rule']]
  print(g,'rule eligible',sum(x['b']=='yes' for x in L),'main',sum(x['c']=='yes' for x in L),'of',len(L))
