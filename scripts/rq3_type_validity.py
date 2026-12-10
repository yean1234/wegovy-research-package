"""RQ3: checks behind the rule-based article types (Pew/PEJ 'Story Trigger' rule in label_articles.py).

The five types are not clusters, so they have no silhouette. What can be checked without new human coding:

  A. Type table        direct-causal share of coded claim sentences and share of articles that mention a
                       limitation, per type (the RQ3 result itself), with tests.
  B. Overlap with the  Cramer's V of type x adverse-event bundle, next to the V of K-means cluster x bundle on
     adverse event     the SAME articles. K-means mostly returns the adverse event; a low V for the types says
                       the rule cuts across the adverse events instead of repeating them.
                       V is biased upward in sparse tables, so the bias-corrected V (Bergsma 2013), a
                       permutation baseline and a bootstrap interval are given with it.
  C. Convergence       does unsupervised structure agree with the rule at all? V and adjusted mutual
                       information of K-means cluster x type (full text; adverse-event words removed), and
                       how well a cross-validated classifier that never sees the lead cue words recovers the type.
  D. Confounding       limitation ~ type, adjusted for bundle and article length (logistic regression,
                       likelihood-ratio test for type), and the same rates inside each bundle.
  E. Rule robustness   the same articles typed by the later rule version (team rules T2/T3, rerun-v3 branch):
                       agreement with the stored labels and the type table under that version.
  F. Rule vs people    --codes validation_codes.csv (round 1, three coders, five trigger choices):
                       agreement of the rule with the coder majority, per type.

Inputs: scripts/article_labels_internal.json (types, bundles), scripts/raw_news/<id>.json (bodies; not
redistributed), config/lexicon_ko.yaml through claims.py. Output: numbers only (no article text).

Usage: python rq3_type_validity.py [--v3-rules PATH/label_articles.py] [--codes validation_codes.csv] [--out FILE]
"""
import argparse, collections, csv, importlib.util, json, math, pathlib, re

import numpy as np
from scipy.stats import chi2_contingency, chi2 as chi2_dist
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import adjusted_mutual_info_score, cohen_kappa_score, f1_score, silhouette_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict

import claims
import label_articles as rules_v1
from analyze_rq import TOPIC_WORDS, ko_tokens

ROOT = pathlib.Path(__file__).parent
REPO = ROOT.parent
SEED = 20261210
TYPES = ['judicial_action', 'research_report_released', 'other_or_enterprise', 'govt_agency_action', 'newsmaker_action_nongovt']
TYPE_KO = {'judicial_action': '소송', 'research_report_released': '연구 보도', 'other_or_enterprise': '기획·해설',
           'govt_agency_action': '규제기관', 'newsmaker_action_nongovt': '기업·시장'}
CONDS = ['population', 'dose', 'duration', 'design', 'limitation']
# every cue word the rule reads, removed before the 'can the text recover the type' check (C)
CUE_WORDS = '|'.join([rules_v1.RESEARCH_CUE] + list(rules_v1.NON_RESEARCH.values()))


def bundle_label(groups):
    """Same construction as analyze_rq_en.rq3: gastroparesis + pancreatitis merged, combinations kept as their own value."""
    g = sorted({'GI' if x in ('GASTROPARESIS', 'PANCREATITIS') else x for x in groups})
    return '+'.join(g) if g else 'NONE'


def table(a, b):
    ra, rb = sorted(set(a)), sorted(set(b))
    return np.array([[sum(1 for x, y in zip(a, b) if x == i and y == j) for j in rb] for i in ra], dtype=float), ra, rb


def cramers_v(t):
    t = t[t.sum(1) > 0][:, t.sum(0) > 0]
    if min(t.shape) < 2:
        return float('nan'), float('nan')
    c = chi2_contingency(t, correction=False)[0]
    n, (r, k) = t.sum(), t.shape
    v = math.sqrt(c / (n * (min(r, k) - 1)))
    phi2 = max(0.0, c / n - (r - 1) * (k - 1) / (n - 1))          # Bergsma (2013) bias correction
    rc, kc = r - (r - 1) ** 2 / (n - 1), k - (k - 1) ** 2 / (n - 1)
    return v, math.sqrt(phi2 / max(1e-12, min(rc, kc) - 1))


def association(a, b, rng, B=2000):
    """V, bias-corrected V, chi-square p, permutation baseline (mean V when b is shuffled) and bootstrap 95% interval."""
    a, b = np.array(a), np.array(b)
    t, ra, rb = table(a, b)
    v, vc = cramers_v(t)
    tt = t[t.sum(1) > 0][:, t.sum(0) > 0]
    c, p, dof, _ = chi2_contingency(tt, correction=False)
    perm = [cramers_v(table(a, rng.permutation(b))[0])[0] for _ in range(B)]
    boot = []
    for _ in range(B):
        i = rng.integers(0, len(a), len(a))
        boot.append(cramers_v(table(a[i], b[i])[0])[0])
    boot = [x for x in boot if not math.isnan(x)]
    return {'n': int(len(a)), 'rows': ra, 'cols': rb, 'table': t.astype(int).tolist(), 'cramers_v': round(v, 3), 'cramers_v_bias_corrected': round(vc, 3),
            'chi2': round(float(c), 2), 'dof': int(dof), 'p': float(p), 'permutation_mean_v': round(float(np.mean(perm)), 3),
            'permutation_p': float((1 + sum(x >= v for x in perm)) / (B + 1)), 'bootstrap_ci95': [round(float(np.percentile(boot, 2.5)), 3), round(float(np.percentile(boot, 97.5)), 3)],
            'adjusted_mutual_information': round(float(adjusted_mutual_info_score(a, b)), 3)}


def load(labels):
    docs = []
    lex = claims.load_lexicon()
    for x in labels:
        f = ROOT / 'raw_news' / f"{x['article_id']}.json"
        if x['duplicate_of'] or not f.exists():
            continue
        r = json.loads(f.read_text(encoding='utf-8'))
        if r.get('crawl_status') != 'body_extracted':
            continue
        title = r.get('title_verified') or r.get('title') or x['title']
        body = '\n'.join(p for p in rules_v1.paragraphs(r['body']) if p.strip() != title.strip())
        coded = [claims.code_sentence(s, None, lex) for s in claims.split_sentences(body)]
        cl = [c for c in coded if c['is_claim'] and c['strength']]
        docs.append({'id': x['article_id'], 'type': x['trigger']['category'], 'bundle': bundle_label(x['exact_groups']), 'title': title, 'body': r['body'], 'text': body,
                     'eojeol': len(body.split()), 'eojeol_stored': x.get('eojeol', 0), 'coded_claims': len(cl), 'direct': sum(c['strength'] == 'direct' for c in cl),
                     'claim_sentences': sum(c['is_claim'] for c in coded), 'hedge_claims': sum(bool(c['hedges']) for c in coded if c['is_claim']),
                     **{k: any(c['conditions'].get(k) for c in coded) for k in CONDS}})
    return docs


def type_table(docs, key='type'):
    rows = []
    for t in TYPES:
        ds = [d for d in docs if d[key] == t]
        if not ds:
            continue
        cc, dr = sum(d['coded_claims'] for d in ds), sum(d['direct'] for d in ds)
        cs = sum(d['claim_sentences'] for d in ds)
        rows.append({'type': t, 'label': TYPE_KO[t], 'articles': len(ds), 'claim_sentences': cs, 'coded_claim_sentences': cc, 'direct': dr,
                     'direct_share_of_claim_sentences': round(dr / cs, 3) if cs else None, 'direct_share_of_coded_claims': round(dr / cc, 3) if cc else None,
                     'hedged_share_of_claim_sentences': round(sum(d['hedge_claims'] for d in ds) / cs, 3) if cs else None,
                     'articles_with_coded_claim': sum(d['coded_claims'] > 0 for d in ds), **{f'{k}_articles': sum(d[k] for d in ds) for k in CONDS},
                     **{f'{k}_share': round(sum(d[k] for d in ds) / len(ds), 3) for k in CONDS}, 'median_eojeol': int(np.median([d['eojeol'] for d in ds]))})
    d_tab = np.array([[r['direct'], r['claim_sentences'] - r['direct']] for r in rows if r['claim_sentences']], dtype=float)
    l_tab = np.array([[r['limitation_articles'], r['articles'] - r['limitation_articles']] for r in rows], dtype=float)
    out = {'rows': rows, 'limitation_chi2': dict(zip(('chi2', 'p', 'dof'), map(float, chi2_contingency(l_tab, correction=False)[:3]))), 'limitation_cramers_v': round(cramers_v(l_tab)[0], 3)}
    if d_tab.shape[0] > 1 and (d_tab.sum(0) > 0).all():
        out['direct_chi2_sentence_level'] = dict(zip(('chi2', 'p', 'dof'), map(float, chi2_contingency(d_tab, correction=False)[:3])))
    return out


def direct_test_by_article(docs, rng, key='type', B=5000):
    """Sentences of one article are not independent: permute the type labels of ARTICLES and recompute the
    sentence-level chi-square of type x (direct / other)."""
    ds = [d for d in docs if d['claim_sentences']]
    types = np.array([d[key] for d in ds])

    def stat(tp):
        t = np.array([[sum(d['direct'] for d, x in zip(ds, tp) if x == k), sum(d['claim_sentences'] - d['direct'] for d, x in zip(ds, tp) if x == k)] for k in TYPES if (tp == k).any()], dtype=float)
        t = t[t.sum(1) > 0]
        return chi2_contingency(t, correction=False)[0] if (t.sum(0) > 0).all() and len(t) > 1 else 0.0
    obs = stat(types)
    perm = [stat(rng.permutation(types)) for _ in range(B)]
    return {'articles_with_claim_sentence': len(ds), 'chi2': round(float(obs), 2), 'permutation_p_articles_as_units': float((1 + sum(x >= obs for x in perm)) / (B + 1))}


def kmeans_block(docs, rng, mask=False):
    texts = [re.sub(TOPIC_WORDS, ' ', d['text'], flags=re.I) if mask else d['text'] for d in docs]
    X = TfidfVectorizer(tokenizer=ko_tokens, token_pattern=None, lowercase=False, min_df=3, max_df=0.8, sublinear_tf=True).fit_transform(texts)
    types, bundles = [d['type'] for d in docs], [d['bundle'] for d in docs]
    sil, labs = {}, {}
    for k in range(2, 9):
        labs[k] = KMeans(n_clusters=k, n_init=20, random_state=SEED).fit_predict(X)
        sil[k] = round(float(silhouette_score(X, labs[k], metric='cosine')), 3)
    best = max(sil, key=sil.get)
    out = {'adverse_event_words_removed': mask, 'vocabulary': int(X.shape[1]), 'silhouette_by_k': sil, 'silhouette_best_k': best,
           'silhouette_of_given_partitions': {'type': round(float(silhouette_score(X, types, metric='cosine')), 3), 'bundle': round(float(silhouette_score(X, bundles, metric='cosine')), 3)}}
    for name, k in (('k5', 5), ('best_k', best)):
        lab = [f'c{x}' for x in labs[k]]
        out[name] = {'k': k, 'cluster_sizes': sorted(collections.Counter(lab).values(), reverse=True),
                     'cluster_x_bundle': association(lab, bundles, rng, 500), 'cluster_x_type': association(lab, types, rng, 500)}
    return out, X


def classifier_recovery(docs):
    """Body text with every rule cue word AND the headline+lead removed -> TF-IDF -> logistic regression, 5-fold.
    If the rest of the article still predicts the type well above the majority baseline, the type is a property
    of the whole article, not only of the cue words the rule happened to read."""
    types = np.array([d['type'] for d in docs])
    out = {'majority_baseline_accuracy': round(float(max(collections.Counter(types).values()) / len(types)), 3)}
    for name, prep in (('cue_words_removed', lambda d: re.sub(CUE_WORDS, ' ', d['text'], flags=re.I)),
                       ('cue_words_and_lead_removed', lambda d: re.sub(CUE_WORDS, ' ', '\n'.join(rules_v1.paragraphs(d['body'])[3:]), flags=re.I))):
        texts = [prep(d) for d in docs]
        X = TfidfVectorizer(tokenizer=ko_tokens, token_pattern=None, lowercase=False, min_df=3, max_df=0.8, sublinear_tf=True).fit_transform(texts)
        pred = cross_val_predict(LogisticRegression(max_iter=2000, C=10, class_weight='balanced'), X, types, cv=StratifiedKFold(5, shuffle=True, random_state=SEED))
        out[name] = {'accuracy': round(float((pred == types).mean()), 3), 'macro_f1': round(float(f1_score(types, pred, average='macro')), 3), 'kappa': round(float(cohen_kappa_score(types, pred)), 3),
                     'f1_by_type': {TYPE_KO[t]: round(float(f1_score(types == t, pred == t)), 3) for t in TYPES}}
    return out


def adjusted_limitation(docs, key='type'):
    """limitation ~ type (+ bundle + log length). Likelihood-ratio test of the type terms; odds ratios vs research news."""
    import statsmodels.api as sm
    y = np.array([float(d['limitation']) for d in docs])
    ref = 'research_report_released'
    tcols = [t for t in TYPES if t != ref and any(d[key] == t for d in docs)]
    bundles = [b for b, n in collections.Counter(d['bundle'] for d in docs).most_common() if n >= 10]
    b_of = lambda d: d['bundle'] if d['bundle'] in bundles else 'OTHER_COMBINATION'
    bcols = sorted({b_of(d) for d in docs})[1:]
    T = np.array([[float(d[key] == t) for t in tcols] for d in docs])
    Bm = np.array([[float(b_of(d) == b) for b in bcols] for d in docs])
    L = np.log([[max(d['eojeol'], 1)] for d in docs])
    out = {'reference_type': TYPE_KO[ref], 'bundle_levels': [sorted({b_of(d) for d in docs})[0]] + bcols}
    for name, cov in (('type_only', None), ('plus_bundle', Bm), ('plus_bundle_and_length', np.hstack([Bm, L]))):
        base = np.ones((len(y), 1)) if cov is None else sm.add_constant(cov)
        full = np.hstack([base, T])
        m0, m1 = sm.Logit(y, base).fit(disp=0), sm.Logit(y, full).fit(disp=0)
        lr = 2 * (m1.llf - m0.llf)
        k0 = base.shape[1]
        out[name] = {'lr_chi2_for_type': round(float(lr), 2), 'dof': len(tcols), 'p': float(chi2_dist.sf(lr, len(tcols))),
                     'odds_ratio_vs_research': {TYPE_KO[t]: {'or': round(float(math.exp(m1.params[k0 + i])), 2),
                                                             'ci95': [round(float(math.exp(x)), 2) for x in m1.conf_int()[k0 + i]]} for i, t in enumerate(tcols)}}
    strata = {}
    for b in bundles:
        ds = [d for d in docs if d['bundle'] == b]
        strata[b] = {TYPE_KO[t]: [sum(d['limitation'] for d in ds if d[key] == t), sum(1 for d in ds if d[key] == t)] for t in TYPES}
    out['limitation_by_type_within_bundle'] = strata
    return out


def trigger_v3(mod, title, body):
    """The trigger branch of label_articles.label on the rerun-v3 branch (team rules T2 and T3), on the same body."""
    paras = mod.paragraphs(body)
    hl = title + '\n' + mod.lead(body)
    lead_research = mod.research_cue(hl)
    hl_nodb = re.sub(mod.AGENCY_DATA, ' ', hl)
    lead_other = [k for k, pat in mod.NON_RESEARCH.items() if re.search(pat, hl_nodb, re.I)]
    title_clean = re.sub(r'\s*[-|ㅣ]\s*[^-|ㅣ]{1,25}$', '', title)
    regulator = mod.agency_action(title_clean)
    rshare = sum(bool(re.search(mod.RESEARCH_CUE, p, re.I)) for p in paras) / max(1, len(paras))
    title_specific = bool(re.search(mod.SPECIFIC_CUE, title_clean, re.I))
    if regulator and not title_specific:
        return 'govt_agency_action'
    if lead_research and not lead_other:
        return 'research_report_released'
    if lead_research:
        return 'research_report_released' if rshare >= 0.5 or (regulator and title_specific) else lead_other[0]
    return lead_other[0] if lead_other else 'other_or_enterprise'


def trigger_v1(title, body):
    paras = rules_v1.paragraphs(body)
    hl = title + '\n' + rules_v1.lead(body)
    lead_research = bool(re.search(rules_v1.RESEARCH_CUE, hl, re.I))
    lead_other = [k for k, pat in rules_v1.NON_RESEARCH.items() if re.search(pat, hl, re.I)]
    rshare = sum(bool(re.search(rules_v1.RESEARCH_CUE, p, re.I)) for p in paras) / max(1, len(paras))
    if lead_research and not lead_other:
        return 'research_report_released'
    if lead_research:
        return 'research_report_released' if rshare >= 0.5 else lead_other[0]
    return lead_other[0] if lead_other else 'other_or_enterprise'


def agreement(a, b):
    a, b = list(a), list(b)
    return {'n': len(a), 'agree': sum(x == y for x, y in zip(a, b)), 'accuracy': round(sum(x == y for x, y in zip(a, b)) / len(a), 3),
            'kappa': round(float(cohen_kappa_score(a, b, labels=TYPES)), 3),
            'rows_a_cols_b': [[sum(1 for x, y in zip(a, b) if x == i and y == j) for j in TYPES] for i in TYPES], 'order': [TYPE_KO[t] for t in TYPES]}


HUMAN = {'research': 'research_report_released', 'judicial': 'judicial_action', 'agency': 'govt_agency_action', 'company': 'newsmaker_action_nongovt', 'other': 'other_or_enterprise'}
# Coarser groupings of the five types. Round-1 coders split most often between company news and features
# (alpha .549 on five choices, .795 on research yes/no), so the result is re-tested on boundaries people agree on.
COLLAPSE = {
    'research_vs_rest': lambda t: 'research' if t == 'research_report_released' else 'rest',
    'company_and_feature_merged': lambda t: 'company_or_feature' if t in ('newsmaker_action_nongovt', 'other_or_enterprise') else t,
    'research_and_lawsuit_vs_other_three': lambda t: 'research_or_lawsuit' if t in ('research_report_released', 'judicial_action') else 'agency_company_feature',
    'three_way_research_institution_media': lambda t: {'research_report_released': 'research', 'judicial_action': 'court_or_regulator', 'govt_agency_action': 'court_or_regulator'}.get(t, 'company_or_feature'),
}


def collapsed_limitation(docs, key='type'):
    out = {}
    for name, f in COLLAPSE.items():
        groups = collections.defaultdict(lambda: [0, 0])
        for d in docs:
            g = groups[f(d[key])]
            g[0] += d['limitation']
            g[1] += 1
        t = np.array([[a, n - a] for a, n in groups.values()], dtype=float)
        c, p, dof, _ = chi2_contingency(t, correction=False)
        out[name] = {'groups': {k: {'limitation': int(a), 'articles': int(n), 'share': round(a / n, 3)} for k, (a, n) in groups.items()},
                     'chi2': round(float(c), 2), 'dof': int(dof), 'p': float(p), 'cramers_v': round(cramers_v(t)[0], 3)}
    return out


def krippendorff_alpha_nominal(units):
    """units: list of lists of labels (one list per unit, >= 2 labels). Krippendorff (2004), nominal metric."""
    units = [u for u in units if len(u) >= 2]
    o = collections.Counter()
    for u in units:
        for i, a in enumerate(u):
            for j, b in enumerate(u):
                if i != j:
                    o[(a, b)] += 1 / (len(u) - 1)
    n_c = collections.Counter()
    for (a, _), v in o.items():
        n_c[a] += v
    n = sum(n_c.values())
    do = sum(v for (a, b), v in o.items() if a != b)
    de = sum(n_c[a] * n_c[b] for a in n_c for b in n_c if a != b) / (n - 1)
    return round(1 - do / de, 3) if de else None


def rule_vs_people(paths):
    """Round-1/2 export of the validation site: task R, human_trig in {research, judicial, agency, company, other, unsure}."""
    votes, rule = collections.defaultdict(dict), {}
    for p in paths:
        with open(p, encoding='utf-8-sig', newline='') as f:
            for r in csv.DictReader(f):
                aid = r.get('article_or_pmid') or r.get('pmid_or_article_id') or r.get('article_id') or ''
                if r.get('task') != 'R' or not aid.startswith('A') or r.get('human_trig') not in HUMAN:
                    continue
                votes[aid][r.get('coder')] = HUMAN[r['human_trig']]
                if r.get('rule_trigger'):
                    rule[aid] = r['rule_trigger']
    gold = {}
    for aid, v in votes.items():
        top = collections.Counter(v.values()).most_common(2)
        if len(top) == 1 or top[0][1] > top[1][1]:
            gold[aid] = top[0][0]
    ids = [a for a in gold if a in rule]
    out = {'articles_coded': len(votes), 'with_majority_and_rule_label': len(ids), 'coders': len({c for v in votes.values() for c in v}),
           'inter_coder_alpha': {'five_types': krippendorff_alpha_nominal([list(v.values()) for v in votes.values()]),
                                 **{name: krippendorff_alpha_nominal([[f(x) for x in v.values()] for v in votes.values()]) for name, f in COLLAPSE.items()}}}
    for name, f in (('five_types', lambda t: t), *COLLAPSE.items()):
        g, r = [f(gold[a]) for a in ids], [f(rule[a]) for a in ids]
        cats = sorted(set(g) | set(r))
        out[name] = {'n': len(ids), 'accuracy': round(sum(x == y for x, y in zip(g, r)) / len(ids), 3), 'kappa': round(float(cohen_kappa_score(g, r)), 3),
                     'macro_f1': round(float(f1_score(g, r, average='macro')), 3),
                     'by_type': {TYPE_KO.get(c, c): {'people': g.count(c), 'rule': r.count(c), 'both': sum(x == y == c for x, y in zip(g, r)),
                                                     'precision': round(sum(x == y == c for x, y in zip(g, r)) / r.count(c), 3) if r.count(c) else None,
                                                     'recall': round(sum(x == y == c for x, y in zip(g, r)) / g.count(c), 3) if g.count(c) else None} for c in cats},
                     'rows_people_cols_rule': [[sum(1 for x, y in zip(g, r) if x == i and y == j) for j in cats] for i in cats], 'order': [TYPE_KO.get(c, c) for c in cats]}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--v3-rules')
    ap.add_argument('--codes', nargs='*')
    ap.add_argument('--out', default=str(REPO / 'rq3_type_validity.json'))
    a = ap.parse_args(argv)
    rng = np.random.default_rng(SEED)
    labels = json.loads((ROOT / 'article_labels_internal.json').read_text(encoding='utf-8'))
    live = [x for x in labels if not x['duplicate_of']]
    docs = load(labels)
    status = collections.Counter()
    for x in live:
        f = ROOT / 'raw_news' / f"{x['article_id']}.json"
        status[json.loads(f.read_text(encoding='utf-8')).get('crawl_status', 'unknown') if f.exists() else 'not_fetched'] += 1
    res = {'seed': SEED, 'population': {'candidates_not_duplicate': len(live), 'with_body': len(docs), 'fetch_status': dict(status),
                                        'by_type_candidates': dict(collections.Counter(TYPE_KO[x['trigger']['category']] for x in live)),
                                        'by_type_with_body': dict(collections.Counter(TYPE_KO[d['type']] for d in docs)),
                                        'by_bundle_with_body': dict(collections.Counter(d['bundle'] for d in docs))},
           'lexicon_overlap_check': {'limitation_entries_matching_a_type_cue': [e for e in ('소송', '법원', 'FDA', '식약처', '주가', '출시', '연구팀', '논문', '학술지')
                                                                                if claims.find_conditions(e)['limitation']]}}
    res['A_type_table'] = type_table(docs)
    res['A_type_table']['direct_test'] = direct_test_by_article(docs, rng)
    res['A_type_table']['limitation_on_coarser_types'] = collapsed_limitation(docs)
    # Sensitivity: only articles whose body is at least 80% as long as the body the labels were computed on (2026-10-29)
    whole = [d for d in docs if d['eojeol_stored'] and d['eojeol'] >= 0.8 * d['eojeol_stored']]
    res['A_type_table_whole_body_only'] = type_table(whole)
    types, bundles = [d['type'] for d in docs], [d['bundle'] for d in docs]
    res['B_type_x_bundle'] = {'all_candidates_labels_only': association([x['trigger']['category'] for x in live], [bundle_label(x['exact_groups']) for x in live], rng),
                              'articles_with_body': association(types, bundles, rng),
                              'single_bundle_articles_only': association(*zip(*[(t, b) for t, b in zip(types, bundles) if '+' not in b and b != 'NONE']), rng)}
    full, _ = kmeans_block(docs, rng, mask=False)
    masked, _ = kmeans_block(docs, rng, mask=True)
    res['C_kmeans'] = {'full_text': full, 'adverse_event_words_removed': masked}
    res['C_classifier_recovery'] = classifier_recovery(docs)
    res['D_limitation_adjusted'] = adjusted_limitation(docs)
    for d in docs:
        d['type_v1_today'] = trigger_v1(d['title'], d['body'])
    res['E_rule_robustness'] = {'stored_label_vs_v1_rule_on_todays_body': agreement(types, [d['type_v1_today'] for d in docs])}
    if a.v3_rules:
        spec = importlib.util.spec_from_file_location('rules_v3', a.v3_rules)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        for d in docs:
            d['type_v3'] = trigger_v3(mod, d['title'], d['body'])
        res['E_rule_robustness']['stored_label_vs_v3_rule'] = agreement(types, [d['type_v3'] for d in docs])
        t3 = type_table(docs, 'type_v3')
        t3['direct_test'] = direct_test_by_article(docs, rng, 'type_v3')
        res['E_rule_robustness']['type_table_under_v3_rule'] = t3
        res['E_rule_robustness']['type_v3_x_bundle'] = association([d['type_v3'] for d in docs], bundles, rng)
        res['E_rule_robustness']['limitation_adjusted_under_v3_rule'] = adjusted_limitation(docs, 'type_v3')
    if a.codes:
        res['F_rule_vs_people'] = rule_vs_people(a.codes)
    pathlib.Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    return res


if __name__ == '__main__':
    r = main()
    print(json.dumps({k: r[k] for k in ('population',)}, ensure_ascii=False, indent=1))
