"""Step 6: RQ1-RQ3 on corpus/corpus_internal.json. Numbers -> ../results/*.json, figures -> ../results/fig_*.png.

Groups: abstract (paper abstract without background; Korean dictionary on the translation = main once
translate.py has run, English dictionary on the original = auxiliary), body (article body), title (article title).
Only collective tendencies are reported; no article is judged and no article is paired with a paper.

RQ1 certainty (bundles pooled). Unit = claim sentence (drug + side effect in one sentence, lexicon.is_claim).
  Share of claim sentences at each strength level (Adams 2017 order) and with a hedge, Wilson 95% CI,
  chi-square body vs title; per article: is the title stronger than the strongest claim in its body?
  Weighted log-odds with an informative Dirichlet prior (Monroe, Colaresi & Quinn 2008) title vs body tokens;
  Naive Bayes title vs body-claim-sentence accuracy (5-fold CV, balanced: one body claim sentence per article).
RQ2 conditions (per bundle). Unit = document: share with >=1 hit per condition category; paired body vs title
  per article (McNemar exact). Heatmap; PMI network of condition terms co-occurring in body sentences.
RQ3 delivery types (bundles pooled). X = TF-IDF of body tokens ONLY (no dictionary counts, no bundle labels);
  K-means k=2..8 by silhouette; LDA (4 topics) as the auxiliary check; cluster x bundle crosstab + Cramér's V
  to see whether clusters are only topics; dictionary rates are compared per cluster AFTER clustering.
"""
import json,pathlib,re,collections,math,random,itertools,datetime
import numpy as np
from scipy.stats import chi2_contingency,binomtest
from sklearn.feature_extraction.text import TfidfVectorizer,CountVectorizer
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.decomposition import LatentDirichletAllocation
from sklearn.naive_bayes import MultinomialNB
from sklearn.model_selection import StratifiedKFold,cross_val_score
import matplotlib;matplotlib.use('Agg');import matplotlib.ticker
import matplotlib.pyplot as plt
import networkx as nx
import os
import lexicon_v3 as lexicon  # 2026-12-03: Korean = config/lexicon_ko.yaml v3 (claims.py); English = lexicon.py
from textproc import tokens
from label_articles import TOPIC
from screen_articles import wilson
ROOT=pathlib.Path(__file__).parent;REPO=ROOT.parent;RES=REPO/'results';SEED=20261129
plt.rcParams.update({'font.family':'Malgun Gothic','axes.unicode_minus':False,'font.size':10,'axes.spines.top':False,'axes.spines.right':False,
 'axes.edgecolor':'#9c9c9c','axes.labelcolor':'#191919','xtick.color':'#666666','ytick.color':'#666666','figure.dpi':150})
SERIES=['#257de0','#f47230','#00b894']  # dataviz reference palette, slots 1-3 (all-pairs safe)
SEQ='Blues';TEXT='#191919';MUTED='#666666'
LEVELS=['DIRECT_CAUSAL','CAN_CAUSAL','ASSOCIATION','NO_ASSOCIATION','NONE']
LEVEL_KO={'DIRECT_CAUSAL':'직접 인과','CAN_CAUSAL':'가능성','ASSOCIATION':'연관','NO_ASSOCIATION':'무관·위험 증가 없음','NONE':'강도 표현 없음'}
RANK={'NONE':0,'NO_ASSOCIATION':0,'ASSOCIATION':1,'CAN_CAUSAL':2,'DIRECT_CAUSAL':3}
GROUP_KO={'abstract_en':'논문 초록(영어 사전, 보조)','abstract_ko':'논문 초록(번역·한국어 사전)','body':'기사 본문','title':'기사 제목'}
BUNDLE_KO={'NAION':'NAION','GASTROPARESIS':'위마비','PANCREATITIS':'췌장염','SUICIDALITY':'자살사고'}
COND_KO={'POPULATION':'대상','DOSE':'용량','DURATION':'기간','DESIGN':'설계','SAMPLE':'표본','LIMITATION':'한계'}
def units(C):
 """group -> list of (doc_id, bundles, [sentences], lang)"""
 g={'abstract_en':[(d['doc_id'],d['bundles'],d['sentences_en'],'en') for d in C['papers']],
    'body':[(d['doc_id'],d['bundles'],d['sentences_body'],'ko') for d in C['articles']],
    'title':[(d['doc_id'],d['bundles'],[d['title']],'ko') for d in C['articles']]}
 if C['papers'] and all(d['sentences_ko'] for d in C['papers']):g['abstract_ko']=[(d['doc_id'],d['bundles'],d['sentences_ko'],'ko') for d in C['papers']]
 return g
def share(k,n):return {'k':k,'n':n,'p':round(k/n,4) if n else None,'ci':wilson(k,n)}
# ---------------- RQ1 ----------------
def rq1(G):
 out={};levels_by_doc={}
 for g,U in G.items():
  cs=[];docs_with=0
  for did,b,ss,lang in U:
   claims=[s for s in ss if lexicon.is_claim(s,lang)]
   docs_with+=bool(claims)
   for s in claims:
    h=lexicon.certainty(s,lang);cs.append((did,lexicon.strength(h),h['HEDGE']>0))
  n=len(cs)
  out[g]={'documents':len(U),'sentences':sum(len(u[2]) for u in U),'claim_sentences':n,'documents_with_claim':docs_with,
   'level':{L:share(sum(x[1]==L for x in cs),n) for L in LEVELS},'hedge':share(sum(x[2] for x in cs),n),
   'documents_with_direct_causal':share(len({x[0] for x in cs if x[1]=='DIRECT_CAUSAL'}),docs_with)}
  levels_by_doc[g]=collections.defaultdict(list)
  for did,L,_ in cs:levels_by_doc[g][did].append(L)
 tab=[[out[g]['level'][L]['k'] for L in LEVELS] for g in ('body','title')]
 tab=[[a,b] for a,b in zip(*tab) if a+b>0];chi=chi2_contingency(np.array(tab).T)
 out['test_body_vs_title']={'chi2':round(chi[0],3),'dof':int(chi[2]),'p':float(chi[1])}
 # paired: title stronger than the strongest claim in its own body?
 pair=collections.Counter()
 for did,_,_,_ in G['title']:
  t=levels_by_doc["title"].get(did);b=levels_by_doc["body"].get(did) or []
  if not t:pair['title_no_claim']+=1;continue
  tr=max(RANK[x] for x in t);br=max((RANK[x] for x in b),default=0)
  pair['title_stronger' if tr>br else 'title_weaker' if tr<br else 'same']+=1
 out['paired_title_vs_body']=dict(pair)
 return out
def logodds(a_docs,b_docs,prior_docs,top=15):
 """Monroe et al. 2008 weighted log-odds, informative Dirichlet prior from all documents."""
 ca=collections.Counter(w for d in a_docs for w in d);cb=collections.Counter(w for d in b_docs for w in d);cp=collections.Counter(w for d in prior_docs for w in d)
 na,nb,n0=sum(ca.values()),sum(cb.values()),sum(cp.values());res=[]
 for w in set(ca)|set(cb):
  a0=cp[w]*500/n0+.01  # prior scaled to 500 pseudo-tokens
  la=math.log((ca[w]+a0)/(na+500-ca[w]-a0));lb=math.log((cb[w]+a0)/(nb+500-cb[w]-a0))
  var=1/(ca[w]+a0)+1/(cb[w]+a0);res.append((w,(la-lb)/math.sqrt(var),ca[w],cb[w]))
 res.sort(key=lambda x:-x[1])
 return {'title_side':[{'token':w,'z':round(z,2),'title':a,'body':b} for w,z,a,b in res[:top]],'body_side':[{'token':w,'z':round(z,2),'title':a,'body':b} for w,z,a,b in res[-top:][::-1]]}
def nb_title_body(C):
 rng=random.Random(SEED);X=[];y=[]
 for d in C['articles']:
  claims=[s for s in d['sentences_body'] if lexicon.is_claim(s,'ko')]
  if not claims or not lexicon.is_claim(d['title'],'ko'):continue
  X+=[' '.join(tokens(d['title'])),' '.join(tokens(rng.choice(claims)))];y+=[1,0]
 if len(set(y))<2:return None
 pipe=lambda:None
 cv=StratifiedKFold(5,shuffle=True,random_state=SEED);accs=[]
 for tr,te in cv.split(X,y):
  v=CountVectorizer(analyzer=lambda s:s.split());m=MultinomialNB().fit(v.fit_transform([X[i] for i in tr]),[y[i] for i in tr])
  accs.append(float((m.predict(v.transform([X[i] for i in te]))==np.array([y[i] for i in te])).mean()))
 return {'pairs':len(y)//2,'accuracy_mean':round(float(np.mean(accs)),3),'accuracy_sd':round(float(np.std(accs)),3),'chance':0.5}
# ---------------- RQ2 ----------------
def doc_conditions(ss,lang):
 c=collections.Counter()
 for s in ss:
  for k,v in lexicon.conditions(s,lang).items():c[k]+=v
 return c
def rq2(G):
 out={}
 for b in TOPIC:
  out[b]={}
  for g,U in G.items():
   D=[doc_conditions(ss,lang) for did,bb,ss,lang in U if b in bb]
   out[b][g]={'documents':len(D),**{k:share(sum(d[k]>0 for d in D),len(D)) for k in lexicon.CONDITION}}
 pooled={}
 for g,U in G.items():
  D=[doc_conditions(ss,lang) for did,bb,ss,lang in U];pooled[g]={'documents':len(D),**{k:share(sum(d[k]>0 for d in D),len(D)) for k in lexicon.CONDITION}}
 out['ALL']=pooled
 # paired body vs title (McNemar exact on discordant pairs)
 body={u[0]:doc_conditions(u[2],'ko') for u in G['body']};title={u[0]:doc_conditions(u[2],'ko') for u in G['title']};mc={}
 for k in lexicon.CONDITION:
  bo=sum(body[i][k]>0 and title[i][k]==0 for i in body);to=sum(title[i][k]>0 and body[i][k]==0 for i in body)
  mc[k]={'body_only':bo,'title_only':to,'both':sum(body[i][k]>0 and title[i][k]>0 for i in body),'p_exact':float(binomtest(min(bo,to),bo+to,.5).pvalue) if bo+to else None}
 out['paired_body_vs_title']=mc
 return out
def norm_term(t,cat=None):
 t=re.sub(r'\s+','',re.sub(r'\d+(?:[.,]\d+)*','#',t))
 if cat=='SAMPLE' and '#' in t:return '#명(표본 수)'
 return re.sub(r'(?:을|를|에따라)$','',t)
def pmi_network(C,min_count=3,top=30):
 terms=collections.Counter();pairs=collections.Counter();cat={};N=0
 for d in C['articles']:
  for s in d['sentences_body']:
   m=lexicon.matched_terms(s,'ko');ts=set()
   for k,v in m.items():
    for t in v:t=norm_term(t,k);ts.add(t);cat.setdefault(t,k)
   if not ts:continue
   N+=1;terms.update(ts);pairs.update(itertools.combinations(sorted(ts),2))
 edges=[]
 for (a,b),c in pairs.items():
  if c<min_count or cat[a]==cat[b] and False:continue
  pmi=math.log2(c*N/(terms[a]*terms[b]));edges.append((a,b,c,round(pmi,3)))
 edges=sorted([e for e in edges if e[3]>0],key=lambda e:(-e[3],-e[2]))[:top]
 return {'sentences_with_condition':N,'top_terms':[{'term':t,'category':cat[t],'sentences':c} for t,c in terms.most_common(25)],
  'edges':[{'a':a,'b':b,'count':c,'pmi':p,'cat_a':cat[a],'cat_b':cat[b]} for a,b,c,p in edges]}
# ---------------- RQ3 ----------------
def rq3(C):
 A=C['articles'];docs=[' '.join(tokens(' '.join(d['paragraphs']))) for d in A]
 tf=TfidfVectorizer(analyzer=lambda s:s.split(),min_df=3,max_df=.8,sublinear_tf=True);X=tf.fit_transform(docs)
 sil={}
 for k in range(2,9):
  km=KMeans(k,n_init=20,random_state=SEED).fit(X);sil[k]=round(float(silhouette_score(X,km.labels_,metric='cosine')),4)
 best=max(sil,key=sil.get);km=KMeans(best,n_init=20,random_state=SEED).fit(X);lab=km.labels_
 vocab=np.array(tf.get_feature_names_out())
 clusters=[]
 for c in range(best):
  idx=[i for i in range(len(A)) if lab[i]==c];top=vocab[np.argsort(-km.cluster_centers_[c])[:12]].tolist()
  cs=[(lexicon.strength(lexicon.certainty(s,'ko')),lexicon.certainty(s,'ko')['HEDGE']>0) for i in idx for s in A[i]['sentences_body'] if lexicon.is_claim(s,'ko')]
  cond={k:share(sum(doc_conditions(A[i]['sentences_body'],'ko')[k]>0 for i in idx),len(idx)) for k in lexicon.CONDITION}
  clusters.append({'cluster':c,'size':len(idx),'top_terms':top,'bundles':dict(collections.Counter(b for i in idx for b in A[i]['bundles'])),
   'claim_sentences':len(cs),'direct_causal':share(sum(x[0]=='DIRECT_CAUSAL' for x in cs),len(cs)),'hedge':share(sum(x[1] for x in cs),len(cs)),'conditions':cond,
   'title_examples':[A[i]['title'] for i in idx[:5]]})
 # crosstab cluster x primary bundle (first listed bundle; multi-bundle articles noted)
 prim=[d['bundles'][0] for d in A];bl=sorted(set(prim))
 ct=np.array([[sum(1 for i in range(len(A)) if lab[i]==c and prim[i]==b) for b in bl] for c in range(best)])
 chi=chi2_contingency(ct+0) if ct.shape[0]>1 and ct.shape[1]>1 else (0,1,0,0)
 V=math.sqrt(chi[0]/(ct.sum()*(min(ct.shape)-1))) if min(ct.shape)>1 else None
 cv=CountVectorizer(analyzer=lambda s:s.split(),min_df=3,max_df=.8);Xc=cv.fit_transform(docs)
 lda=LatentDirichletAllocation(4,random_state=SEED,learning_method='batch',max_iter=50).fit(Xc);th=lda.transform(Xc).argmax(1)
 lv=np.array(cv.get_feature_names_out())
 lct=np.array([[sum(1 for i in range(len(A)) if th[i]==t and prim[i]==b) for b in bl] for t in range(4)])
 lchi=chi2_contingency(lct[lct.sum(1)>0]);LV=math.sqrt(lchi[0]/(lct.sum()*(min(lct[lct.sum(1)>0].shape)-1)))
 # sensitivity: remove the topic effect (subtract each primary bundle's mean TF-IDF vector), then cluster again,
 # so that what is left can only be a delivery style shared across bundles
 from sklearn.preprocessing import normalize
 Xd=X.toarray().copy()
 for b in bl:
  m=np.array(prim)==b;Xd[m]-=Xd[m].mean(0)
 Xr=normalize(Xd);rsil={}
 for k in range(2,7):
  kr=KMeans(k,n_init=20,random_state=SEED).fit(Xr);rsil[k]=round(float(silhouette_score(Xr,kr.labels_)),4)
 rb=max(rsil,key=rsil.get);kr=KMeans(rb,n_init=20,random_state=SEED).fit(Xr);rl=kr.labels_
 rct=np.array([[sum(1 for i in range(len(A)) if rl[i]==c and prim[i]==b) for b in bl] for c in range(rb)])
 rchi=chi2_contingency(rct);RV=math.sqrt(rchi[0]/(rct.sum()*(min(rct.shape)-1)))
 resid=[]
 for c in range(rb):
  idx=[i for i in range(len(A)) if rl[i]==c]
  cs=[(lexicon.strength(lexicon.certainty(s,'ko')),lexicon.certainty(s,'ko')['HEDGE']>0) for i in idx for s in A[i]['sentences_body'] if lexicon.is_claim(s,'ko')]
  resid.append({'cluster':c,'size':len(idx),'top_terms':vocab[np.argsort(-kr.cluster_centers_[c])[:12]].tolist(),'bundles':dict(collections.Counter(prim[i] for i in idx)),
   'claim_sentences':len(cs),'direct_causal':share(sum(x[0]=='DIRECT_CAUSAL' for x in cs),len(cs)),'hedge':share(sum(x[1] for x in cs),len(cs)),
   'conditions':{k:share(sum(doc_conditions(A[i]['sentences_body'],'ko')[k]>0 for i in idx),len(idx)) for k in lexicon.CONDITION},'title_examples':[A[i]['title'] for i in idx[:5]]})
 return {'n_articles':len(A),'features':int(X.shape[1]),'silhouette_by_k':sil,'best_k':best,'clusters':clusters,
  'crosstab_cluster_x_bundle':{'bundles':bl,'table':ct.tolist(),'cramers_v':round(V,3) if V is not None else None,'p':float(chi[1])},
  'topic_removed':{'silhouette_by_k':rsil,'best_k':rb,'clusters':resid,'crosstab':rct.tolist(),'cramers_v':round(RV,3),'p':float(rchi[1])},
  'multi_bundle_articles':sum(len(d['bundles'])>1 for d in A),
  'lda':{'topics':[lv[np.argsort(-lda.components_[t])[:10]].tolist() for t in range(4)],'crosstab_topic_x_bundle':lct.tolist(),'cramers_v':round(LV,3)}},lab
# ---------------- figures ----------------
def fig_rq1(r,path):
 groups=[g for g in ('abstract_ko','abstract_en','body','title') if g in r];fig,ax=plt.subplots(figsize=(7.2,3.8))
 y=np.arange(len(LEVELS[:4]));h=.8/len(groups)
 for j,g in enumerate(groups):
  vals=[r[g]['level'][L]['p'] or 0 for L in LEVELS[:4]];err=np.array([[v-r[g]['level'][L]['ci'][0],r[g]['level'][L]['ci'][1]-v] if r[g]['level'][L]['ci'][0] is not None else [0,0] for v,L in zip(vals,LEVELS[:4])]).T
  ax.barh(y+j*h,vals,h*.92,color=SERIES[j%3],xerr=err,error_kw={'ecolor':MUTED,'elinewidth':.8,'capsize':2},label=f"{GROUP_KO[g]} (주장 문장 {r[g]['claim_sentences']})")
  for yy,v,L in zip(y+j*h,vals,LEVELS[:4]):ax.text((r[g]['level'][L]['ci'][1] or v)+.006,yy,f'{v:.0%}',va='center',fontsize=8,color=TEXT)
 ax.set_yticks(y+h*(len(groups)-1)/2,[LEVEL_KO[L] for L in LEVELS[:4]]);ax.invert_yaxis();ax.set_xlabel('주장 문장 중 비율 (95% Wilson CI)')
 ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0,decimals=0))
 ax.xaxis.grid(True,color='#e6e6e6',linewidth=.6);ax.set_axisbelow(True);ax.legend(frameon=False,fontsize=8,loc='lower right')
 ax.set_title('RQ1 집단별 인과 강도 표현 (부작용 묶음 통합, 잠정)',loc='left',fontsize=11,color=TEXT);fig.tight_layout();fig.savefig(path);plt.close(fig)
def fig_rq2(r,path):
 rows=[];labels=[]
 for b in list(TOPIC)+['ALL']:
  for g in ('abstract_en','body','title'):
   if g in r[b] and r[b][g]['documents']:rows.append([r[b][g][k]['p'] for k in lexicon.CONDITION]);labels.append(f"{BUNDLE_KO.get(b,'전체')} · {GROUP_KO[g].split('(')[0]} (n={r[b][g]['documents']})")
 M=np.array(rows,dtype=float);fig,ax=plt.subplots(figsize=(7.2,.32*len(rows)+1.4))
 im=ax.imshow(M,cmap=SEQ,vmin=0,vmax=1,aspect='auto')
 for i,j in itertools.product(range(M.shape[0]),range(M.shape[1])):ax.text(j,i,f'{M[i,j]:.0%}',ha='center',va='center',fontsize=7.5,color='white' if M[i,j]>.6 else TEXT)
 ax.set_xticks(range(len(lexicon.CONDITION)),[COND_KO[k] for k in lexicon.CONDITION]);ax.set_yticks(range(len(labels)),labels,fontsize=8)
 ax.tick_params(length=0);[s.set_visible(False) for s in ax.spines.values()]
 cb=fig.colorbar(im,ax=ax,fraction=.03,pad=.02);cb.set_label('조건 표현이 1회 이상 나온 문서 비율',fontsize=8);cb.outline.set_visible(False)
 ax.set_title('RQ2 묶음·집단별 적용 조건 표현 (잠정; 논문 초록은 영어 사전)',loc='left',fontsize=11,color=TEXT);fig.tight_layout();fig.savefig(path);plt.close(fig)
def fig_net(net,path):
 G=nx.Graph()
 for e in net['edges']:G.add_edge(e['a'],e['b'],w=e['pmi'],c=e['count'])
 if not G.number_of_edges():return
 cats=sorted({c for e in net['edges'] for c in (e['cat_a'],e['cat_b'])})
 col={c:'#'+'257de0 f47230 00b894 f2a600 ee7fac 6a4ce2'.split()[i] for i,c in enumerate(lexicon.CONDITION) if c in cats}
 catof={e[k]:e['cat_'+k] for e in net['edges'] for k in ('a','b')}
 pos=nx.spring_layout(G,seed=SEED,k=1.6,iterations=200);fig,ax=plt.subplots(figsize=(7.2,5.4))
 nx.draw_networkx_edges(G,pos,ax=ax,width=[.6+G[u][v]['c']/6 for u,v in G.edges()],edge_color='#c8c8c8')
 nx.draw_networkx_nodes(G,pos,ax=ax,node_size=120,node_color=[col[catof[n]] for n in G.nodes()],edgecolors='white',linewidths=1.5)
 nx.draw_networkx_labels(G,{n:(x,y+.045) for n,(x,y) in pos.items()},ax=ax,font_family='Malgun Gothic',font_size=7.5,font_color=TEXT,verticalalignment='bottom')
 for c in cats:ax.scatter([],[],color=col[c],label=COND_KO[c],s=40)
 ax.legend(frameon=False,fontsize=8,loc='lower left');ax.axis('off')
 ax.set_title('RQ2 기사 본문 조건 표현 공기 네트워크 (PMI 상위 30, 잠정)',loc='left',fontsize=11,color=TEXT);fig.tight_layout();fig.savefig(path);plt.close(fig)
if __name__=='__main__':
 lexicon.check_frozen()
 OUT=RES/'sensitivity_broad' if lexicon.BROAD else RES;OUT.mkdir(exist_ok=True)
 C=json.loads((REPO/'corpus'/'corpus_internal.json').read_text(encoding='utf-8'));man=json.loads((RES/'corpus_manifest.json').read_text(encoding='utf-8'))
 G=units(C)
 r1=rq1(G)
 r1['logodds_title_vs_body']=logodds([tokens(d['title']) for d in C['articles']],[tokens(s) for d in C['articles'] for s in d['sentences_body'] if lexicon.is_claim(s,'ko')],[tokens(s) for d in C['articles'] for s in d['sentences_body']+[d['title']]])
 r1['naive_bayes_title_vs_body']=nb_title_body(C)
 r2=rq2(G);r2['pmi_network']=pmi_network(C)
 r3,_=rq3(C)
 stamp={'run_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'lexicon_sha256':lexicon.digest(),'lexicon':'ko v3 (config/lexicon_ko.yaml) + en lexicon.py 1.1','claim_filter':'broad' if lexicon.BROAD else 'narrow','provisional':man['provisional'],
  'main_abstract_group':'abstract_ko' if 'abstract_ko' in G else 'abstract_en (translation pending; English dictionary)'}
 for name,obj in (('rq1_certainty',r1),('rq2_conditions',r2),('rq3_types',r3)):
  (OUT/f'{name}.json').write_text(json.dumps({**stamp,**obj},ensure_ascii=False,indent=1),encoding='utf-8')
 fig_rq1(r1,OUT/'fig_rq1_certainty.png');fig_rq2(r2,OUT/'fig_rq2_conditions.png');fig_net(r2['pmi_network'],OUT/'fig_rq2_pmi_network.png')
 for g in G:print('RQ1',g,r1[g]['documents'],'docs',r1[g]['claim_sentences'],'claims',{L:r1[g]['level'][L]['p'] for L in LEVELS},'hedge',r1[g]['hedge']['p'])
 print('RQ1 test',r1['test_body_vs_title'],'paired',r1['paired_title_vs_body'],'NB',r1['naive_bayes_title_vs_body'])
 print('RQ2 ALL',{g:{k:v['p'] for k,v in r2['ALL'][g].items() if k!='documents'} for g in G});print('RQ2 paired',r2['paired_body_vs_title'])
 print('RQ3 topic-removed',r3['topic_removed']['silhouette_by_k'],r3['topic_removed']['best_k'],'V',r3['topic_removed']['cramers_v'],[ (c['size'],c['bundles'],c['top_terms'][:6],c['direct_causal']['p'],c['hedge']['p']) for c in r3['topic_removed']['clusters']])
 print('RQ3 sil',r3['silhouette_by_k'],'best',r3['best_k'],'V',r3['crosstab_cluster_x_bundle'],'LDA V',r3['lda']['cramers_v'])
 for c in r3['clusters']:print(' C',c['cluster'],c['size'],c['bundles'],c['top_terms'][:8],'direct',c['direct_causal']['p'],'hedge',c['hedge']['p'])
