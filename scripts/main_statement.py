"""Exploratory: the main statement of each document, with the headline-first rule of Yu, Wang, Guo & Li (2020).

Problem this addresses: article titles rarely contain a sentence the strength lexicon can read (12 of 58
titles are claim sentences under the narrow filter), so "strength of the title" cannot be measured on titles
alone. Three earlier studies met the same problem and solved it at the level of the document:

  Sumner et al. 2014 (BMJ)     news = "the title and first two sentences as their main statements", coded by
                               people, "stronger statements trumped weaker ones"
  Yu et al. 2020 (COLING)      press release = headline + first two sentences ("three-sentence opening
                               section", inverted pyramid). 15.6 % of their annotated headlines were "not
                               claim"; then the first and second sentence carry the main claim (their Fig. 2).
                               Separate classifiers per genre: one trained on press-release openings
                               (headlines included), one on conclusion sentences of abstracts.
  Buhse et al. 2018 (PLoS ONE) headline and text body coded separately by people, then compared.

What this script does (English pivot: abstracts in English, article sentences translated from Korean)
  1. classifiers   TF-IDF + linear SVM (optionally BERT) trained on Yu et al.'s two human-labelled corpora
                   (NOT copied into this repository):
                     data/annotated_eureka.csv   2,076 press-release opening sentences, 692 of them headlines
                     data/annotated_pubmed.csv   3,061 conclusion sentences of PubMed abstracts
                   labels there: 0 not claim / no relationship, 1 correlational, 2 conditional causal, 3 direct causal
                   5-fold CV accuracy is reported, for the press-release model separately on headlines.
  2. article       main statement = label of the title if the title is a claim, otherwise the stronger of the
                   first two body sentences, otherwise "not claim"  (headline first, lead as fallback)
  3. paper         strongest label over the abstract's analysis sentences that name the drug and the adverse
                   event (broad claim filter); Yu et al.'s "correlational only" = some correlational sentence
                   and no causal one.
  4. the same aggregation with the strength lexicon (certainty_lexicon_en.json), for comparison.
  5. tables        share of documents whose main statement is direct causal / conditional / correlational,
                   articles vs papers, with Fisher's exact test on direct causal vs other claims.

Not a measurement of exaggeration: articles are not paired with the papers they report (Sumner, Yu and Buhse
all paired them). The classifiers were trained on English press releases and abstracts; machine-translated
Korean headlines are out of domain. Read the output as a robustness check of the direction, not as a rate.

    python scripts/main_statement.py --corpus-dir /path/to/correlation-to-causation-exaggeration/data [--bert bert-base-cased]
Output: results/main_statement.json (numbers only)
"""
import argparse, collections, csv, json, pathlib

import numpy as np
from scipy.stats import fisher_exact
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import StratifiedKFold

import analyze_rq_en as A
import claims_en
from benchmark_yu2019 import svm

ROOT = pathlib.Path(__file__).parent
LAB = {'0': 'not_claim', '1': 'association', '2': 'possible', '3': 'direct'}
ORDER = ['direct', 'possible', 'association', 'not_claim']          # strongest first
CLAIM = ORDER[:3]
SEED = 20261205
BROAD = {'broad_drug': True, 'broad_outcome': True}


def read_corpus(path):
    rows = list(csv.DictReader(open(path, encoding='utf-8')))
    return [r['sentence'] for r in rows], [LAB[r['label']] for r in rows], [r.get('sentId', '').endswith('-title') for r in rows]


def cv(sents, gold, is_title=None):
    pred = np.empty(len(sents), dtype=object)
    for tr, te in StratifiedKFold(5, shuffle=True, random_state=SEED).split(sents, gold):
        pred[te] = svm().fit([sents[i] for i in tr], [gold[i] for i in tr]).predict([sents[i] for i in te])
    out = {'n': len(sents), 'accuracy': round(float(accuracy_score(gold, pred)), 3), 'macro_f1': round(float(f1_score(gold, pred, average='macro')), 3)}
    if is_title and any(is_title):
        idx = [i for i, t in enumerate(is_title) if t]
        g, p = [gold[i] for i in idx], [pred[i] for i in idx]
        out['headlines'] = {'n': len(idx), 'accuracy': round(float(accuracy_score(g, p)), 3), 'gold_not_claim_share': round(g.count('not_claim') / len(g), 3),
                            'gold': dict(collections.Counter(g)), 'direct_precision': round(sum(a == b == 'direct' for a, b in zip(g, p)) / max(1, p.count('direct')), 3),
                            'direct_recall': round(sum(a == b == 'direct' for a, b in zip(g, p)) / max(1, g.count('direct')), 3)}
    return out


def strongest(labels):
    labels = [x for x in labels if x in CLAIM]
    return min(labels, key=ORDER.index) if labels else 'not_claim'


def article_main(title_label, lead_labels):
    """Headline first (Yu et al. 2020, Fig. 2, generalised from 'direct causal?' to the label itself)."""
    if title_label in CLAIM:
        return title_label, 'title'
    s = strongest(lead_labels)
    return (s, 'lead') if s != 'not_claim' else ('not_claim', 'none')


def lex_label(sentence, **kw):
    c = claims_en.code_sentence(sentence, **kw)
    return c['strength'] if c['is_claim'] and c['strength'] in CLAIM else 'not_claim'


def tables(art, pap):
    """art: {doc: (label, source)}, pap: {doc: label} -> counts and the direct-causal comparison."""
    a, p = collections.Counter(v[0] for v in art.values()), collections.Counter(pap.values())
    src = collections.Counter(v[1] for v in art.values())
    row = lambda c: [c.get('direct', 0), c.get('possible', 0) + c.get('association', 0)]
    t = [row(a), row(p)]
    share = lambda r: round(r[0] / sum(r), 3) if sum(r) else None
    return {'articles': {k: a.get(k, 0) for k in ORDER}, 'article_main_statement_from': dict(src), 'papers': {k: p.get(k, 0) for k in ORDER},
            'direct_among_documents_with_a_claim': {'articles': f'{t[0][0]}/{sum(t[0])}', 'papers': f'{t[1][0]}/{sum(t[1])}', 'article_share': share(t[0]), 'paper_share': share(t[1]),
                                                    'fisher_exact_p': round(float(fisher_exact(t)[1]), 4) if all(sum(r) for r in t) else None},
            'papers_correlational_only': p.get('association', 0)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--corpus-dir', required=True, help='data/ of github.com/junwang4/correlation-to-causation-exaggeration')
    ap.add_argument('--bert', default=None, help='also fine-tune this model on each corpus (CPU: about an hour per corpus)')
    a = ap.parse_args(argv)
    d = pathlib.Path(a.corpus_dir)
    pr_s, pr_y, pr_t = read_corpus(d / 'annotated_eureka.csv')
    pm_s, pm_y, _ = read_corpus(d / 'annotated_pubmed.csv')
    docs, _, _ = A.load()
    titles = {x['doc_id']: (x['sentences'][0] if x['sentences'] else '') for x in docs if x['group'] == 'title'}
    leads = {x['doc_id']: x['sentences'][:2] for x in docs if x['group'] == 'body'}
    abstracts = {x['doc_id']: x['sentences'] for x in docs if x['group'] == 'abstract'}
    on_topic = lambda s: claims_en.code_sentence(s, **BROAD)['is_claim']
    res = {'source': 'Yu, Wang, Guo & Li 2020 (COLING), github.com/junwang4/correlation-to-causation-exaggeration',
           'classifier_cv': {'press_release_openings': cv(pr_s, pr_y, pr_t), 'pubmed_conclusions': cv(pm_s, pm_y)},
           'documents': {'articles': len(titles), 'papers': len(abstracts)}, 'rulers': {}}
    art_ids, pap_ids = sorted(titles), sorted(abstracts)
    flat_lead = [(i, s) for i in art_ids for s in leads.get(i, [])]
    flat_abs = [(i, s) for i in pap_ids for s in abstracts[i]]

    def run(name, title_fn, lead_fn, abs_fn):
        tl, ll, al = title_fn([titles[i] for i in art_ids]), lead_fn([s for _, s in flat_lead]), abs_fn([s for _, s in flat_abs])
        for variant, keep in (('titles_as_they_are', lambda s: True), ('titles_naming_drug_and_event', on_topic)):
            art = {}
            for i, t in zip(art_ids, tl):
                lead = [lab for (j, s), lab in zip(flat_lead, ll) if j == i and on_topic(s)]
                art[i] = article_main(t if keep(titles[i]) else 'not_claim', lead)
            pap = {i: strongest([lab for (j, s), lab in zip(flat_abs, al) if j == i and on_topic(s)]) for i in pap_ids}
            res['rulers'].setdefault(name, {})[variant] = tables(art, pap)
        res['rulers'][name]['title_labels'] = dict(collections.Counter(tl))

    lex = lambda xs: [lex_label(s, **BROAD) for s in xs]
    run('lexicon', lambda xs: [claims_en.code_sentence(s, **BROAD)['strength'] if claims_en.code_sentence(s, **BROAD)['strength'] in CLAIM else 'not_claim' for s in xs], lex, lex)
    m_pr, m_pm = svm().fit(pr_s, pr_y), svm().fit(pm_s, pm_y)
    run('svm_genre_specific', lambda xs: list(m_pr.predict(xs)), lambda xs: list(m_pr.predict(xs)), lambda xs: list(m_pm.predict(xs)))
    if a.bert:
        from benchmark_yu2019 import L, bert
        back = {'no_relationship': 'not_claim'}
        conv = lambda ys: [{'not_claim': 'no_relationship'}.get(y, y) for y in ys]
        h1, p1 = bert(a.bert, pr_s, conv(pr_y), [titles[i] for i in art_ids] + [s for _, s in flat_lead])
        h2, p2 = bert(a.bert, pm_s, conv(pm_y), [s for _, s in flat_abs])
        p1, p2 = [back.get(x, x) for x in p1], [back.get(x, x) for x in p2]
        res['classifier_cv']['bert_heldout'] = {'model': a.bert, 'press_release_openings': {k: h1[k] for k in ('n', 'accuracy', 'macro_f1')}, 'pubmed_conclusions': {k: h2[k] for k in ('n', 'accuracy', 'macro_f1')}}
        n = len(art_ids)
        run('bert_genre_specific', lambda xs: p1[:n], lambda xs: p1[n:], lambda xs: p2)
    out = ROOT.parent / 'results'
    out.mkdir(exist_ok=True)
    (out / 'main_statement.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return res


if __name__ == '__main__':
    main()
