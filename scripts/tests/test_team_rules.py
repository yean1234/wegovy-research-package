"""Team rules T1-T3 (docs/team_rules_20261203.md) on synthetic articles and abstracts. No network, no data files."""
import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import label_articles as L
from collect_papers_full import motility_only,prelabel

def art(title,paras,groups=('GASTROPARESIS',)):
    body='\n'.join(paras)+'\n'+'\n'.join(['위고비는 체중 감량 효과로 많이 쓰인다. 전문가들은 주의를 당부했다.']*30)
    return {'article_id':'Atest','title':title,'body':body,'url':'u','published_at':'2024-07-04','crawl_status':'body_extracted','exact_groups':list(groups)}

def lab(r):return L.label(r,[],{})

def test_t1_motility_headline_is_not_gastroparesis():
    r=art('위고비, 위 배출 속도 늦춘다…연구',['위고비가 위 배출을 늦춘다는 연구 결과가 나왔다. 위마비 우려도 나온다.'])
    assert lab(r)['bundle_fit']['GASTROPARESIS']['fit'] is False

def test_t1_gastroparesis_headline_stays():
    r=art('위고비 복용자 위마비 위험 높아…연구',['위고비 복용자에서 위마비 진단이 늘었다는 연구 결과가 나왔다.'])
    assert lab(r)['bundle_fit']['GASTROPARESIS']['fit'] is True

def test_t2_regulator_headline_is_not_research():
    r=art('식약처, 위고비 췌장염 주의 당부…허가사항 변경',['식약처는 JAMA에 실린 연구를 근거로 들었다. 연구팀은 위험이 2배라고 밝혔다.'],('PANCREATITIS',))
    assert lab(r)['research_report']=='no'

def test_t2_regulator_database_is_a_data_source():
    r=art('위고비 췌장염 위험 2배…연구',['미국 FDA 이상사례 보고 자료를 분석한 연구 결과 위험이 2배 높았다.'],('PANCREATITIS',))
    assert L.agency_action(r['title']+'\n'+r['body'][:80]) is False
    assert lab(r)['research_report']=='yes'

def test_t3_generic_cue_with_figure_is_research():
    assert L.research_cue('연구에 따르면 위고비 복용자의 시신경병증 위험은 4배 높았다.')

def test_t3_generic_cue_without_figure_is_not_specific():
    assert not L.research_cue('연구에 따르면 비만은 여러 질환의 원인이다.')

def test_t3_announcement_counts():
    assert L.research_cue('위고비가 실명 위험을 높인다는 연구 결과가 나왔다.')

def test_outlet_name_is_not_a_journal():
    r=art('기적의 비만약 위고비 출시…식약처 오남용 경고 - 시사저널e',['식약처는 오남용을 경고했다.'],('PANCREATITIS',))
    assert lab(r)['trigger']['title_specific_study'] is False

def test_t1_paper_motility_only():
    assert motility_only('Gastric emptying after semaglutide: a scintigraphy study',['Gastric emptying was delayed; gastroparesis was suspected in 2.'])
    assert not motility_only('Semaglutide-induced gastroparesis: a case report',['Gastric emptying scintigraphy confirmed gastroparesis.'])
    out=prelabel('GASTROPARESIS','Wireless motility capsule in semaglutide users',[['Results','Semaglutide users with gastroparesis had longer gastric transit time.']])
    assert out['b']=='bg'
