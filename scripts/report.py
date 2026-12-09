"""Step 7: the 7 quantitative indicators (Notion '디벨롭 방향', 추가 질문) + the dictionary-precision queue (과제 3).

  python report.py queue   -> ../validation/dictionary_check_queue.json: 80 dictionary-hit claim sentences
                              (40 article, 40 abstract; seed fixed) for people to judge
                              "is this a claim sentence?" and "is the category right?"
  python report.py         -> ../results/metrics_summary.json and ../results/REPORT_ko.md
Indicators that need human input not yet collected are reported as pending, never estimated.
"""
import json,pathlib,random,sys,datetime
import lexicon_v3 as lexicon
ROOT=pathlib.Path(__file__).parent;REPO=ROOT.parent;RES=REPO/'results';SEED=20261129
def load(p):p=RES/p;return json.loads(p.read_text(encoding='utf-8')) if p.exists() else None
def queue():
 C=json.loads((REPO/'corpus'/'corpus_internal.json').read_text(encoding='utf-8'));rng=random.Random(SEED)
 art=[(d['doc_id'],s,'ko') for d in C['articles'] for s in d['sentences_body']+[d['title']] if lexicon.is_claim(s,'ko') and lexicon.strength(lexicon.certainty(s,'ko'))!='NONE']
 pap=[(d['doc_id'],s,'en') for d in C['papers'] for s in d['sentences_en'] if lexicon.is_claim(s,'en') and lexicon.strength(lexicon.certainty(s,'en'))!='NONE']
 items=rng.sample(art,min(40,len(art)))+rng.sample(pap,min(40,len(pap)));rng.shuffle(items)
 out=[{'id':f'D{i+1:03d}','doc_id':d,'lang':l,'sentence':s,'computer_level':lexicon.strength(lexicon.certainty(s,l)),
  'questions':{'is_claim':'약물이 부작용을 일으키는지/관련 있는지에 대한 주장 문장인가? (예/아니오)','level':'인과 강도: 직접 인과 / 가능성 / 연관 / 무관 / 없음'}} for i,(d,s,l) in enumerate(items)]
 (REPO/'validation'/'dictionary_check_queue.json').write_text(json.dumps({'seed':SEED,'lexicon_sha256':lexicon.digest(),'items':out},ensure_ascii=False,indent=1),encoding='utf-8')
 print('queue',len(out),'(article',sum(x['lang']=='ko' for x in out),', abstract',sum(x['lang']=='en' for x in out),')')
def summary():
 S=load('screening_metrics.json');M=load('corpus_manifest.json');R1=load('rq1_certainty.json');R2=load('rq2_conditions.json');R3=load('rq3_types.json');T=load('translation_check.json')
 dc=REPO/'validation'/'dictionary_check_codes.json';A=load('round3_agreement.json')
 pend='대기: 사람 판정 필요'
 ind={
  '1_krippendorff_alpha':{'round1':{'topic':.709,'research_report':.795,'paper_eligibility':-.217},
     'round3':({k:{q:v for q,v in A[k].items()} for k in ('papers','articles')} if A else pend),'dictionary':pend},
  '2_dictionary_precision':json.loads(dc.read_text(encoding='utf-8')) if dc.exists() else pend+' (validation/dictionary_check_queue.json 80문장)',
  '3_classifier_precision_recall':{t:{'rule':{k:round(S[t]['rule'][k],3) for k in ('precision','recall')},'naive_bayes':{k:round(S[t]['nb'][k]['mean'],3) for k in ('precision','recall')},
     'logistic_regression':{k:round(S[t]['lr'][k]['mean'],3) for k in ('precision','recall')},'rule_or_lr_recall_first':{k:round(S[t]['rule_or_lr_oof'][k],3) for k in ('precision','recall')},'n':S[t]['n']} for t in ('topic_fit','research_report')},
  '4_paper_flow':M['paper_flow'],
  '5_naive_bayes_title_vs_body':R1['naive_bayes_title_vs_body'],
  '6_kmeans_silhouette':{'by_k':R3['silhouette_by_k'],'best_k':R3['best_k'],'topic_removed_by_k':R3['topic_removed']['silhouette_by_k']},
  '7_translation_agreement':T['agreement'] if T else pend+' (번역기 확정 후 translate.py → translate.py check)'}
 out={'built_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'provisional':M['provisional'],'indicators':ind}
 (RES/'metrics_summary.json').write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
 return out
if __name__=='__main__':
 if sys.argv[1:]==['queue']:queue()
 else:print(json.dumps(summary(),ensure_ascii=False,indent=1)[:3000])
