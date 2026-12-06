"""Exploratory: which words do article titles use for the adverse event, compared with bodies and papers?

Hypothesis (formed after reading the titles, so exploratory): titles name a more severe or a broader outcome
than the diagnosis the study is about (NAION -> '실명'). Procedure, each step with its source:

  1. candidates  nouns that are over-represented in the titles of a bundle's articles compared with the bodies
                 of the same articles: weighted log-odds ratio with an informative Dirichlet prior, z-scores
                 (Monroe, Colaresi & Quinn 2008, Political Analysis 16(4), eq. 16-22). The prior is the word
                 distribution of all analysed titles and bodies, scaled to the size of the title corpus.
                 Nouns: kiwipiepy tags NNG, NNP, SL. Nobody picks the words.
  2. classify    candidates that name a health condition are mapped to a MeSH descriptor (table GLOSS: the
                 Korean noun and the English MeSH heading it corresponds to) and compared with the bundle's
                 target descriptor through MeSH tree numbers (NLM lookup service, --mesh):
                   same        the same descriptor (an entry term of the target)
                   broader     an ancestor of the target in the MeSH tree
                   other       a different descriptor that is not an ancestor: another condition, a sign or
                               an outcome (Blindness is not an entry term or ancestor of Optic Neuropathy,
                               Ischemic; Death is not one of Pancreatitis)
  3. compare     share of documents that use the diagnosis term / only the substitute term, in four kinds of
                 text: article titles, article bodies, paper titles, abstracts; Fisher's exact test on
                 'substitute without the diagnosis' in article titles vs paper titles.

Limits: one corpus, small numbers per bundle (9-26 titles); a plain-language title is not by itself an
exaggeration (a lay synonym is legitimate, a more severe outcome is the case of interest); whether a
substitution misleads needs a human reading.

    python scripts/title_keyness.py [--mesh]
Output: results/title_keyness.json (words and counts, no sentences)
"""
import argparse, collections, json, math, pathlib, re, urllib.request

from scipy.stats import fisher_exact

import analyze_rq_en as A
import claims, claims_en

ROOT = pathlib.Path(__file__).parent
REPO = ROOT.parent
BUNDLES = ('NAION', 'PANCREATITIS', 'SUICIDALITY', 'GASTROPARESIS')
TARGET = {'NAION': ('D018917', 'Optic Neuropathy, Ischemic'), 'PANCREATITIS': ('D010195', 'Pancreatitis'),
          'SUICIDALITY': ('D059020', 'Suicidal Ideation'), 'GASTROPARESIS': ('D018589', 'Gastroparesis')}
# Korean noun (as kiwipiepy returns it, compounds joined by '+') -> the MeSH heading it corresponds to, and the
# pattern that finds the same heading in Korean / English text. Only nouns that step 1 returned are listed.
GLOSS = {'실명': ('D001766', 'Blindness', r'실명', r'\bblind(?:ness)?\b'),
         '시력+상실': ('D014786', 'Vision Disorders', r'시력\s*(?:상실|손실|저하|소실|장애)', r'\b(?:vision|visual|sight)\s+(?:loss|impairment)\b'),
         '사망': ('D003643', 'Death', r'사망|숨[지졌]', r'\b(?:death|died|fatal\w*)\b'),
         '위장+질환': ('D005767', 'Gastrointestinal Diseases', r'위장\s*(?:관\s*)?(?:질환|장애|부작용)', r'\bgastrointestinal\s+(?:disease|disorder|adverse)\w*')}
Z_MIN, MIN_TITLES = 1.96, 3


def nouns(kiwi, text):
    return [t.form.lower() if t.tag == 'SL' else t.form for t in kiwi.tokenize(text) if t.tag in ('NNG', 'NNP', 'SL') and len(t.form) > 1]


def log_odds(y1, y2, prior, a0):
    """Monroe et al. (2008): z-score of the log-odds ratio of each word, corpus 1 vs corpus 2."""
    n1, n2, n0, out = sum(y1.values()), sum(y2.values()), sum(prior.values()), {}
    for w in set(y1) | set(y2):
        a = a0 * prior[w] / n0
        if a <= 0:
            continue
        d = math.log((y1[w] + a) / (n1 + a0 - y1[w] - a)) - math.log((y2[w] + a) / (n2 + a0 - y2[w] - a))
        out[w] = d / math.sqrt(1 / (y1[w] + a) + 1 / (y2[w] + a))
    return out


def mesh_trees(uid):
    q = f'PREFIX meshv: <http://id.nlm.nih.gov/mesh/vocab#> PREFIX mesh: <http://id.nlm.nih.gov/mesh/> SELECT ?t WHERE {{ mesh:{uid} meshv:treeNumber ?t }}'
    url = 'https://id.nlm.nih.gov/mesh/sparql?format=JSON&inference=false&query=' + urllib.request.quote(q)
    with urllib.request.urlopen(url, timeout=30) as r:
        return sorted(b['t']['value'].rsplit('/', 1)[1] for b in json.load(r)['results']['bindings'])


def relation(term_trees, target_trees, same):
    if same:
        return 'same'
    if any(t.startswith(x + '.') for x in term_trees for t in target_trees):
        return 'broader'
    return 'other'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--mesh', action='store_true', help='look the descriptors up at id.nlm.nih.gov (network)')
    a = ap.parse_args(argv)
    from kiwipiepy import Kiwi
    kiwi, lex = Kiwi(), claims.load_lexicon()
    docs, _, _ = A.load()
    screen = {x['pmid']: x['title'] for x in json.loads((REPO / 'paper_screening_v2.json').read_text(encoding='utf-8'))}
    T, B, DF, n_t = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter), collections.Counter()
    texts = collections.defaultdict(lambda: collections.defaultdict(list))        # bundle -> kind -> [text per document]
    for d in docs:
        if d['group'] == 'abstract':
            for b in d['bundles']:
                texts[b]['abstract'].append(' '.join(d['sentences']))
                texts[b]['paper_title'].append(screen.get(d['doc_id'], ''))
            continue
        ko = ' '.join(r['text_ko'] for r in d['rows'])
        toks = nouns(kiwi, ko)
        toks += [x + '+' + y for x, y in zip(toks, toks[1:])]                       # adjacent noun pairs ('시력+상실')
        for b in d['bundles'] + ['ALL']:
            (T if d['group'] == 'title' else B)[b].update(toks)
            if d['group'] == 'title':
                DF[b].update(set(toks)); n_t[b] += 1
            texts[b]['article_' + d['group']].append(ko)
    prior = T['ALL'] + B['ALL']
    res = {'method': 'weighted log-odds with informative Dirichlet prior (Monroe, Colaresi & Quinn 2008); prior = all titles + bodies, scaled to the title corpus',
           'thresholds': {'z': Z_MIN, 'min_titles': MIN_TITLES}, 'bundles': {}}
    trees = {}
    if a.mesh:
        for uid in {v[0] for v in TARGET.values()} | {v[0] for v in GLOSS.values()}:
            trees[uid] = mesh_trees(uid)
    for b in BUNDLES + ('ALL',):
        z = log_odds(T[b], B[b], prior, sum(T[b].values()))
        key = sorted(((round(v, 2), w) for w, v in z.items() if v >= Z_MIN and DF[b][w] >= MIN_TITLES), reverse=True)
        out = {'titles': n_t[b], 'title_tokens': sum(T[b].values()), 'body_tokens': sum(B[b].values()),
               'title_key': [{'word': w, 'z': v, 'titles_with_word': DF[b][w], 'title_count': T[b][w], 'body_count': B[b][w]} for v, w in key],
               'body_key': [{'word': w, 'z': round(v, 2), 'title_count': T[b][w], 'body_count': B[b][w]} for w, v in sorted(z.items(), key=lambda x: x[1])[:8]]}
        if b != 'ALL':
            subs = [w for _, w in key if w in GLOSS]
            out['substitute_terms'] = [{'word': w, 'mesh': GLOSS[w][0], 'heading': GLOSS[w][1], 'target': TARGET[b][1],
                                        'relation_to_target': relation(trees[GLOSS[w][0]], trees[TARGET[b][0]], GLOSS[w][0] == TARGET[b][0]) if trees else None,
                                        'tree_numbers': trees.get(GLOSS[w][0]), 'target_tree_numbers': trees.get(TARGET[b][0])} for w in subs]
            diag_ko = lambda s, b=b: claims._has_outcome(claims.normalize_text(s), b, lex)
            diag_en = lambda s, b=b: bool(re.search(claims_en.OUTCOME[b], s, re.I))
            sub_ko = lambda s: any(re.search(GLOSS[w][2], s) for w in subs)
            sub_en = lambda s: any(re.search(GLOSS[w][3], s, re.I) for w in subs)
            use = {}
            for kind, (dg, sb) in {'article_title': (diag_ko, sub_ko), 'article_body': (diag_ko, sub_ko), 'paper_title': (diag_en, sub_en), 'abstract': (diag_en, sub_en)}.items():
                docs_ = texts[b][kind]
                dgn, sbn = [dg(s) for s in docs_], [bool(subs) and sb(s) for s in docs_]
                use[kind] = {'n': len(docs_), 'diagnosis_term': sum(dgn), 'substitute_term': sum(sbn), 'substitute_without_diagnosis': sum(s and not g for s, g in zip(sbn, dgn)),
                             'neither': sum(not s and not g for s, g in zip(sbn, dgn))}
            out['naming'] = use
            if subs:
                t = [[use[k]['substitute_without_diagnosis'], use[k]['n'] - use[k]['substitute_without_diagnosis']] for k in ('article_title', 'paper_title')]
                out['article_titles_vs_paper_titles_fisher_p'] = round(float(fisher_exact(t)[1]), 5)
        res['bundles'][b] = out
    (REPO / 'results').mkdir(exist_ok=True)
    (REPO / 'results' / 'title_keyness.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    for b, o in res['bundles'].items():
        print(b, 'titles', o['titles'], '| title-key:', ', '.join(f"{k['word']} {k['z']} ({k['titles_with_word']})" for k in o['title_key'][:12]))
        if 'naming' in o:
            print('   substitutes', [(s['word'], s['heading'], s['relation_to_target']) for s in o['substitute_terms']], '| naming', json.dumps(o['naming'], ensure_ascii=False), '| p', o.get('article_titles_vs_paper_titles_fisher_p'))
    return res


if __name__ == '__main__':
    main()
