"""Score the strength lexicons against the human codes of the short-form validation (docs/strength_validation.md).

    python scripts/score_strength_validation.py validation/validation_codes_strength.csv [more.csv ...]

Input: the CSV exported by validation/index_strength.html. One row per coder and sentence: the coder's two
answers, the sampling stratum, and what each ruler says about the sentence (make_strength_validation_sample.py).

One human label per sentence scores three rulers
  ko        Korean lexicon v3 on the Korean sentence                  (article titles and bodies only)
  en        English lexicon on the abstract sentence / the article sentence's English translation
  en_rule   en + the optional effect-measure rule ("N-fold", HR / OR / RR -> association)
each with the narrow claim filter (main analysis) and the broad term lists (sensitivity analysis).

Reported
  reliability   Krippendorff alpha (nominal) between coders: relation (yes / norel / off), the five-value
                label, strength. >= .800 accept, .667-.800 tentative, below: revise the criteria and recode.
  reference     majority label of the coders per sentence (one coder: that answer; tie: left out, counted)
  per ruler     filter precision / recall, the 5 x 5 table (human rows, computer columns), precision and
                recall per label, agreement on strength where both gave one - overall and by group
  effect_measure_rule   what the coders said about the sentences the rule would fill: the share they call
                'association' decides whether the rule can move from sensitivity analysis to main analysis.
  en vs en_rule on the same sentences, so the change the rule makes is visible.

  title_census  every article title, coded by every coder (rows with task T). Seven values: the four
                strengths, juxt (drug and event only placed side by side: the reader has to guess the relation),
                norel, off. Reported: reliability, the distribution of the majority value, the share of
                direct-causal titles with a Wilson interval, how many of the titles people read a strength
                into the lexicons also code, and the main statement per article with the headline-first rule
                of Yu et al. (2020, Fig. 2): the title's human label if it has a strength, otherwise the
                lexicon label of the first two body sentences.

Raw and weighted numbers (weights = stratum pool / scored sentences of the stratum; a stratified random
sample gives unbiased weighted estimates for every ruler, whichever ruler defined the strata). Weighted
intervals: bootstrap inside strata. Recall is recall within the pool: sentences that name one of the four
adverse events (narrow or broad terms) in the language they are shown in.

RQ1 ruler choice (added 2026-12-09, rule fixed on Notion before any code was read: "RQ1 주 자 정하기 — 비교 규칙"):
  --preds validation/strength_classifier_preds.json (strength_classifiers.py) adds, per item, the three candidate
  rulers on the English text used in RQ1 - lex (English lexicon, narrow filter), svm, bert (Yu et al. 2019
  classifiers inside the same filter) - and reference views (lex_broad, svm_raw, bert_raw).
  Scored sentences: abstract + body (RQ1 units); titles reported apart. Four labels: no_statement / association /
  possible / direct; sentences whose reference is 'none' (no-relationship statement) are left out of the score and
  tabulated apart; a ruler value outside the four counts as wrong. Main value: stratum-weighted Macro-F1; paired
  bootstrap inside strata (2,000, same resamples for every ruler) for "ruler - BERT". Decision: BERT unless lex or
  svm is ahead by >= .05 with a 95 % interval above 0. Krippendorff alpha of the five-value label is the gate
  (>= .800 accept, .667-.800 tentative, below: decision stands but is flagged).

Output: strength_validation.json (numbers and item ids only, no sentence text).
"""
import argparse, collections, csv, json, pathlib, random

from score_lexicon_validation import (LABELS, STRENGTHS, binary, bootstrap_weighted, kripp_alpha, label_metrics, majority,
                                      pair_agreement, ratio, verdict, wilson)

REPO = pathlib.Path(__file__).resolve().parent.parent
RULERS = ('ko', 'en', 'en_rule')
CANDIDATES = ('lex', 'svm', 'bert')                   # RQ1 ruler candidates (Notion rule 2026-12-09)
PRED_REF = ('lex_broad', 'svm_raw', 'bert_raw')
FOUR = ['no_statement', 'association', 'possible', 'direct']
DEFAULT_PREDS = REPO / 'validation' / 'strength_classifier_preds.json'

NO_STATEMENT = ('norel', 'off', 'juxt')          # juxt is offered for titles only
SEVEN = STRENGTHS + ['juxt', 'norel', 'off']


def human_label(row):
    if row.get('q_rel') == 'yes':
        return row.get('q_strength') if row.get('q_strength') in STRENGTHS else None
    return 'no_statement' if row.get('q_rel') in NO_STATEMENT else None


def ruler_views(r):
    """The computer's reading of one sentence under each ruler and filter; None when the ruler has no text for it."""
    yes = lambda k: r.get(k) == 'yes'
    lab = lambda claim, strength: {'on': claim, 'label': strength if claim and strength else 'no_statement'}
    v = {}
    has_ko = r.get('ko_is_claim') in ('yes', 'no')
    v['ko'] = lab(yes('ko_is_claim'), r.get('ko_strength')) if has_ko else None
    v['ko_broad'] = lab(yes('ko_broad_is_claim'), r.get('ko_broad_strength')) if has_ko else None
    v['en'] = lab(yes('en_is_claim'), r.get('en_strength'))
    v['en_broad'] = lab(yes('en_broad_is_claim'), r.get('en_broad_strength'))
    fill = lambda s: s or ('association' if r.get('en_effect_measure') else '')
    v['en_rule'] = lab(yes('en_is_claim'), fill(r.get('en_strength')))
    v['en_rule_broad'] = lab(yes('en_broad_is_claim'), fill(r.get('en_broad_strength')))
    return v


def read_codes(paths, task='S'):
    items = {}
    for p in paths:
        with open(p, encoding='utf-8-sig', newline='') as f:
            for r in csv.DictReader(f):
                if r.get('task') != task or not r.get('q_rel') or human_label(r) is None:
                    continue
                it = items.setdefault(r['item_id'], {'group': r['group'], 'stratum': r['stratum'], 'pool': int(r['stratum_pool'] or 0), 'coders': {},
                                                     'effect_measure': r.get('en_effect_measure') or None, **ruler_views(r),
                                                     'doc_ids': [x for x in (r.get('doc_ids') or '').split(';') if x],
                                                     'lead': {k: (r.get(f'lead_{k}_strength') or '').split(';') for k in ('ko', 'en')}})
                it['coders'][r['coder']] = {'rel': r['q_rel'], 'seven': r['q_strength'] if r['q_rel'] == 'yes' else r['q_rel'],
                                            'on': 'yes' if r['q_rel'] != 'off' else 'no', 'label': human_label(r),
                                            'strength': r['q_strength'] if r['q_rel'] == 'yes' else None, 'low': bool(r.get('low_confidence'))}
    return items


def add_reference(items):
    ties = collections.Counter()
    for it in items.values():
        ref = {}
        for var in ('on', 'label'):
            vals = [c[var] for c in it['coders'].values() if c[var]]
            ref[var] = majority(vals)
            if vals and ref[var] is None:
                ties[var] += 1
        it['ref'] = ref
    scored = collections.Counter((it['group'], it['stratum']) for it in items.values() if it['ref']['label'])
    for it in items.values():
        n = scored[(it['group'], it['stratum'])]
        it['w'] = it['pool'] / n if n and it['pool'] else 1.0
    return dict(ties)


def compare(items, view):
    its = [it for it in items if it.get(view)]
    if not its:
        return None
    filt = [(it[view]['on'], it['ref']['on'] == 'yes', it['w']) for it in its if it['ref']['on']]
    lab = [(it['ref']['label'], it[view]['label'], it['w']) for it in its if it['ref']['label']]
    return {'filter_claim_sentence': binary([(c, h) for c, h, _ in filt], [w for _, _, w in filt]), 'label': label_metrics(lab),
            'weighted_ci95_bootstrap_in_strata': bootstrap_weighted(its, view)}


def reliability(items):
    out = {}
    for name, var in {'relation (yes / norel / off)': 'rel', 'label (4 strengths + no statement)': 'label', 'strength (sentences where coders said yes)': 'strength'}.items():
        units = [[c[var] for c in it['coders'].values() if c[var]] for it in items.values()]
        k = kripp_alpha(units)
        out[name] = {**k, 'verdict': verdict(k['alpha']) if k['units'] else 'no sentence coded by two or more coders', 'simple_agreement': pair_agreement([u for u in units if len(u) >= 2])}
    return out


def effect_measure_rule(items):
    """Human labels of the sentences the rule fills (claim sentence for the English ruler, no cue, an effect measure)."""
    out = {}
    for form in ('nfold', 'ratio', 'all'):
        its = [it for it in items if it['effect_measure'] and it['ref']['label'] and it['en']['on'] and it['en']['label'] == 'no_statement'
               and (form == 'all' or it['effect_measure'] == form)]
        c = collections.Counter(it['ref']['label'] for it in its)
        k, n = c.get('association', 0), len(its)
        out[form] = {'n': n, 'human_labels': dict(c), 'human_says_association': ratio(k, n), 'ci95': wilson(k, n),
                     'human_says_a_stronger_label': c.get('direct', 0) + c.get('possible', 0), 'human_says_no_statement': c.get('no_statement', 0)}
    return out


def title_census(items):
    if not items:
        return None
    vals = list(items.values())
    seven = [[c['seven'] for c in it['coders'].values()] for it in vals]
    rel = {}
    for name, units in (('seven values', seven), ('direct causal or not', [['direct' if v == 'direct' else 'other' for v in u] for u in seven])):
        k = kripp_alpha(units)
        rel[name] = {**k, 'verdict': verdict(k['alpha']) if k['units'] else 'no title coded by two or more coders', 'simple_agreement': pair_agreement([u for u in units if len(u) >= 2])}
    maj = {i: majority(c['seven'] for c in it['coders'].values()) for i, it in items.items()}
    scored = {i: v for i, v in maj.items() if v}
    n, dist = len(scored), collections.Counter(scored.values())
    human_strength = [i for i, v in scored.items() if v in STRENGTHS]
    lex = {}
    for r in ('ko_broad', 'en_broad'):
        has = [i for i in human_strength if items[i][r] and items[i][r]['label'] != 'no_statement']
        lex[r] = {'titles_people_read_a_strength_into': len(human_strength), 'lexicon_codes_a_strength': len(has), 'same_strength': sum(items[i][r]['label'] == scored[i] for i in has),
                  'lexicon_codes_a_strength_where_people_see_none': sum(1 for i, v in scored.items() if v not in STRENGTHS and items[i][r] and items[i][r]['label'] != 'no_statement')}
    main_, src = collections.Counter(), collections.Counter()
    for i, v in scored.items():
        it = items[i]
        for k, doc in enumerate(it['doc_ids'] or [i]):
            lead = it['lead']['ko'][k] if k < len(it['lead']['ko']) else ''
            if v in STRENGTHS:
                main_[v] += 1; src['title'] += 1
            elif lead in STRENGTHS:
                main_[lead] += 1; src['lead (Korean lexicon)'] += 1
            else:
                main_['no_statement'] += 1; src['none'] += 1
    return {'titles': len(items), 'coders_per_title': dict(sorted(collections.Counter(len(it['coders']) for it in vals).items())), 'ties_left_out': len(items) - n,
            'reliability': rel, 'majority_value': {k: dist.get(k, 0) for k in SEVEN},
            'direct_causal_titles': {'k': dist.get('direct', 0), 'n': n, 'share': ratio(dist.get('direct', 0), n), 'ci95': wilson(dist.get('direct', 0), n)},
            'titles_with_a_stated_relation': {'k': len(human_strength), 'n': n, 'share': ratio(len(human_strength), n), 'ci95': wilson(len(human_strength), n)},
            'juxtaposition_only': {'k': dist.get('juxt', 0), 'n': n, 'share': ratio(dist.get('juxt', 0), n), 'ci95': wilson(dist.get('juxt', 0), n)},
            'reader_based_three_categories_adams2017': {'direct': dist.get('direct', 0), 'moderate (possible + association)': dist.get('possible', 0) + dist.get('association', 0), 'none': dist.get('none', 0)},
            'lexicon_on_titles': lex, 'article_main_statement_headline_first': {'label': dict(main_), 'from': dict(src)}}


def attach_preds(items, preds):
    for i, it in items.items():
        p = preds.get(i) or {}
        for r in CANDIDATES + PRED_REF:
            it[r] = p.get(r)


def macro_f1(rows):
    """rows: (human, ruler, weight). Macro-F1 over the four labels, raw and weighted. A label with neither a human
    nor a ruler instance is left out of the mean (it cannot be scored); F1 of a label with instances on one side only is 0."""
    out = {}
    for name, wt in (('raw', lambda w: 1.0), ('weighted', lambda w: w)):
        f1s = {}
        for c in FOUR:
            tp = sum(wt(w) for h, r, w in rows if h == c and r == c)
            pred = sum(wt(w) for h, r, w in rows if r == c)
            true = sum(wt(w) for h, r, w in rows if h == c)
            if not pred and not true:
                continue
            p = tp / pred if pred else 0.0
            q = tp / true if true else 0.0
            f1s[c] = 2 * p * q / (p + q) if p + q else 0.0
        out[name] = round(sum(f1s.values()) / len(f1s), 4) if f1s else None
        out[name + '_per_label'] = {k: round(v, 3) for k, v in f1s.items()}
    out['accuracy'] = ratio(sum(h == r for h, r, _ in rows), len(rows))
    return out


def rq1_ruler_choice(items, alpha_label, B=2000, seed=20261209):
    rq = [it for it in items if it['group'] in ('abstract', 'body') and it['ref']['label']]
    four = [it for it in rq if it['ref']['label'] in FOUR and all(it.get(r) for r in CANDIDATES)]
    if not four:
        return None
    rows = lambda its, r: [(it['ref']['label'], it[r]['label'], it['w']) for it in its]
    point = {r: macro_f1(rows(four, r)) for r in CANDIDATES}
    by_group = {g: {r: macro_f1(rows([it for it in four if it['group'] == g], r)) for r in CANDIDATES} for g in ('abstract', 'body')}
    strata = collections.defaultdict(list)
    for it in four:
        strata[(it['group'], it['stratum'])].append(it)
    rng, boot = random.Random(seed), collections.defaultdict(list)
    for _ in range(B):
        res = [x for g in strata.values() for x in (g[rng.randrange(len(g))] for _ in g)]
        vals = {r: macro_f1(rows(res, r))['weighted'] for r in CANDIDATES}
        for r in CANDIDATES:
            boot[r].append(vals[r])
            if r != 'bert':
                boot[r + '-bert'].append(vals[r] - vals['bert'])
    pct = lambda xs: [round(sorted(xs)[int(.025 * len(xs))], 4), round(sorted(xs)[min(len(xs) - 1, int(.975 * len(xs)))], 4)]
    diff = {r: {'point': round(point[r]['weighted'] - point['bert']['weighted'], 4), 'ci95': pct(boot[r + '-bert'])} for r in ('lex', 'svm')}
    winners = [r for r in ('lex', 'svm') if diff[r]['point'] >= .05 and diff[r]['ci95'][0] > 0]
    chosen = max(winners, key=lambda r: point[r]['weighted']) if winners else 'bert'
    gate = verdict(alpha_label)
    none_items = [it for it in rq if it['ref']['label'] == 'none']
    titles = [it for it in items if it['group'] == 'title' and it['ref']['label'] in FOUR and all(it.get(r) for r in CANDIDATES)]
    return {'rule': 'Notion 2026-12-09: BERT unless lex or svm is ahead by >= .05 weighted Macro-F1 with the paired 95% interval above 0',
            'scored_sentences': len(four), 'by_group_n': dict(collections.Counter(it['group'] for it in four)),
            'left_out_none_statements': len(none_items), 'left_out_ties': sum(1 for it in items if it['group'] in ('abstract', 'body') and not it['ref']['label']),
            'macro_f1': point, 'macro_f1_ci95_weighted': {r: pct(boot[r]) for r in CANDIDATES}, 'difference_vs_bert': diff,
            'chosen': chosen, 'reliability_gate': {'alpha_label': alpha_label, 'verdict': gate,
                                                   'note': 'decision stands; flagged tentative' if alpha_label is not None and alpha_label < .8 else ''},
            'by_group': by_group,
            'none_statements_what_each_ruler_said': {r: dict(collections.Counter(it[r]['label'] for it in none_items if it.get(r))) for r in CANDIDATES + ('en',)},
            'titles_reported_apart': {'n': len(titles), **{r: macro_f1(rows(titles, r)) for r in CANDIDATES}} if titles else None,
            'reference_views': {r: macro_f1([(it['ref']['label'], it[r]['label'], it['w']) for it in rq if it['ref']['label'] in FOUR and it.get(r)])
                                for r in PRED_REF + ('en',)}}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('csv', nargs='+')
    ap.add_argument('--out', default=str(REPO / 'strength_validation.json'))
    ap.add_argument('--preds', default=str(DEFAULT_PREDS), help='strength_classifiers.py output (lex / svm / bert per item)')
    a = ap.parse_args(argv)
    items, titles = read_codes(a.csv), read_codes(a.csv, 'T')
    preds = json.loads(pathlib.Path(a.preds).read_text(encoding='utf-8'))['items'] if a.preds and pathlib.Path(a.preds).exists() else {}
    attach_preds(items, preds); attach_preds(titles, preds)
    if not items and not titles:
        raise SystemExit('no rows (task S or T) with a complete answer in the given files')
    ties = add_reference(items)
    vals = list(items.values())
    groups = sorted({it['group'] for it in vals})
    views = [r + s for r in RULERS for s in ('', '_broad')]
    res = {'codes': [str(p) for p in a.csv], 'sentences': len(items), 'coders': sorted({c for it in vals for c in it['coders']}),
           'sentences_by_number_of_coders': dict(sorted(collections.Counter(len(it['coders']) for it in vals).items())),
           'sentences_by_group_and_stratum': {g: dict(sorted(collections.Counter(it['stratum'] for it in vals if it['group'] == g).items())) for g in groups},
           'reference_ties_left_out': ties, 'low_confidence_answers': sum(c['low'] for it in vals for c in it['coders'].values()),
           'reliability': reliability(items),
           'ruler_vs_reference': {v: compare(vals, v) for v in views},
           'ruler_vs_reference_by_group': {v: {g: compare([it for it in vals if it['group'] == g], v) for g in groups} for v in RULERS},
           'effect_measure_rule': effect_measure_rule(vals), 'title_census': title_census(titles),
           'candidates_vs_reference': {v: compare(vals, v) for v in CANDIDATES + PRED_REF if any(it.get(v) for it in vals)},
           'disagreements': [{'item_id': i, 'group': it['group'], 'stratum': it['stratum'], 'human': it['ref']['label'],
                              **{r: it[r]['label'] for r in RULERS if it.get(r)}}
                             for i, it in sorted(items.items()) if it['ref']['label'] and any(it.get(r) and it[r]['label'] != it['ref']['label'] for r in RULERS)]}
    res['rq1_ruler_choice'] = rq1_ruler_choice(vals, res['reliability']['label (4 strengths + no statement)']['alpha']) if preds else None
    pathlib.Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    for name, r in res['reliability'].items():
        print(f"alpha {name}: {r['alpha']} ({r['units']} sentences) {r['verdict']}")
    for v in RULERS:
        m = res['ruler_vs_reference'][v]
        if not m:
            continue
        f, s = m['filter_claim_sentence'], m['label']['strength_when_both_gave_one']
        print(f"{v:8s} n={m['label']['n']} filter precision {f['precision_weighted']} recall {f['recall_weighted']} (weighted) | "
              f"label accuracy {m['label']['accuracy']} weighted {m['label']['accuracy_weighted']} | strength when both gave one {s['agree']}/{s['n']}")
        for lab, x in m['label']['per_label'].items():
            print(f"    {lab:13s} precision {x['precision']} (n={x['computer_says']})  recall weighted {x['recall_weighted']}")
    print('effect-measure rule', res['effect_measure_rule']['all'])
    ch = res['rq1_ruler_choice']
    if ch:
        print(f"RQ1 ruler choice: n={ch['scored_sentences']} " + ' | '.join(f"{r} wMacroF1 {ch['macro_f1'][r]['weighted']} {ch['macro_f1_ci95_weighted'][r]}" for r in CANDIDATES))
        print(f"   vs BERT {ch['difference_vs_bert']} -> chosen: {ch['chosen']} (alpha gate {ch['reliability_gate']['verdict']})")
    if res['title_census']:
        t = res['title_census']
        print('titles', t['titles'], '| alpha', {k: v['alpha'] for k, v in t['reliability'].items()}, '| majority', t['majority_value'], '| direct', t['direct_causal_titles'])
    print('wrote', a.out)
    return res


if __name__ == '__main__':
    main()
