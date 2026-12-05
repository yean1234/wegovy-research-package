"""Round-4 lexicon validation kit, lexicon version diff and the v3 sensitivity numbers in analyze_rq.py.

No network and no article text: every sentence here is invented.
    python -m pytest scripts/tests/test_lexicon_validation.py -q
"""
import csv
import json
import pathlib
import re
import subprocess
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import claims as C
import compare_lexicon_versions as V
import make_lexicon_validation_sample as M
import score_lexicon_validation as S

REPO = pathlib.Path(__file__).resolve().parents[2]
LEX = C.load_lexicon()

SENTENCES = {
    'direct': '위고비는 췌장염 위험을 높인다.',
    'direct_decrease': '세마글루타이드는 자살 위험을 낮춘다.',
    'association_attributed': '연구팀은 위고비 사용자에서 췌장염 위험이 2배 높았다고 밝혔다.',
    'none': '위고비와 췌장염은 관련이 없다.',
    'uncoded': '위고비 맞은 뒤 췌장염 환자 3명이 입원했다.',
    'question': '위고비, 췌장염 유발?',
    'outcome_only': '이 약은 췌장염을 유발할 수 있다.',
    'broad_only': '비만약 맞으면 실명할 수 있다',
    'no_outcome': '위고비 가격은 37만원이다.',
}


def unit(sentence, group='body', doc='A1'):
    return {'group': group, 'doc_id': doc, 'sentence': sentence, 'prev': '', 'next': '', 'doc_title': ''}


# ---------------------------------------------------------------- sample
def test_strata_follow_the_computer_coding():
    items, pool = M.build([unit(s) for s in SENTENCES.values()], LEX, per_stratum=5)
    by = {it['sentence']: it['stratum'] for it in items}
    assert by[SENTENCES['direct']] == 'direct' and by[SENTENCES['none']] == 'none'
    assert by[SENTENCES['association_attributed']] == 'association'
    assert by[SENTENCES['uncoded']] == 'uncoded'
    assert by[SENTENCES['broad_only']] == 'broad_only'       # only the broad lists make it a claim sentence
    assert by[SENTENCES['outcome_only']] == 'outcome_only'   # adverse event named, no drug term: the filter rejects it
    assert SENTENCES['no_outcome'] not in by                 # names no adverse event: not in the pool
    assert pool['body']['direct'] == 3                       # direct, direct_decrease, question


def test_sample_is_capped_deduplicated_and_reproducible():
    units = [unit(f'위고비는 췌장염 위험을 {n}배 높인다.', doc=f'A{n}') for n in range(2, 12)]
    units += [unit(SENTENCES['none'], doc='A1'), unit(SENTENCES['none'], doc='A2')]     # syndicated copy
    items, pool = M.build(units, LEX, per_stratum=4)
    again, _ = M.build(units, LEX, per_stratum=4)
    assert [it['id'] for it in items] == [it['id'] for it in again]
    direct = [it for it in items if it['stratum'] == 'direct']
    assert len(direct) == 4 and all(it['stratum_pool'] == 10 and it['stratum_n'] == 4 for it in direct)
    assert pool['body']['none'] == 1                         # the copy is counted once
    assert all(it['assign'] in (0, 1, 2, 3) for it in items) and any(it['assign'] == 0 for it in direct)
    assert len({it['id'] for it in items}) == len(items)


def test_item_carries_what_the_site_and_scorer_need():
    (it,), _ = M.build([unit(SENTENCES['association_attributed'])], LEX)
    assert it['rule'] == {'is_claim': True, 'strength': 'association', 'direction': 'increase', 'attributed': True,
                          'rules': [], 'cues': it['rule']['cues']}
    assert it['rule']['cues'] and it['rule_broad']['is_claim']
    assert [b['code'] for b in it['bundles']] == ['PANCREATITIS']


# ---------------------------------------------------------------- statistics
def test_krippendorff_alpha_matches_the_site_function():
    assert S.kripp_alpha([['a', 'a'], ['b', 'b'], ['a', 'a']])['alpha'] == 1.0
    a, b = '0 1 0 0 0 0 0 0 1 0'.split(), '1 1 1 0 0 1 0 0 0 0'.split()
    assert S.kripp_alpha([[x, y] for x, y in zip(a, b)])['alpha'] == 0.095      # same example as validation/stat_test.js
    assert S.kripp_alpha([['a'], ['b']]) == {'alpha': None, 'units': 0}          # nothing coded twice


def test_majority_drops_ties():
    assert S.majority(['direct', 'direct', 'possible']) == 'direct'
    assert S.majority(['direct', 'possible']) is None
    assert S.majority(['none']) == 'none' and S.majority([]) is None


# ---------------------------------------------------------------- scorer
HEADER = ['round', 'task', 'item_id', 'group', 'doc_id', 'stratum', 'stratum_pool', 'stratum_n', 'assign', 'coder', 'coder_slot', 'q_rel', 'q_strength',
          'q_direction', 'q_attr', 'low_confidence', 'note', 'human_label', 'rule_is_claim', 'rule_strength', 'rule_direction', 'rule_attributed', 'rule_rules',
          'broad_is_claim', 'broad_strength']


def row(item, coder, rel, st='', direction='', attr='', stratum='direct', pool=10, rule='direct', rule_dir='increase', rule_attr='no', group='body'):
    claim = stratum not in ('broad_only', 'outcome_only')
    return {'round': 4, 'task': 'S', 'item_id': item, 'group': group, 'doc_id': 'A1', 'stratum': stratum, 'stratum_pool': pool, 'stratum_n': 2, 'assign': 0,
            'coder': coder, 'coder_slot': 1, 'q_rel': rel, 'q_strength': st, 'q_direction': direction, 'q_attr': attr, 'low_confidence': '', 'note': '',
            'human_label': st or 'no_statement', 'rule_is_claim': 'yes' if claim else 'no', 'rule_strength': rule if claim else '',
            'rule_direction': rule_dir if claim and rule else '', 'rule_attributed': rule_attr, 'rule_rules': '',
            'broad_is_claim': 'no' if stratum == 'outcome_only' else 'yes', 'broad_strength': rule}


def write_csv(path, rows):
    with open(path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=HEADER)
        w.writeheader()
        w.writerows(rows)
    return path


def test_scorer_end_to_end(tmp_path):
    rows = []
    for coder in ('c1', 'c2'):
        rows += [row('d1', coder, 'yes', 'direct', 'increase', 'own'),                       # computer right
                 row('d2', coder, 'yes', 'possible', 'increase', 'attributed'),              # computer said direct, people possible
                 row('n1', coder, 'yes', 'none', '', 'own', stratum='none', pool=4, rule='none', rule_dir=''),
                 row('u1', coder, 'norel', stratum='uncoded', pool=20, rule=''),
                 row('o1', coder, 'yes', 'possible', 'increase', 'own', stratum='outcome_only', pool=100, rule='')]   # the filter missed it
    rows += [row('t1', 'c1', 'yes', 'direct', 'increase', 'own'), row('t1', 'c2', 'yes', 'association', 'increase', 'own')]   # tie: no reference
    res = S.main([str(write_csv(tmp_path / 'codes.csv', rows)), '--out', str(tmp_path / 'out.json')])
    assert res['sentences'] == 6 and res['coders'] == ['c1', 'c2']
    assert res['reference_ties_left_out'] == {'label': 1}
    assert res['reliability']['about drug and event (filter)']['alpha'] == 1.0
    assert res['reliability']['label (4 strengths + no statement)']['units'] == 6
    m = res['computer_vs_reference']
    f = m['filter_claim_sentence']                           # 5 claim sentences by the computer, all about drug and event; 1 missed
    assert (f['tp'], f['fp'], f['fn'], f['tn']) == (5, 0, 1, 0)
    assert f['recall'] == round(5 / 6, 3) and f['recall_weighted'] < f['recall']     # the missed stratum has the largest pool
    lab = m['label']
    assert lab['human_rows_by_computer_columns']['possible'] == {'direct': 1, 'possible': 0, 'association': 0, 'none': 0, 'no_statement': 1}
    assert lab['per_label']['direct']['precision'] == 0.5 and lab['per_label']['none']['precision'] == 1.0
    assert lab['strength_when_both_gave_one'] == {'n': 3, 'agree': 2, 'accuracy': 0.667, 'ci95': S.wilson(2, 3)}
    assert m['attributed']['fn'] == 1                        # d2: people said attributed, the computer did not
    assert {d['item_id'] for d in res['disagreements']} == {'d2', 'o1'}
    assert json.loads((tmp_path / 'out.json').read_text(encoding='utf-8'))['sentences'] == 6
    assert 'weighted_ci95_bootstrap_in_strata' in m and res['computer_vs_reference_by_group']['body']['label']['n'] == 5


def test_scorer_refuses_a_file_without_round4_rows(tmp_path):
    with pytest.raises(SystemExit):
        S.main([str(write_csv(tmp_path / 'empty.csv', [])), '--out', str(tmp_path / 'x.json')])


def test_site_exports_the_columns_the_scorer_reads():
    page = (REPO / 'validation' / 'site_template_lexicon.html').read_text(encoding='utf-8')
    block = page[page.index('function csv()'):page.index('/* ---------- events')]
    assert re.findall(r"'([a-z_]+)'", block.split('rows=[[')[1].split(']]')[0]) == HEADER
    assert '/*DATA*/' in page and '/*NOTION_URL*/' in page


# ---------------------------------------------------------------- lexicon version diff
def test_diff_of_a_coder_with_itself_is_empty():
    code = lambda s: C.code_sentence(s, None, LEX)
    rep, changed = V.diff_units([('A1', s) for s in SENTENCES.values()], code, code)
    assert rep['strength_changed'] == 0 and changed == [] and rep['base'] == rep['current']
    assert rep['current']['claim_sentences'] == 6 and rep['current_only_annotations_on_coded_claims']['direction_decrease'] == 1


def test_diff_reports_transitions_and_rules():
    cur = lambda s: C.code_sentence(s, None, LEX)

    def base(s):                                             # an older coder that had no negation: everything coded is direct
        r = dict(cur(s))
        if r['strength']:
            r['strength'] = 'direct'
        return r
    rep, changed = V.diff_units([('A1', SENTENCES['none']), ('A1', SENTENCES['direct'])], base, cur)
    assert rep['strength_transitions'] == {'direct -> none': 1}
    assert changed[0]['base'] == 'direct' and changed[0]['current'] == 'none'


def test_base_coder_loads_from_a_git_revision():
    if subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=REPO, capture_output=True).returncode:
        pytest.skip('not a git checkout')
    mod, lex = V.load_base('HEAD')
    assert mod is not C and mod.code_sentence(SENTENCES['direct'], None, lex)['strength'] == 'direct'


# ---------------------------------------------------------------- analyze_rq: v3 annotations
def test_annotation_sensitivity_leaves_out_one_kind_of_sentence_at_a_time():
    pytest.importorskip('sklearn')
    import analyze_rq as R
    docs = [{'group': 'body', 'doc_id': 'A1', 'bundles': ['PANCREATITIS'], 'text': '',
             'sentences': [SENTENCES['direct'], SENTENCES['direct_decrease'], SENTENCES['association_attributed'], SENTENCES['none'], SENTENCES['uncoded']]},
            {'group': 'title', 'doc_id': 'A1', 'bundles': ['PANCREATITIS'], 'text': '', 'sentences': [SENTENCES['question']]}]
    coded = R.code_documents(docs, LEX)
    assert 'coded' not in docs[0]                            # the input is not changed
    body = coded[0]
    assert dict(body['strength']) == {'direct': 2, 'association': 1, 'none': 1} and body['uncoded_claims'] == 1
    sens = R.rq1_annotation_sensitivity(coded)
    b = sens['body']
    assert b['coded_claim_sentences'] == 4 and b['direction']['decrease'] == 1 and b['attributed'] == 1
    assert b['excluding_decrease_direction']['left_out'] == 1
    assert b['excluding_decrease_direction']['share_of_coded_claim_sentences'] == {'direct': 0.333, 'possible': 0.0, 'association': 0.333, 'none': 0.333}
    assert b['excluding_attributed']['share_of_coded_claim_sentences']['association'] == 0.0
    assert b['excluding_attributed']['change_vs_all']['association'] == -0.25
    assert sens['title']['question'] == 1 and sens['title']['excluding_questions']['coded_claim_sentences'] == 0
    assert R.shares(coded[:1]) == {'direct': 0.5, 'possible': 0.0, 'association': 0.25, 'none': 0.25}   # main RQ1 numbers unchanged
    broad = R.code_broad([{'group': 'title', 'doc_id': 'A2', 'bundles': [], 'text': '', 'sentences': [SENTENCES['broad_only']]}], LEX)
    assert broad[0]['n_claims'] == 1 and R.code_documents([dict(broad[0])], LEX)[0]['n_claims'] == 0
