"""Explainer figures for the 2026-12-03 Notion reports (dictionary report + post-crawl rerun report).
Reads results/*.json and the corpus; writes results/report_figs/*.png. Numbers only, no article text.
"""
import json,pathlib,collections
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
import claims
ROOT=pathlib.Path(__file__).parent;REPO=ROOT.parent;RES=REPO/'results';OUT=RES/'report_figs';OUT.mkdir(parents=True,exist_ok=True)
plt.rcParams.update({'font.family':'Malgun Gothic','axes.unicode_minus':False,'font.size':10,'axes.spines.top':False,'axes.spines.right':False,
 'axes.edgecolor':'#9c9c9c','axes.labelcolor':'#191919','xtick.color':'#666666','ytick.color':'#666666','figure.dpi':150})
BLUE,ORANGE,GREEN='#257de0','#f47230','#00b894';TEXT='#191919';MUTED='#666666';GRID='#e6e6e6'
def hbar(ax,labels,vals,color=BLUE,fmt='{:.0f}',xmax=None):
 y=range(len(labels))[::-1]
 ax.barh(list(y),vals,color=color,height=.6,edgecolor='white',linewidth=2)
 for yi,v in zip(y,vals):ax.text(v+(xmax or max(vals))*.01,yi,fmt.format(v),va='center',fontsize=9,color=TEXT)
 ax.set_yticks(list(y),labels);ax.xaxis.grid(True,color=GRID);ax.set_axisbelow(True)
 if xmax:ax.set_xlim(0,xmax)

def fig_rules():
 """How often each v3 rule changed a cue in article claim sentences (title + body)."""
 L=claims.load_lexicon();C=json.loads((REPO/'corpus'/'corpus_internal.json').read_text(encoding='utf-8'))
 rc=collections.Counter();n=0
 for a in C['articles']:
  for s in a['sentences_body']+[a['title']]:
   c=claims.code_sentence(s,None,L)
   if not c['is_claim']:continue
   n+=1
   for q in c['cues']:rc[q['rule'] or '']+=1
 names=[('','바뀌지 않음 (사전 범주 그대로)'),('modal','양태: \'~수 있다\' 등 → 가능성으로 낮춤'),('inquiry','탐구 서술: \'연관성을 분석했다\' → 세지 않음'),
  ('indirect_question','간접 의문: \'높이는지\' → 세지 않음'),('negated','부정: \'~지 않았다\' → 무관'),('negated+non_assertion','단정 유보: \'입증된 것은 아니다\' → 가능성'),
  ('inherited','따라가기: \'위험 증가와 연관되지 않았다\' → 무관'),('conditional','가정: \'~한다면\' → 세지 않음'),('contradicted','반박: \'~다더니 근거 없어\' → 무관'),('double_negation','이중 부정 → 가능성')]
 labels=[b for a,b in names];vals=[rc.get(a,0) for a,_ in names]
 fig,ax=plt.subplots(figsize=(8.6,4.2));hbar(ax,labels,vals,xmax=max(vals)*1.12)
 ax.set_xlabel(f'단서 수 (기사 제목·본문의 주장 문장 {n}개, 120건)',color=TEXT)
 ax.set_title('v3 규칙이 실제로 단서를 바꾼 횟수 (잠정)',loc='left',fontsize=11,color=TEXT);fig.tight_layout();fig.savefig(OUT/'dict_rule_counts.png');plt.close(fig)
 return dict(rc),n

def fig_alpha():
 A=json.loads((RES/'round3_agreement.json').read_text(encoding='utf-8'))
 rows=[('논문 ② 부작용을 결과로 쟀나',A['papers']['q_b_side_effect_measured']),('논문 ③ 세마글루타이드만의 결과',A['papers']['q_c_semaglutide_result']),
  ('논문 최종 판정 (주·배경·부적격)',A['papers']['decision_main_background_ineligible']),('기사 주제 (주인공인가)',A['articles']['topic_main_vs_not']),
  ('기사 리드에 특정 연구가 있나',A['articles']['lead_study']),('기사 연구 보도 여부',A['articles']['research_report'])]
 fig,ax=plt.subplots(figsize=(8.6,3.6));labels=[f"{r[0]}  (n={r[1]['items']})" for r in rows];vals=[r[1]['alpha'] for r in rows]
 hbar(ax,labels,vals,fmt='{:.2f}',xmax=1.08)
 for x,t in ((.667,'.667 잠정 허용'),(.8,'.80 권장')):
  ax.axvline(x,color=MUTED,linewidth=1,linestyle=(0,(3,3)));ax.text(x,len(rows)-.35,t,fontsize=8,color=MUTED,ha='center')
 ax.set_xlabel("Krippendorff α (1 = 완전 일치, 0 = 우연 수준)",color=TEXT)
 ax.set_title('3차 사람 판정: 코더끼리 얼마나 같았나',loc='left',fontsize=11,color=TEXT);fig.tight_layout();fig.savefig(OUT/'round3_alpha.png');plt.close(fig)

def fig_title_body():
 """Paired title vs body comparison, narrow (main) vs broad (sensitivity) claim filter."""
 def get(p):return json.loads(p.read_text(encoding='utf-8'))['paired_title_vs_body']
 N=get(RES/'rq1_certainty.json');B=get(RES/'sensitivity_broad'/'rq1_certainty.json')
 keys=[('title_stronger','제목이 더 셈'),('same','같음'),('title_weaker','제목이 더 약함'),('title_no_claim','제목에 주장 문장 없음')]
 fig,axes=plt.subplots(1,2,figsize=(9.2,3.4),sharex=True)
 for ax,(name,D) in zip(axes,(('좁은 필터 (주 분석)',N),('넓은 필터 (민감도)',B))):
  hbar(ax,[b for a,b in keys],[D[a] for a,_ in keys],color=BLUE if '좁은' in name else ORANGE,xmax=118)
  ax.set_title(name,loc='left',fontsize=10,color=TEXT)
 axes[0].set_xlabel('기사 수 (120건)',color=TEXT);axes[1].set_xlabel('기사 수 (120건)',color=TEXT)
 fig.suptitle('같은 기사의 제목 vs 본문에서 가장 센 문장',x=.01,ha='left',fontsize=11,color=TEXT);fig.tight_layout();fig.savefig(OUT/'title_vs_body_paired.png');plt.close(fig)

if __name__=='__main__':
 print(fig_rules());fig_alpha();fig_title_body();print('saved',OUT)
