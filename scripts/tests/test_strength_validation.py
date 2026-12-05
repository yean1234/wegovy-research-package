"""Short-form strength validation: effect-measure rule, sampler strata, scorer, page template.

No network and no article text: every sentence here is invented.
    python -m pytest scripts/tests/test_strength_validation.py -q
"""
import csv
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import claims as C
import claims_en as E
import score_strength_validation as S

REPO = pathlib.Path(__file__).resolve().parents[2]
LEX = C.load_lexicon()


# ---------------------------------------------------------------- effect-measure rule (claims_en)
@pytest.mark.parametrize('sentence,form', [
    ('Semaglutide users had a 4.28-fold risk of NAION.', 'nfold'),
    ('The incidence of pancreatitis was three times that of controls on semaglutide.', 'nfold'),
    ('The hazard ratio for NAION among semaglutide users was 4.28 (95% CI 1.62-11.29).', 'ratio'),
    ('For NAION with semaglutide, OR 2.1 was estimated.', 'ratio'),
    ('The semaglutide dose was doubled after four weeks in patients with pancreatitis.', None),
    ('Semaglutide is injected once weekly in patients with a history of pancreatitis.', None),
])
def test_effect_measure_detection(sentence, form):
    assert E.effect_measure(sentence) == form


def test_rule_is_off_by_default_and_only_fills_sentences_without_a_cue():
    s = 'Semaglutide users had a 4.28-fold risk of NAION.'
    off, on = E.code_sentence(s), E.code_sentence(s, effect_measure_rule=True)
    assert off['is_claim'] and off['strength'] is None and not off['by_effect_measure_rule']
    assert on['strength'] == 'association' and on['by_effect_measure_rule']
    strong = E.code_sentence('Semaglutide increases the risk of NAION ninefold.', effect_measure_rule=True)
    assert strong['strength'] == 'direct' and not strong['by_effect_measure_rule']
    only_ratio = E.code_sentence(s, effect_measure_rule=True, forms=('ratio',))
    assert only_ratio['strength'] is None


# ---------------------------------------------------------------- sampler
def test_strata_and_views():
    M = pytest.importorskip('make_strength_validation_sample')   # imports analyze_rq_en (scipy)
    ko = M.ko_view('위고비는 췌장염 위험을 높인다.', LEX)
    en = M.en_view('Wegovy increases the risk of pancreatitis.')
    assert ko['strength'] == 'direct' and en['strength'] == 'direct'
    assert M.stratum_of('body', ko, en) == 'direct'
    en2 = M.en_view('Semaglutide users had a 4.28-fold risk of NAION.')
    assert en2['effect_measure'] == 'nfold' and en2['strength'] is None and en2['strength_with_rule'] == 'association'
    assert M.stratum_of('abstract', None, en2) == 'effect_measure'
    en3 = M.en_view('Semaglutide increases the risk of NAION ninefold.')
    assert en3['effect_measure'] is None                           # a cue is present: the rule has nothing to fill
    assert M.stratum_of('abstract', None, en3) == 'direct'
    ko4, en4 = M.ko_view('비만약 맞으면 실명할 수 있다', LEX), M.en_view('Obesity drugs can cause blindness.')
    assert M.stratum_of('title', ko4, en4) == 'broad_only'
    assert M.stratum_of('body', M.ko_view('위고비 가격은 37만원이다.', LEX), M.en_view('Wegovy costs 370,000 won.')) is None


def test_build_assigns_and_weights():
    M = pytest.importorskip('make_strength_validation_sample')
    units = []
    for i in range(12):
        units.append({'group': 'body', 'doc_id': f'A{i}', 'lang': 'ko', 'sentence': f'위고비는 췌장염 위험을 높인다 ({i}).', 'text_en': f'Wegovy increases the risk of pancreatitis ({i}).',
                      'prev': '', 'next': '', 'doc_title': ''})
        units.append({'group': 'abstract', 'doc_id': f'P{i}', 'lang': 'en', 'sentence': f'The hazard ratio for pancreatitis with semaglutide was 2.{i}.',
                      'text_en': f'The hazard ratio for pancreatitis with semaglutide was 2.{i}.', 'prev': '', 'next': '', 'doc_title': ''})
    items, pool = M.build(units, LEX, per_stratum=5)
    assert pool == {'body': {'direct': 12}, 'abstract': {'effect_measure': 12}}
    assert len(items) == 10 and all(it['stratum_pool'] == 12 and it['stratum_n'] == 5 for it in items)
    assert {it['assign'] for it in items} <= {0, 1, 2, 3} and any(it['assign'] == 0 for it in items)
    a = next(it for it in items if it['group'] == 'abstract')
    assert a['ko'] is None and a['en']['effect_measure'] == 'ratio' and a['bundles'][0]['code'] == 'PANCREATITIS'
    assert len({it['id'] for it in items}) == 10


# ---------------------------------------------------------------- scorer
HEAD = ['round', 'task', 'item_id', 'group', 'lang', 'doc_id', 'stratum', 'stratum_pool', 'stratum_n', 'assign', 'coder', 'coder_slot', 'q_rel', 'q_strength',
        'low_confidence', 'note', 'human_label', 'ko_is_claim', 'ko_strength', 'ko_broad_is_claim', 'ko_broad_strength', 'ko_question',
        'en_is_claim', 'en_strength', 'en_broad_is_claim', 'en_broad_strength', 'en_effect_measure', 'en_strength_with_rule']


def row(item, group, stratum, coder, rel, st='', ko=None, en=('yes', ''), em='', pool=10):
    r = dict.fromkeys(HEAD, '')
    r.update(round='4s', task='S', item_id=item, group=group, lang='en' if group == 'abstract' else 'ko', stratum=stratum, stratum_pool=pool, stratum_n=2,
             coder=coder, q_rel=rel, q_strength=st, en_is_claim=en[0], en_strength=en[1], en_broad_is_claim=en[0], en_broad_strength=en[1], en_effect_measure=em)
    if ko:
        r.update(ko_is_claim=ko[0], ko_strength=ko[1], ko_broad_is_claim=ko[0], ko_broad_strength=ko[1], ko_question='no')
    return r


def test_scorer(tmp_path):
    rows = [
        row('b1', 'body', 'direct', 'c1', 'yes', 'direct', ko=('yes', 'direct'), en=('yes', 'direct')),
        row('b1', 'body', 'direct', 'c2', 'yes', 'direct', ko=('yes', 'direct'), en=('yes', 'direct')),
        row('b2', 'body', 'direct', 'c1', 'yes', 'association', ko=('yes', 'direct'), en=('yes', 'association')),
        row('b2', 'body', 'direct', 'c2', 'yes', 'association', ko=('yes', 'direct'), en=('yes', 'association')),
        row('b3', 'body', 'uncoded', 'c1', 'norel', ko=('yes', ''), en=('yes', '')),
        row('a1', 'abstract', 'effect_measure', 'c1', 'yes', 'association', en=('yes', ''), em='ratio'),
        row('a1', 'abstract', 'effect_measure', 'c2', 'yes', 'association', en=('yes', ''), em='ratio'),
        row('a2', 'abstract', 'effect_measure', 'c1', 'yes', 'direct', en=('yes', ''), em='nfold'),
        row('a3', 'abstract', 'none', 'c1', 'yes', 'none', en=('yes', 'none')),
        row('a3', 'abstract', 'none', 'c2', 'off', en=('yes', 'none')),            # tie -> left out
        row('zz', 'abstract', 'none', 'c1', 'yes', '', en=('yes', 'none')),         # incomplete answer -> ignored
    ]
    p = tmp_path / 'codes.csv'
    with open(p, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, HEAD)
        w.writeheader()
        w.writerows(rows)
    res = S.main([str(p), '--out', str(tmp_path / 'out.json')])
    assert res['sentences'] == 6 and res['reference_ties_left_out'] == {'on': 1, 'label': 1}
    assert res['reliability']['strength (sentences where coders said yes)']['alpha'] == 1.0
    ko, en, rule = (res['ruler_vs_reference'][k]['label'] for k in ('ko', 'en', 'en_rule'))
    assert ko['n'] == 3 and ko['accuracy'] == round(2 / 3, 3)                       # the Korean ruler only sees article sentences
    assert ko['per_label']['direct']['precision'] == 0.5
    assert en['n'] == 5 and en['human_rows_by_computer_columns']['association']['no_statement'] == 1
    assert rule['human_rows_by_computer_columns']['association']['association'] == 2 and rule['human_rows_by_computer_columns']['direct']['association'] == 1
    em = res['effect_measure_rule']
    assert em['all']['n'] == 2 and em['all']['human_says_association'] == 0.5 and em['ratio']['human_says_association'] == 1.0
    assert em['nfold']['human_says_a_stronger_label'] == 1
    assert res['ruler_vs_reference_by_group']['ko']['abstract'] is None
    assert {d['item_id'] for d in res['disagreements']} == {'b2', 'a1', 'a2'}
    assert '"sentence"' not in (tmp_path / 'out.json').read_text(encoding='utf-8')     # numbers and ids only


# ---------------------------------------------------------------- page template
def test_template_matches_the_sampler_and_scorer():
    t = (REPO / 'validation' / 'site_template_strength.html').read_text(encoding='utf-8')
    assert '/*DATA*/' in t and '/*NOTION_URL*/' in t
    cols = re.search(r"const rows=\[\[(.*?)\]\];", t, re.S).group(1)
    assert [c.strip("'") for c in cols.replace('\n', '').replace(' ', '').split(',')] == HEAD
    for v in ('direct', 'possible', 'association', 'none'):
        assert f"['{v}'," in t
    assert not re.search(r'\balert\(|\bconfirm\(', t)
    ids = re.findall(r"\{id:'(X\d+)'", t)
    assert len(ids) == len(set(ids)) >= 10
