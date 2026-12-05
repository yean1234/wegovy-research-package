"""Offline tests for the English-pivot pieces: claims_en.py, translate_articles.py (no models, no network)."""
import pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import claims_en as ce
import translate_articles as ta


def code(s, **kw):
    return ce.code_sentence(s, **kw)


def test_claim_filter_narrow_needs_drug_name_and_diagnosis():
    assert code('Semaglutide was associated with an increased risk of pancreatitis.')['is_claim']
    assert not code('Semaglutide reduced body weight by 15%.')['is_claim']                 # no adverse event
    assert not code('Pancreatitis is a known concern with incretin drugs.')['is_claim']    # no drug name
    lay = 'Obesity drugs may cause blindness.'
    assert not code(lay)['is_claim'] and code(lay, broad_drug=True, broad_outcome=True)['is_claim']


def test_strength_collapse_follows_the_korean_lexicon_categories():
    assert code('Semaglutide causes pancreatitis.')['strength'] == 'direct'
    assert code('Wegovy may increase the risk of NAION.')['strength'] == 'possible'
    assert code('Semaglutide was associated with an increased risk of pancreatitis.')['strength'] == 'association'
    assert code('Semaglutide was not associated with suicidal ideation.')['strength'] == 'none'
    assert code('Semaglutide users and pancreatitis cases were counted.')['strength'] is None
    assert ce.COLLAPSE == {6: 'direct', 5: 'possible', 4: 'possible', 3: 'association', 2: 'association', 1: 'none', 0: None}


def test_condition_lexicons():
    s = 'The study followed 16,827 patients aged 40 or older for 36 months; further research is needed.'
    up, ext = ce.conditions(s), ce.conditions_ext(s)
    assert up['population'] and up['population_specific'] and up['duration'] and up['sample_size'] and up['limitation']
    assert ext['population'] and ext['duration'] and ext['sample_size'] and ext['limitation']
    d = 'Patients received 2.4 mg weekly in a retrospective cohort study.'
    assert ce.conditions(d)['dose'] and ce.conditions(d)['design'] and ce.conditions_ext(d)['dose'] and ce.conditions_ext(d)['design']
    # the bare word 'patients' is a population cue only in the uploaded list, not in population_specific / extended
    assert ce.conditions(d)['population'] and not ce.conditions(d)['population_specific'] and not ce.conditions_ext(d)['population']
    # an age is not a duration
    assert not ce.conditions_ext('Adults 65 years or older were included.')['duration']


def test_terminology_constraint_replaces_names_before_translation():
    out = ta.constrain('위고비 맞고 췌장염 위험 9배, 위 마비도… 오젬픽·세마글루타이드')
    for term in ('Wegovy', 'pancreatitis', 'gastroparesis', 'Ozempic', 'semaglutide'):
        assert term in out
    for ko in ('위고비', '췌장염', '마비', '오젬', '픽', '세마글루'):
        assert ko not in out
    assert 'acute pancreatitis' in ta.constrain('급성 췌장염')


def test_clean_title_drops_outlet_and_tag_but_keeps_hyphenated_terms():
    assert ta.clean_title('[단독] 위고비 GLP-1 계열, 실명 위험 2배 - 코메디닷컴') == '위고비 GLP-1 계열, 실명 위험 2배'
    assert ta.clean_title('위고비, 췌장염 위험 9배 | 연합뉴스') == '위고비, 췌장염 위험 9배'
    assert ta.clean_title('위고비 &quot;자살 충동과 무관&quot;') == '위고비 "자살 충동과 무관"'
