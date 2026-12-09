"""(2026-11-29 run, kept as executed; produced scripts/fullperiod_candidates.json. collect_fullperiod.py is the tested rewrite.)
Step 1 (2026-11 redesign): full-period news collection for the 4 priority bundles.

Design change (Notion '디벨롭 방향', 2026-11-24): the 90-day window is no longer a collection condition.
Every query is collected over 2021-01-01 .. END (collection day); the 30/90/180-day windows survive only
as a sensitivity label computed later.

Per query (collect_news.GROUPS, the same queries as the pilot and the window runs):
  1. Naver Search API (NAVER API HUB), sort=date, 100 per page, until an item is older than START.
  2. If the API stops at the 1,000-item cap before START, the period older than the oldest API item is
     filled with the Naver web search date-range endpoint in calendar-month chunks
     (collect_windows.web_window), so each chunk stays far below the web pagination limit.
Each row keeps collection_paths / query_windows / web_fallback_reason, as in collect_windows.py.
Output: fullperiod_candidates.json (URLs + search metadata only; bodies come from scrape step).
"""
import json,pathlib,datetime,sys,urllib.error
END=datetime.date.fromisoformat(sys.argv[1]) if len(sys.argv)>1 else datetime.date.today()
sys.argv=sys.argv[:1]  # collect_windows reads sys.argv[1] as its window length at import time
from collect_news import GROUPS
from collect_windows import env,api_window,web_window
ROOT=pathlib.Path(__file__).parent
PRIORITY=['NAION','GASTROPARESIS','PANCREATITIS','SUICIDALITY']
START=datetime.date(2021,1,1)
def months(s,e):
 cur=s
 while cur<=e:
  nxt=(cur.replace(day=28)+datetime.timedelta(days=4)).replace(day=1)
  yield cur,min(e,nxt-datetime.timedelta(days=1));cur=nxt
def oldest(rows):
 import email.utils
 return min(email.utils.parsedate_to_datetime(r['api_pubDate']).date() for r in rows) if rows else END
if __name__=='__main__':
 keys=env();log=[];by={}
 def add(r,g,q,path,win,why=''):
  x=by.setdefault(r['canonical_url'],{**r,'candidate_groups':[],'queries':[],'collection_paths':[],'query_windows':[]})
  for f,v in (('candidate_groups',g),('queries',q),('collection_paths',path),('query_windows',win)):
   if v not in x[f]:x[f].append(v)
  if why:x['web_fallback_reason']=why
 for g in PRIORITY:
  for q in GROUPS[g]:
   win=f'{START}~{END}';why='';rows=[];reached=False
   try:
    rows,reached=api_window(q,START,END,keys)
    for r in rows:add(r,g,q,'naver_api_fullperiod',win)
    why='' if reached else 'api_1000_cap_before_window_start'
   except urllib.error.HTTPError as ex:why=f'api_http_{ex.code}'
   log.append({'group':g,'query':q,'window':win,'path':'naver_api_fullperiod','rows':len(rows),'reached_window_start':reached,'oldest_api_item':str(oldest(rows)) if rows else None})
   print(g,q,'API',len(rows),'reached' if reached else why,flush=True)
   if reached:continue
   gap_end=oldest(rows) if rows else END  # include the oldest API day again: the cap may cut inside that day
   for s,e in months(START,gap_end):
    wr,pages=web_window(q,s,e)
    for r in wr:add(r,g,q,'naver_web_daterange_fullperiod',f'{s}~{e}',why)
    log.append({'group':g,'query':q,'window':f'{s}~{e}','path':'naver_web_daterange_fullperiod','reason':why,'rows':len(wr),'pages':pages})
    print(' ',g,q,s,e,'WEB',len(wr),'pages',pages,flush=True)
 stamp=datetime.datetime.now(datetime.timezone.utc).isoformat()
 (ROOT/'fullperiod_search_log.json').write_text(json.dumps({'start':str(START),'end':str(END),'run_at':stamp,'log':log},ensure_ascii=False,indent=1),encoding='utf-8')
 (ROOT/'fullperiod_candidates.json').write_text(json.dumps(list(by.values()),ensure_ascii=False,indent=1),encoding='utf-8')
 print('UNIQUE',len(by))
