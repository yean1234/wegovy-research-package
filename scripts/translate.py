"""Step 5 (translation, slot only until the team fixes the engine): abstract sentences -> Korean, and the check.

Plan (Notion '디벨롭 방향' §5): one commercial engine, fixed before any RQ result is seen; store engine name,
date, source and target for every sentence. Engines (keys read from ../.env, never printed):
  DEEPL_API_KEY                     -> DeepL API (free keys end in ':fx' and use api-free.deepl.com)
  NCP_PAPAGO_KEY_ID + NCP_PAPAGO_KEY -> Papago NMT on NAVER Cloud (papago.apigw.ntruss.com)
usage:  python translate.py deepl|papago     translate every analysis sentence of the main papers (cached)
        python translate.py check            translation check: 40 abstract sentences with a certainty cue;
                                             English-dictionary level on the original vs Korean-dictionary level
                                             on the translation -> agreement rate (results/translation_check.json)
Translations go to ../corpus/translations.json {english sentence: {ko, engine, date}}; build_corpus.py picks them up.
"""
import json,pathlib,sys,urllib.request,urllib.parse,datetime,random,time
from collect_windows import env
import lexicon
ROOT=pathlib.Path(__file__).parent;REPO=ROOT.parent;CACHE=REPO/'corpus'/'translations.json'
def deepl(texts,key):
 host='api-free.deepl.com' if key.endswith(':fx') else 'api.deepl.com'
 body=urllib.parse.urlencode([('text',t) for t in texts]+[('source_lang','EN'),('target_lang','KO')]).encode()
 req=urllib.request.Request(f'https://{host}/v2/translate',data=body,headers={'Authorization':'DeepL-Auth-Key '+key})
 with urllib.request.urlopen(req,timeout=60) as r:return [x['text'] for x in json.load(r)['translations']]
def papago(texts,kid,key):
 out=[]
 for t in texts:
  req=urllib.request.Request('https://papago.apigw.ntruss.com/nmt/v1/translation',data=urllib.parse.urlencode({'source':'en','target':'ko','text':t}).encode(),
   headers={'X-NCP-APIGW-API-KEY-ID':kid,'X-NCP-APIGW-API-KEY':key})
  with urllib.request.urlopen(req,timeout=60) as r:out.append(json.load(r)['message']['result']['translatedText'])
  time.sleep(.1)
 return out
def run(engine):
 k=env();cache=json.loads(CACHE.read_text(encoding='utf-8')) if CACHE.exists() else {}
 used={v['engine'] for v in cache.values()}
 if used and used!={engine}:raise SystemExit(f'cache already uses {used}; one engine only (plan §5)')
 if engine=='deepl' and not k.get('DEEPL_API_KEY'):raise SystemExit('DEEPL_API_KEY missing in .env')
 if engine=='papago' and not (k.get('NCP_PAPAGO_KEY_ID') and k.get('NCP_PAPAGO_KEY')):raise SystemExit('NCP_PAPAGO_KEY_ID / NCP_PAPAGO_KEY missing in .env')
 C=json.loads((REPO/'corpus'/'corpus_internal.json').read_text(encoding='utf-8'))
 todo=sorted({s for d in C['papers'] for s in d['sentences_en'] if s not in cache})
 print('to translate',len(todo))
 for i in range(0,len(todo),40):
  chunk=todo[i:i+40]
  ko=deepl(chunk,k['DEEPL_API_KEY']) if engine=='deepl' else papago(chunk,k['NCP_PAPAGO_KEY_ID'],k['NCP_PAPAGO_KEY'])
  stamp=datetime.date.today().isoformat()
  for s,t in zip(chunk,ko):cache[s]={'ko':t,'engine':engine,'date':stamp}
  CACHE.write_text(json.dumps(cache,ensure_ascii=False,indent=1),encoding='utf-8')
 print('cached',len(cache),'-> rerun build_corpus.py, then translate.py check')
def check():
 lexicon.check_frozen()
 cache=json.loads(CACHE.read_text(encoding='utf-8')) if CACHE.exists() else {}
 if not cache:raise SystemExit('no translations yet: run translate.py deepl|papago first')
 cand=[s for s in cache if lexicon.strength(lexicon.certainty(s,'en'))!='NONE']
 rng=random.Random(20261129);sample=rng.sample(cand,min(40,len(cand)))
 rows=[{'en':s,'ko':cache[s]['ko'],'level_en':lexicon.strength(lexicon.certainty(s,'en')),'level_ko':lexicon.strength(lexicon.certainty(cache[s]['ko'],'ko'))} for s in sample]
 agree=sum(r['level_en']==r['level_ko'] for r in rows)
 out={'engine':sorted({v['engine'] for v in cache.values()}),'n':len(rows),'agreement':agree/len(rows) if rows else None,'rows':rows}
 (REPO/'results'/'translation_check.json').write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
 print('agreement',agree,'/',len(rows));[print(r['level_en'],'->',r['level_ko'],'|',r['en'][:70],'|',r['ko'][:50]) for r in rows if r['level_en']!=r['level_ko']]
if __name__=='__main__':
 a=sys.argv[1] if len(sys.argv)>1 else ''
 if a in ('deepl','papago'):run(a)
 elif a=='check':check()
 else:print(__doc__)
