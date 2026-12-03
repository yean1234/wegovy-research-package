"""Score the lexicon coding against the round-4 human codes.

    python scripts/score_lexicon_validation.py validation/validation_codes_lexicon.csv [more.csv ...]

Input: the CSV exported by the round-4 site (validation/index_lexicon.html). One row per coder and
sentence, with the coder's answers, the computer's coding (narrow filter and broad term lists) and the
sampling stratum of the sentence (make_lexicon_validation_sample.py).

What the coders answered                              what the computer has
  q_rel       yes / norel / off                        is_claim (drug AND adverse event in the sentence)
  q_strength  direct / possible / association / none   strength
  q_direction increase / decrease / nodir              direction
  q_attr      own / attributed                         attributed
`label` joins the first two into the five values RQ1 can give a sentence: the four strengths, or
no_statement (the coder said norel or off; the computer found no claim sentence or no strength cue).

Reported
  reliability   Krippendorff alpha (nominal) and simple agreement between coders, on sentences that two or
                more coders answered. Thresholds as in rounds 1-3: >= .800 accept, .667-.800 tentative.
  reference     per sentence and variable the majority answer of the coders (one coder: that answer;
                a tie: the sentence is left out of that comparison and counted).
  filter        computer is_claim vs "the sentence is about the drug and the adverse event" (q_rel != off)
  label         5 x 5 table, human rows by computer columns; precision and recall per value
  strength      agreement on the sentences where both gave a strength
  direction, attributed   precision / recall of the v3 annotations, on the same sentences

Raw and weighted numbers. The sample takes the same number of sentences from every stratum, so strata are
not represented in proportion. Precision of a value is read off its own stratum and needs no correction
inside a group; recall, accuracy and anything pooled over groups are weighted by pool size / scored
sentences of the stratum. Weighted intervals: bootstrap inside strata (2000 resamples). Recall is recall
within the pool, i.e. among sentences that name one of the four adverse events.

Output: lexicon_validation.json (numbers and item ids only, no sentence text).
"""
import argparse, collections, csv, json, math, pathlib, random

REPO = pathlib.Path(__file__).resolve().parent.parent
SEED = 20261203
STRENGTHS = ['direct', 'possible', 'association', 'none']
LABELS = STRENGTHS + ['no_statement']
DIRECTIONAL = ('direct', 'possible', 'association')


# ---------------------------------------------------------------- statistics
def kripp_alpha(units):
    """Krippendorff's alpha for nominal data. units: one list of values per item (items with <2 values are
    skipped). Same computation as krippAlpha in the validation sites (validation/stat_test.js)."""
    o, cats, used = collections.defaultdict(float), set(), 0
    for vals in units:
        m = len(vals)
        if m < 2:
            continue
        used += 1
        for i, a in enumerate(vals):
            for j, b in enumerate(vals):
                if i != j:
                    cats.update((a, b))
                    o[(a, b)] += 1 / (m - 1)
    nc = {c: sum(o[(c, k)] for k in cats) for c in cats}
    n = sum(nc.values())
    if n < 2 or len(cats) < 2:
        return {'alpha': 1.0 if len(cats) == 1 and n >= 2 else None, 'units': used}
    do = sum(v for (a, b), v in o.items() if a != b)
    de = sum(nc[a] * nc[b] for a in cats for b in cats if a != b)
    return {'alpha': round(1 - (n - 1) * do / de, 3), 'units': used}


def pair_agreement(units):
    agree = total = 0
    for vals in units:
        for i in range(len(vals)):
            for j in range(i + 1, len(vals)):
                total += 1
                agree += vals[i] == vals[j]
    return round(agree / total, 3) if total else None


def wilson(k, n, z=1.96):
    if not n:
        return None
    p, d = k / n, 1 + z * z / n
    c, h = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0, c - h), 3), round(min(1, c + h), 3)]


def verdict(alpha):
    if alpha is None:
        return 'not computable'
    return 'accept (>= .800)' if alpha >= .8 else 'tentative (.667-.800)' if alpha >= .667 else 'revise (< .667)'


def majority(values):
    """Most frequent value; None on a tie for first place or when there is no value."""
    c = collections.Counter(v for v in values if v not in (None, ''))
    top = c.most_common(2)
    if not top or (len(top) == 2 and top[0][1] == top[1][1]):
        return None
    return top[0][0]


def ratio(k, n):
    return round(k / n, 3) if n else None


# ---------------------------------------------------------------- input
def human_label(row):
    if row.get('q_rel') == 'yes':
        return row.get('q_strength') if row.get('q_strength') in STRENGTHS else None
    return 'no_statement' if row.get('q_rel') in ('norel', 'off') else None


def read_codes(paths):
    """-> {item_id: {'group','stratum','pool','rule':{...},'broad':{...},'coders': {coder: answers}}}"""
    items = {}
    for p in paths:
        with open(p, encoding='utf-8-sig', newline='') as f:
            for r in csv.DictReader(f):
                if r.get('task') != 'S' or not r.get('q_rel'):
                    continue
                it = items.setdefault(r['item_id'], {
                    'group': r['group'], 'stratum': r['stratum'], 'pool': int(r['stratum_pool'] or 0), 'coders': {},
                    'rule': {'on': r['rule_is_claim'] == 'yes', 'label': r['rule_strength'] or 'no_statement',
                             'direction': r['rule_direction'] if r['rule_direction'] in ('increase', 'decrease') else 'nodir',
                             'attributed': 'attributed' if r['rule_attributed'] == 'yes' else 'own', 'rules': r.get('rule_rules', '')},
                    'broad': {'on': r['broad_is_claim'] == 'yes', 'label': r['broad_strength'] or 'no_statement'}})
                it['coders'][r['coder']] = {'rel': r['q_rel'], 'on': 'yes' if r['q_rel'] != 'off' else 'no', 'label': human_label(r),
                                            'strength': r['q_strength'] if r['q_rel'] == 'yes' else None,
                                            'direction': r.get('q_direction') or None, 'attributed': r.get('q_attr') or None}
    return items


def add_reference(items):
    """Majority answer per variable; weights = stratum pool / sentences of the stratum that have a label reference."""
    ties = collections.Counter()
    for it in items.values():
        ref = {}
        for var in ('on', 'label', 'direction', 'attributed'):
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


# ---------------------------------------------------------------- comparisons
def binary(pairs, weights=None):
    """pairs: (computer_yes, human_yes). Raw counts with Wilson intervals, and weighted precision / recall."""
    weights = weights or [1.0] * len(pairs)
    tp = sum(c and h for c, h in pairs); fp = sum(c and not h for c, h in pairs); fn = sum(h and not c for c, h in pairs)
    wtp = sum(w for (c, h), w in zip(pairs, weights) if c and h)
    wfp = sum(w for (c, h), w in zip(pairs, weights) if c and not h)
    wfn = sum(w for (c, h), w in zip(pairs, weights) if h and not c)
    return {'n': len(pairs), 'tp': tp, 'fp': fp, 'fn': fn, 'tn': len(pairs) - tp - fp - fn,
            'precision': ratio(tp, tp + fp), 'precision_ci95': wilson(tp, tp + fp), 'recall': ratio(tp, tp + fn), 'recall_ci95': wilson(tp, tp + fn),
            'precision_weighted': ratio(wtp, wtp + wfp), 'recall_weighted': ratio(wtp, wtp + wfn)}


def label_metrics(rows):
    """rows: (human label, computer label, weight)."""
    table = {h: {c: 0 for c in LABELS} for h in LABELS}
    wtable = {h: {c: 0.0 for c in LABELS} for h in LABELS}
    for h, c, w in rows:
        table[h][c] += 1
        wtable[h][c] += w
    per = {}
    for lab in LABELS:
        tp, pred, true = table[lab][lab], sum(table[h][lab] for h in LABELS), sum(table[lab].values())
        wtp, wpred, wtrue = wtable[lab][lab], sum(wtable[h][lab] for h in LABELS), sum(wtable[lab].values())
        per[lab] = {'computer_says': pred, 'human_says': true, 'both': tp, 'precision': ratio(tp, pred), 'precision_ci95': wilson(tp, pred),
                    'recall': ratio(tp, true), 'precision_weighted': ratio(wtp, wpred), 'recall_weighted': ratio(wtp, wtrue)}
    n, wn = len(rows), sum(w for _, _, w in rows)
    both = [(h, c) for h, c, _ in rows if h in STRENGTHS and c in STRENGTHS]
    return {'n': n, 'human_rows_by_computer_columns': table, 'per_label': per,
            'accuracy': ratio(sum(h == c for h, c, _ in rows), n), 'accuracy_weighted': ratio(sum(w for h, c, w in rows if h == c), wn),
            'strength_when_both_gave_one': {'n': len(both), 'agree': sum(h == c for h, c in both), 'accuracy': ratio(sum(h == c for h, c in both), len(both)),
                                            'ci95': wilson(sum(h == c for h, c in both), len(both))}}


def bootstrap_weighted(items, coder='rule', n=2000, seed=SEED):
    """Percentile intervals for the weighted numbers; sentences are resampled inside each stratum."""
    strata = collections.defaultdict(list)
    for it in items:
        if it['ref']['label']:
            strata[(it['group'], it['stratum'])].append(it)
    if not strata:
        return {}
    rng, vals = random.Random(seed), collections.defaultdict(list)
    for _ in range(n):
        rows = [(x['ref']['label'], x[coder]['label'], x['w']) for group in strata.values() for x in (group[rng.randrange(len(group))] for _ in group)]
        m = label_metrics(rows)
        vals['accuracy_weighted'].append(m['accuracy_weighted'])
        for lab in LABELS:
            for k in ('precision_weighted', 'recall_weighted'):
                if m['per_label'][lab][k] is not None:
                    vals[f'{lab}.{k}'].append(m['per_label'][lab][k])

    def pct(v, q):
        v = sorted(v)
        return round(v[min(len(v) - 1, max(0, int(q * len(v))))], 3)
    return {k: [pct(v, .025), pct(v, .975)] for k, v in vals.items() if v}


def compare(items, coder='rule'):
    its = list(items)
    filt = [(it[coder]['on'], it['ref']['on'] == 'yes', it['w']) for it in its if it['ref']['on']]
    lab = [(it['ref']['label'], it[coder]['label'], it['w']) for it in its if it['ref']['label']]
    out = {'filter_claim_sentence': binary([(c, h) for c, h, _ in filt], [w for _, _, w in filt]), 'label': label_metrics(lab),
           'weighted_ci95_bootstrap_in_strata': bootstrap_weighted(its, coder)}
    if coder == 'rule':
        both = [it for it in its if it['ref']['label'] in DIRECTIONAL and it['rule']['label'] in DIRECTIONAL]
        d = [it for it in both if it['ref']['direction']]
        out['direction'] = {'n': len(d), 'agree': sum(it['rule']['direction'] == it['ref']['direction'] for it in d),
                            'decrease': binary([(it['rule']['direction'] == 'decrease', it['ref']['direction'] == 'decrease') for it in d]),
                            'human_rows_by_computer_columns': {h: {c: sum(it['ref']['direction'] == h and it['rule']['direction'] == c for it in d) for c in ('increase', 'decrease', 'nodir')} for h in ('increase', 'decrease', 'nodir')}}
        a = [it for it in both if it['ref']['attributed']]
        out['attributed'] = binary([(it['rule']['attributed'] == 'attributed', it['ref']['attributed'] == 'attributed') for it in a])
    return out


def reliability(items):
    out = {}
    variables = {'relation (yes / norel / off)': 'rel', 'about drug and event (filter)': 'on', 'label (4 strengths + no statement)': 'label',
                 'strength (sentences where coders said yes)': 'strength', 'direction': 'direction', 'attributed': 'attributed'}
    for name, var in variables.items():
        units = [[c[var] for c in it['coders'].values() if c[var]] for it in items.values()]
        k = kripp_alpha(units)
        out[name] = {**k, 'verdict': verdict(k['alpha']) if k['units'] else 'no sentence coded by two or more coders', 'simple_agreement': pair_agreement([u for u in units if len(u) >= 2])}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('csv', nargs='+')
    ap.add_argument('--out', default=str(REPO / 'lexicon_validation.json'))
    a = ap.parse_args(argv)
    items = read_codes(a.csv)
    if not items:
        raise SystemExit('no round-4 rows (task S) with an answer in the given files')
    ties = add_reference(items)
    vals = list(items.values())
    res = {'codes': [str(p) for p in a.csv], 'seed': SEED, 'sentences': len(items),
           'coders': sorted({c for it in vals for c in it['coders']}),
           'sentences_by_number_of_coders': dict(sorted(collections.Counter(len(it['coders']) for it in vals).items())),
           'sentences_by_group_and_stratum': {g: dict(sorted(collections.Counter(it['stratum'] for it in vals if it['group'] == g).items())) for g in sorted({it['group'] for it in vals})},
           'reference_ties_left_out': ties, 'reliability': reliability(items),
           'computer_vs_reference': compare(vals), 'computer_vs_reference_by_group': {g: compare([it for it in vals if it['group'] == g]) for g in sorted({it['group'] for it in vals})},
           'broad_terms_vs_reference': compare(vals, 'broad'),
           'disagreements': [{'item_id': i, 'group': it['group'], 'human': it['ref']['label'], 'computer': it['rule']['label'], 'rules': it['rule']['rules']}
                             for i, it in sorted(items.items()) if it['ref']['label'] and it['ref']['label'] != it['rule']['label']]}
    pathlib.Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    for name, r in res['reliability'].items():
        print(f"alpha {name}: {r['alpha']} ({r['units']} sentences) {r['verdict']}")
    m = res['computer_vs_reference']
    print('filter', {k: m['filter_claim_sentence'][k] for k in ('precision', 'recall', 'precision_weighted', 'recall_weighted')})
    print('label accuracy', m['label']['accuracy'], 'weighted', m['label']['accuracy_weighted'], '| strength when both gave one', m['label']['strength_when_both_gave_one'])
    for lab, v in m['label']['per_label'].items():
        print(f"  {lab:13s} precision {v['precision']} (n={v['computer_says']})  recall weighted {v['recall_weighted']}")
    print('wrote', a.out)
    return res


if __name__ == '__main__':
    main()
