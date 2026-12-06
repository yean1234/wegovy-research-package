"""RQ1-RQ3 with ONE ENGLISH ruler ('English pivot'), plus the translation-preservation check.

Groups
  abstract  paper abstracts, original English (scripts/papers_v2_internal.json; analysis part only, as in
            translate_abstracts.analysis_sentences). Papers: computer-screened 'high priority' records of
            paper_screening_v2.json (not excluded, outcome reported, semaglutide focus) + team rule T1
            (a gastroparesis paper whose title is about gastric emptying / motility / retained contents and
            does not name gastroparesis is left out).
  body      article bodies, Korean -> English (scripts/article_translations.json, translate_articles.py)
  title     article titles, Korean -> English (same file)
Articles: computer-passed set of article_labels_internal.json (topic fit AND research report) whose body
could be fetched. This is a DRY RUN in the sense of analyze_rq.py: not the human-confirmed list.

Ruler: claims_en.py (claim filter; Sumner-2014 strength via certainty_lexicon_en.json; uploaded English
condition lexicon). Narrow filter = main, broad filter = sensitivity, as in the Korean analysis.

Preservation check (article side only, where translation happened): every Korean unit is also coded with
the Korean lexicon (claims.py, config/lexicon_ko.yaml) and compared with the English code of its
translation: claim-filter agreement, strength agreement (Cohen's kappa), confusion table, LaBSE similarity.
Disagreement mixes two things - translation shift and the difference between the two lexicons.

Output: results/rq_en_results.json (numbers only), results/en_*.png when matplotlib is installed.
"""
import collections, itertools, json, math, pathlib, random, re

import numpy as np
from sklearn.cluster import KMeans
from sklearn.decomposition import LatentDirichletAllocation
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer
from sklearn.metrics import cohen_kappa_score, silhouette_score

import claims, claims_en
from translate_abstracts import analysis_sentences

ROOT = pathlib.Path(__file__).parent
REPO = ROOT.parent
SEED = 20261205
BUNDLES = ['NAION', 'PANCREATITIS', 'SUICIDALITY', 'GASTROPARESIS']
S4 = claims_en.STRENGTHS
CONDS = claims_en.CONDITIONS
# Team decision recorded in the 2026-12-03 report: the PET/CT case (41650160) is left out under T1.
T1_TEAM = {'41650160'}
T1 = re.compile(r'gastric\s+emptying|motility|residual\s+gastric|retained\s+gastric|gastric\s+content|transit', re.I)


def load():
    meta = {}
    screen = json.loads((REPO / 'paper_screening_v2.json').read_text(encoding='utf-8'))
    internal = json.loads((ROOT / 'papers_v2_internal.json').read_text(encoding='utf-8'))
    papers, t1 = collections.defaultdict(lambda: {'bundles': []}), []
    for x in screen:
        if x['exclude'] or not (x['auto_outcome_reported'] and x['auto_semaglutide_focus']):
            continue
        if x['side_effect'] == 'GASTROPARESIS' and (x['pmid'] in T1_TEAM or (T1.search(x['title']) and not re.search('gastroparesis', x['title'], re.I))):
            t1.append(x['pmid'])
            continue
        key = f"{x['side_effect']}:{x['pmid']}"
        if key in internal:
            papers[x['pmid']]['bundles'].append(x['side_effect'])
            papers[x['pmid']]['sections'] = internal[key]['sections']
    docs = []
    for pmid, p in sorted(papers.items()):
        sents = [r['text_en'] for r in analysis_sentences({'pmid': pmid, 'sections': p['sections']})]
        docs.append({'group': 'abstract', 'doc_id': pmid, 'bundles': p['bundles'], 'sentences': sents})
    meta['papers'] = {'n': len(papers), 'per_bundle': dict(collections.Counter(b for p in papers.values() for b in p['bundles'])), 't1_excluded': t1}
    labels = {x['article_id']: x for x in json.loads((ROOT / 'article_labels_internal.json').read_text(encoding='utf-8'))}
    tr = json.loads((ROOT / 'article_translations.json').read_text(encoding='utf-8'))
    by = collections.defaultdict(list)
    for r in tr['rows']:
        by[r['article_id']].append(r)
    for aid, rows in sorted(by.items()):
        bundles = [g for g, v in labels[aid]['bundle_fit'].items() if v['fit']]
        body = sorted((r for r in rows if r['unit'] == 'body'), key=lambda r: r['position'])
        title = [r for r in rows if r['unit'] == 'title']
        docs.append({'group': 'body', 'doc_id': aid, 'bundles': bundles, 'sentences': [r['text_en'] for r in body], 'rows': body})
        docs.append({'group': 'title', 'doc_id': aid, 'bundles': bundles, 'sentences': [r['text_en'] for r in title], 'rows': title})
    wanted = [a for a, x in labels.items() if not x['duplicate_of'] and x['research_report'] == 'yes' and any(v['fit'] for v in x['bundle_fit'].values())]
    meta['articles'] = {'computer_passed': len(wanted), 'with_body_and_translation': len(by),
                        'per_bundle': dict(collections.Counter(b for d in docs if d['group'] == 'body' for b in d['bundles'])),
                        'translation': {k: tr[k] for k in ('method', 'systems', 'date')}}
    return docs, meta, tr


def code(docs, **kw):
    out = []
    for d in docs:
        c = [claims_en.code_sentence(s, **kw) for s in d['sentences']]
        out.append({**d, 'coded': c})
    return out


def shares(coded_docs):
    """Pooled counts over claim sentences."""
    cl = [c for d in coded_docs for c in d['coded'] if c['is_claim']]
    n = len(cl)
    cnt = collections.Counter(c['strength'] or 'uncoded' for c in cl)
    return {'n_docs': len(coded_docs), 'n_sentences': sum(len(d['coded']) for d in coded_docs), 'n_claims': n,
            'docs_with_claim': sum(any(c['is_claim'] for c in d['coded']) for d in coded_docs),
            **{k: cnt.get(k, 0) for k in S4 + ['uncoded']}, 'hedge': sum(bool(c['hedges']) for c in cl)}


def boot_ci(coded_docs, key, rng, B=2000):
    """Bootstrap over documents (sentences of one document are not independent)."""
    per = [(sum(1 for c in d['coded'] if c['is_claim'] and ((c['strength'] or 'uncoded') == key if key != 'hedge' else bool(c['hedges']))),
            sum(c['is_claim'] for c in d['coded'])) for d in coded_docs]
    per = [p for p in per if p[1]]
    if not per:
        return [None, None]
    vals = []
    for _ in range(B):
        s = [per[rng.randrange(len(per))] for _ in per]
        den = sum(b for _, b in s)
        vals.append(sum(a for a, _ in s) / den)
    vals.sort()
    return [round(vals[int(.025 * B)], 3), round(vals[int(.975 * B) - 1], 3)]


def _per_doc(coded_docs, key):
    per = [(sum(1 for c in d['coded'] if c['is_claim'] and ((c['strength'] or 'uncoded') == key if key != 'hedge' else bool(c['hedges']))),
            sum(c['is_claim'] for c in d['coded'])) for d in coded_docs]
    return [p for p in per if p[1]]


def boot_diff(a_docs, b_docs, key, rng, B=2000):
    """Share in b minus share in a, with a document-level bootstrap interval (each group resampled on its own)."""
    a, b = _per_doc(a_docs, key), _per_doc(b_docs, key)
    if not a or not b:
        return None
    share = lambda s: sum(x for x, _ in s) / sum(n for _, n in s)
    vals = sorted(share([b[rng.randrange(len(b))] for _ in b]) - share([a[rng.randrange(len(a))] for _ in a]) for _ in range(B))
    return {'diff': round(share(b) - share(a), 3), 'ci': [round(vals[int(.025 * B)], 3), round(vals[int(.975 * B) - 1], 3)]}


def chi2(table):
    """Pearson chi-square on a 2 x k table of counts, columns with zero total dropped. -> (chi2, df, p)."""
    from scipy.stats import chi2_contingency
    t = np.array(table, dtype=float)
    t = t[:, t.sum(0) > 0]
    if t.shape[1] < 2 or (t.sum(1) == 0).any():
        return None
    c, p, df, _ = chi2_contingency(t)
    return {'chi2': round(float(c), 2), 'df': int(df), 'p': round(float(p), 4), 'min_expected': round(float(_.min()), 2)}


def rq1(docs, rng):
    out = {}
    for name, kw in (('narrow', {}), ('broad', {'broad_drug': True, 'broad_outcome': True})):
        cd = code(docs, **kw)
        g = {grp: [d for d in cd if d['group'] == grp] for grp in ('abstract', 'body', 'title')}
        res = {grp: shares(v) for grp, v in g.items()}
        for grp, v in g.items():
            res[grp]['ci'] = {k: boot_ci(v, k, rng) for k in S4 + ['uncoded', 'hedge']}
        row = lambda grp: [res[grp][k] for k in S4 + ['uncoded']]
        res['tests'] = {'abstract_vs_body': chi2([row('abstract'), row('body')]), 'body_vs_title': chi2([row('body'), row('title')]),
                        'abstract_vs_title': chi2([row('abstract'), row('title')])}
        res['body_minus_abstract'] = {k: boot_diff(g['abstract'], g['body'], k, rng) for k in S4 + ['uncoded', 'hedge']}
        res['title_minus_body'] = {k: boot_diff(g['body'], g['title'], k, rng) for k in S4 + ['uncoded', 'hedge']}
        rank = {'direct': 4, 'possible': 3, 'association': 2, 'none': 1}
        strongest = lambda d: max((rank[c['strength']] for c in d['coded'] if c['is_claim'] and c['strength']), default=0)
        tb = {d['doc_id']: strongest(d) for d in g['body']}
        tt = {d['doc_id']: strongest(d) for d in g['title']}
        pairs = [(tt[a], tb[a]) for a in tt if tt[a] and tb.get(a)]
        res['paired_title_vs_body'] = {'pairs': len(pairs), 'title_stronger': sum(t > b for t, b in pairs), 'same': sum(t == b for t, b in pairs), 'title_weaker': sum(t < b for t, b in pairs)}
        out[name] = res
    return out


def mcnemar(b, c):
    from scipy.stats import binomtest
    return None if b + c == 0 else round(float(binomtest(min(b, c), b + c, 0.5).pvalue), 4)


def rq2(docs):
    cd = code(docs)
    out = {}
    for field in ('conditions', 'conditions_ext'):
        cats = CONDS + (['population_specific'] if field == 'conditions' else [])
        has = lambda d, k: any(c[field].get(k) for c in d['coded'])
        res = {'overall': {}, 'per_bundle': {}, 'paired_body_title': {}}
        for grp in ('abstract', 'body', 'title'):
            ds = [d for d in cd if d['group'] == grp]
            res['overall'][grp] = {'n': len(ds), **{k: sum(has(d, k) for d in ds) for k in cats}}
            for b in BUNDLES:
                bs = [d for d in ds if b in d['bundles']]
                res['per_bundle'].setdefault(b, {})[grp] = {'n': len(bs), **{k: sum(has(d, k) for d in bs) for k in cats}}
        body = {d['doc_id']: d for d in cd if d['group'] == 'body'}
        title = {d['doc_id']: d for d in cd if d['group'] == 'title'}
        for k in cats:
            bo = sum(has(body[a], k) and not has(title[a], k) for a in body)
            to = sum(has(title[a], k) and not has(body[a], k) for a in body)
            res['paired_body_title'][k] = {'body_only': bo, 'title_only': to, 'both': sum(has(title[a], k) and has(body[a], k) for a in body), 'mcnemar_p': mcnemar(bo, to)}
        na, nb = res['overall']['abstract']['n'], res['overall']['body']['n']
        res['abstract_vs_body'] = {k: chi2([[res['overall']['abstract'][k], na - res['overall']['abstract'][k]], [res['overall']['body'][k], nb - res['overall']['body'][k]]]) for k in cats}
        out[field] = res
    return out


STOP_TOPIC = re.compile(r'\b(?:wegovy|semaglutide|ozempic|rybelsus|saxenda|mounjaro|zepbound|tirzepatide|liraglutide|glp|naion|optic|neuropathy|isch\w+|blind\w*|vision|visual|eye\w*|sight|pancrea\w+|gastropare\w+|stomach|gastric|gastrointestinal|bowel|intestinal|obstruction|suicid\w+|self|harm|depress\w+|mental|psychiatric|thoughts?)\b', re.I)


def cramers_v(table):
    from scipy.stats import chi2_contingency
    t = np.array(table, dtype=float)
    t = t[t.sum(1) > 0][:, t.sum(0) > 0]
    if min(t.shape) < 2:
        return None
    c = chi2_contingency(t)[0]
    return round(float(math.sqrt(c / (t.sum() * (min(t.shape) - 1)))), 2)


def rq3(docs, field='conditions'):
    body = [d for d in code(docs) if d['group'] == 'body']
    primary = [d['bundles'][0] if len(d['bundles']) == 1 else '+'.join(sorted(d['bundles'])) for d in body]
    out = {'n': len(body), 'bundle_labels': dict(collections.Counter(primary))}
    for name, prep in (('full_text', lambda t: t), ('topic_words_removed', lambda t: STOP_TOPIC.sub(' ', t))):
        texts = [prep(' '.join(d['sentences'])) for d in body]
        vec = TfidfVectorizer(stop_words='english', min_df=2, max_df=0.9, sublinear_tf=True, token_pattern=r'(?u)\b[a-zA-Z][a-zA-Z-]{2,}\b')
        X = vec.fit_transform(texts)
        sil = {}
        for k in range(2, min(9, len(body) - 1)):
            km = KMeans(n_clusters=k, n_init=20, random_state=SEED).fit(X)
            sil[k] = round(float(silhouette_score(X, km.labels_, metric='cosine')), 3)
        k = max(sil, key=sil.get)
        km = KMeans(n_clusters=k, n_init=20, random_state=SEED).fit(X)
        terms = np.array(vec.get_feature_names_out())
        cats = sorted(set(primary))
        table = [[sum(1 for l, p in zip(km.labels_, primary) if l == c and p == b) for b in cats] for c in range(k)]
        clusters = []
        for c in range(k):
            members = [d for d, l in zip(body, km.labels_) if l == c]
            cl = [x for d in members for x in d['coded'] if x['is_claim']]
            cnt = collections.Counter(x['strength'] or 'uncoded' for x in cl)
            clusters.append({'cluster': c, 'n': len(members), 'top_terms': terms[np.argsort(-km.cluster_centers_[c])[:10]].tolist(),
                             'bundles': dict(collections.Counter(p for p, l in zip(primary, km.labels_) if l == c)),
                             'claims': len(cl), **{s: cnt.get(s, 0) for s in S4 + ['uncoded']},
                             'conditions_docs': {kk: sum(any(x[field].get(kk) for x in d['coded']) for d in members) for kk in CONDS}})
        cv = CountVectorizer(stop_words='english', min_df=2, max_df=0.9, token_pattern=r'(?u)\b[a-zA-Z][a-zA-Z-]{2,}\b')
        C = cv.fit_transform(texts)
        lda = LatentDirichletAllocation(n_components=min(4, len(body)), random_state=SEED, max_iter=50).fit(C)
        lt = np.array(cv.get_feature_names_out())
        dom = lda.transform(C).argmax(1)
        out[name] = {'vocabulary': len(terms), 'silhouette_by_k': sil, 'k': k, 'cramers_v_cluster_x_bundle': cramers_v(table), 'bundle_columns': cats, 'table': table, 'clusters': clusters,
                     'lda_topics': [lt[np.argsort(-comp)[:10]].tolist() for comp in lda.components_],
                     'cramers_v_lda_x_bundle': cramers_v([[sum(1 for t, p in zip(dom, primary) if t == c and p == b) for b in cats] for c in range(min(4, len(body)))])}
    return out


def preservation(tr):
    lex = claims.load_lexicon()
    rows = tr['rows']
    out = {'units': len(rows), 'by_unit': {}}
    out['selected_system'] = dict(collections.Counter(r['selected'].split('#')[0] for r in rows))
    out['selection_changed_from_first_beam'] = sum(r['text_en'] != r['text_en_baseline'] for r in rows)
    examples = []
    for unit in ('body', 'title', 'all'):
        rs = [r for r in rows if unit == 'all' or r['unit'] == unit]
        res = {'n': len(rs), 'labse_median': round(float(np.median([r['labse'] for r in rs])), 3),
               'labse_p10': round(float(np.percentile([r['labse'] for r in rs], 10)), 3), 'labse_below_0.6': sum(r['labse'] < .6 for r in rs)}
        for variant, field in (('selected', 'text_en'), ('first_beam', 'text_en_baseline')):
            ko = [claims.code_sentence(r['text_ko'], None, lex) for r in rs]
            en = [claims_en.code_sentence(r[field]) for r in rs]
            kc, ec = [bool(k['is_claim']) for k in ko], [e['is_claim'] for e in en]
            both = [(k['strength'] or 'uncoded', e['strength'] or 'uncoded') for k, e in zip(ko, en) if k['is_claim'] and e['is_claim']]
            cats = S4 + ['uncoded']
            conf = [[sum(1 for a, b in both if a == i and b == j) for j in cats] for i in cats]
            allu = [(k['strength'] or 'uncoded', e['strength'] or 'uncoded') for k, e in zip(ko, en)]
            res[variant] = {
                'claim_filter': {'ko_only': sum(a and not b for a, b in zip(kc, ec)), 'en_only': sum(b and not a for a, b in zip(kc, ec)), 'both': sum(a and b for a, b in zip(kc, ec)),
                                 'kappa': round(float(cohen_kappa_score(kc, ec)), 3) if len(set(kc)) > 1 and len(set(ec)) > 1 else None},
                'strength_on_shared_claims': {'n': len(both), 'agree': sum(a == b for a, b in both),
                                              'kappa': round(float(cohen_kappa_score([a for a, _ in both], [b for _, b in both], labels=cats)), 3) if len(both) > 1 else None,
                                              'rows_ko_cols_en': conf, 'categories': cats},
                'strength_all_units': {'n': len(allu), 'agree': sum(a == b for a, b in allu), 'kappa': round(float(cohen_kappa_score([a for a, _ in allu], [b for _, b in allu], labels=cats)), 3)},
                'en_stronger': sum(1 for a, b in both if b != 'uncoded' and a != 'uncoded' and S4.index(b) < S4.index(a)),
                'en_weaker': sum(1 for a, b in both if b != 'uncoded' and a != 'uncoded' and S4.index(b) > S4.index(a)),
            }
            if variant == 'selected' and unit != 'all':
                for r, k, e in zip(rs, ko, en):
                    if k['is_claim'] and e['is_claim'] and (k['strength'] or 'uncoded') != (e['strength'] or 'uncoded'):
                        examples.append({'uid': r['uid'], 'unit': r['unit'], 'ko': k['strength'] or 'uncoded', 'en': e['strength'] or 'uncoded', 'en_cues': e['cues'], 'text_ko': r['text_ko'], 'text_en': r['text_en']})
        out['by_unit'][unit] = res
    # document-level condition agreement: Korean lexicon on the source vs uploaded / extended English lexicon on the translation
    map_ko = {'population': 'population', 'dose': 'dose', 'duration': 'duration', 'design': 'design', 'limitation': 'limitation'}
    byart = collections.defaultdict(list)
    for r in rows:
        if r['unit'] == 'body':
            byart[r['article_id']].append(r)
    cond = {}
    for k in map_ko:
        ko = [any(claims.find_conditions(r['text_ko'], lex).get(k) for r in rs) for rs in byart.values()]
        row = {'ko_docs': sum(ko)}
        for field, kk in (('conditions', 'population_specific' if k == 'population' else k), ('conditions_ext', k)):
            en = [any(claims_en.code_sentence(r['text_en'])[field].get(kk) for r in rs) for rs in byart.values()]
            row[field] = {'en_docs': sum(en), 'agree': sum(a == b for a, b in zip(ko, en)),
                          'kappa': round(float(cohen_kappa_score(ko, en)), 3) if len(set(ko)) > 1 and len(set(en)) > 1 else None}
        cond[k] = row
    out['conditions_doc_level'] = {'n_docs': len(byart), **cond}
    return out, examples


def sumner_unit(docs, lead=2):
    """Strongest statement per document in the unit Sumner et al. (2014) coded: news = title + first two
    sentences, paper = abstract (we have no discussion sections). 'stronger statements trumped weaker ones'.
    Exploratory: the unit was chosen after seeing that article titles alone rarely carry a strength cue."""
    order = ['direct', 'possible', 'association', 'none', 'uncoded']
    out = {}
    for filt, kw in (('narrow', {}), ('broad', {'broad_drug': True, 'broad_outcome': True})):
        cd = code(docs, **kw)
        per = {'article_title_lead': collections.defaultdict(list), 'abstract': collections.defaultdict(list), 'article_body': collections.defaultdict(list)}
        for d in cd:
            claims_ = [c['strength'] or 'uncoded' for c in d['coded'] if c['is_claim']]
            if d['group'] == 'abstract':
                per['abstract'][d['doc_id']] += claims_
            else:
                head = d['coded'] if d['group'] == 'title' else d['coded'][:lead]
                per['article_title_lead'][d['doc_id']] += [c['strength'] or 'uncoded' for c in head if c['is_claim']]
                if d['group'] == 'body':
                    per['article_body'][d['doc_id']] += claims_
        tab = {u: dict(collections.Counter(min(v, key=order.index) if v else 'noclaim' for v in docs_.values())) for u, docs_ in per.items()}
        row = lambda u: [tab[u].get('direct', 0) + tab[u].get('possible', 0), tab[u].get('association', 0) + tab[u].get('none', 0)]
        (a, b), (c, e) = row('article_title_lead'), row('abstract')
        from scipy.stats import fisher_exact
        out[filt] = {'strongest_per_document': tab, 'docs': {u: len(v) for u, v in per.items()},
                     'causal_vs_noncausal_among_docs_with_a_cue': {'article_title_lead': [a, b], 'abstract': [c, e], 'fisher_exact_p': round(float(fisher_exact([[a, b], [c, e]])[1]), 4)}}
    return out


def main():
    rng = random.Random(SEED)
    docs, meta, tr = load()
    pres, examples = preservation(tr)
    # Rule fixed before the article results were seen (docs/translation_method.md section 4): the English condition
    # lexicon that agrees better (document-level kappa) with the Korean lexicon on the Korean source is the main one.
    cd = pres['conditions_doc_level']
    wins = sum((cd[k]['conditions_ext']['kappa'] or 0) > (cd[k]['conditions']['kappa'] or 0) for k in cd if k != 'n_docs') - \
        sum((cd[k]['conditions_ext']['kappa'] or 0) < (cd[k]['conditions']['kappa'] or 0) for k in cd if k != 'n_docs')
    field = 'conditions_ext' if wins > 0 else 'conditions'
    # Sensitivity: the first MADLAD beam instead of the LaBSE-selected candidate.
    first_beam = [d if d['group'] == 'abstract' else {**d, 'sentences': [r['text_en_baseline'] for r in d['rows']]} for d in docs]
    fb = rq1(first_beam, rng)
    # Sensitivity: the optional effect-measure rule of claims_en (N-fold form, ratio form, both). Not the main run.
    em = {}
    for name, forms in (('nfold_only', ('nfold',)), ('ratio_only', ('ratio',)), ('both', ('nfold', 'ratio'))):
        em[name] = {}
        for filt, kw in (('narrow', {}), ('broad', {'broad_drug': True, 'broad_outcome': True})):
            cd = code(docs, effect_measure_rule=True, forms=forms, **kw)
            sh = {g: shares([d for d in cd if d['group'] == g]) for g in ('abstract', 'body', 'title')}
            for g in sh:
                sh[g]['filled_by_rule'] = sum(c['by_effect_measure_rule'] for d in cd if d['group'] == g for c in d['coded'] if c['is_claim'])
            em[name][filt] = {**sh, 'abstract_vs_body': chi2([[sh[g][k] for k in S4 + ['uncoded']] for g in ('abstract', 'body')])}
    res = {'meta': meta, 'main_condition_lexicon': field, 'rq1': rq1(docs, rng), 'rq2': rq2(docs), 'rq3': rq3(docs, field), 'preservation': pres, 'sensitivity_effect_measure': em, 'exploratory_sumner_unit': sumner_unit(docs),
           'sensitivity_first_beam': {'rq1': {f: {g: {k: v for k, v in fb[f][g].items() if k != 'ci'} for g in ('body', 'title')} | {'tests': fb[f]['tests'], 'body_minus_abstract': fb[f]['body_minus_abstract']} for f in fb},
                                      'rq2': {f: rq2(first_beam)[f]['overall'] for f in ('conditions', 'conditions_ext')}}}
    out = REPO / 'results'
    out.mkdir(exist_ok=True)
    (out / 'rq_en_results.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    (out / 'en_disagreements_internal.json').write_text(json.dumps(examples, ensure_ascii=False, indent=1), encoding='utf-8')   # article text: not committed
    print(json.dumps({'meta': meta, 'rq1_narrow': {g: {k: v for k, v in res['rq1']['narrow'][g].items() if k != 'ci'} for g in ('abstract', 'body', 'title')}}, ensure_ascii=False, indent=1))
    return res


if __name__ == '__main__':
    main()
