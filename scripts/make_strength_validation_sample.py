"""Round-4 (short form) human-validation sample: do the strength lexicons read sentences the way people do?

This replaces make_lexicon_validation_sample.py for the coding that is actually run. What changed and why
(docs/strength_validation.md):
  - Only what RQ1 counts is asked: (1) does the sentence state a relation between the drug and the adverse
    event, (2) how strongly. Direction and attribution (asked in the long form) are not used by any reported
    result, so they are left out.
  - One human label per sentence scores BOTH rulers. Coders read the original text (Korean article sentence,
    English abstract sentence). The Korean lexicon (claims.py, config/lexicon_ko.yaml) is scored on the
    Korean text; the English lexicon (claims_en.py, certainty_lexicon_en.json) is scored on the abstract
    sentence itself and, for article sentences, on their English translation (article_translations.json).
  - A stratum for the optional effect-measure rule (claims_en.effect_measure): claim sentences without a
    strength cue in the English lexicon that report "N-fold / N times" or a ratio measure (HR, OR, RR).

Pool (this computer): the 58 analysed articles with a body and a translation (titles and body sentences),
and the analysis sentences of the 153 abstracts (analyze_rq_en.load). Only sentences that name one of the
four adverse events, narrow or broad terms, in the language they are shown in.

Strata: group x
  effect_measure   claim sentence (narrow filter of the group's own ruler or of the English ruler), no cue in
                   the English lexicon, an effect measure in the English text
  direct / possible / association / none / uncoded   claim sentence under the narrow filter, by the group's
                   own ruler (articles: Korean lexicon on the Korean text; abstracts: English lexicon)
  broad_only       claim sentence only with the broad term lists ('비만약', '실명', 'GLP-1', 'blindness')
PER_STRATUM sentences per stratum, fixed seed. Every item carries its stratum's pool and sample size, so the
scorer can weight (a stratified random sample gives unbiased weighted estimates for either ruler).
Assignment as in round 3: OVERLAP of each stratum to every coder, the rest dealt to SLOTS coders.

Title census (added after the first draw, docs/strength_validation.md "제목 전수 판정"): every analysed
article title, coded by every coder. Titles are mostly verbless noun phrases the lexicons cannot read, there
are only 58 of them, and the studies that compared headlines with texts coded headlines by hand (Sumner et al.
2014; Buhse et al. 2018; Yu et al. 2020 annotated 700 headlines). Each title item carries the lexicon labels
of the article's first two body sentences, for the headline-first aggregation of Yu et al. (2020, Fig. 2).
The census does not touch the random draw: the sample items and their assignment stay exactly as they were.

Output: validation/sample_strength.json (not redistributed: article sentences and abstract sentences).
    python scripts/make_strength_validation_sample.py [--per-stratum 8]
    python validation/build_site_strength.py
"""
import argparse, collections, hashlib, json, pathlib, random

import analyze_rq_en as A
import claims, claims_en
from make_validation_sample_round3 import GROUP_KO, OVERLAP, SLOTS, assign

ROOT = pathlib.Path(__file__).parent
OUT = ROOT.parent / 'validation'
SEED = 20261205
PER_STRATUM = 8
GROUPS = ('title', 'body', 'abstract')
STRATA = ('effect_measure', 'direct', 'possible', 'association', 'none', 'uncoded', 'broad_only')
BROAD = {'broad_outcome': True, 'broad_drug': True}


def ko_view(text, lex):
    n, b = claims.code_sentence(text, None, lex), claims.code_sentence(text, None, lex, **BROAD)
    return {'is_claim': bool(n['is_claim']), 'strength': n['strength'], 'broad_is_claim': bool(b['is_claim']), 'broad_strength': b['strength'],
            'question': bool(n.get('question')), 'cues': [c['text'] for c in n['cues'] if c['category']]}


def en_view(text):
    n, b = claims_en.code_sentence(text), claims_en.code_sentence(text, **BROAD)
    em = n['effect_measure'] if n['level'] == 0 else None          # the rule only fills sentences without a cue
    return {'is_claim': n['is_claim'], 'strength': n['strength'], 'broad_is_claim': b['is_claim'], 'broad_strength': b['strength'],
            'effect_measure': em, 'strength_with_rule': 'association' if em else n['strength'], 'cues': n['cues']}


def stratum_of(group, ko, en):
    own = en if group == 'abstract' else ko
    if (own['is_claim'] or en['is_claim']) and en['effect_measure']:
        return 'effect_measure'
    if own['is_claim']:
        return own['strength'] or 'uncoded'
    return 'broad_only' if own['broad_is_claim'] else None


def bundles_ko(text, lex):
    s = claims.normalize_text(text)
    return [b for b in claims.BUNDLES if claims._has_outcome(s, b, lex, broad=True)]


def bundles_en(text):
    import re
    return [b for b in claims.BUNDLES if re.search(claims_en.OUTCOME[b], text, re.I) or (b in claims_en.OUTCOME_BROAD and re.search(claims_en.OUTCOME_BROAD[b], text, re.I))]


def pool_units(lex):
    docs, meta, _ = A.load()
    units = []
    titles = {d['doc_id']: (d['rows'][0]['text_ko'] if d['rows'] else '') for d in docs if d['group'] == 'title'}
    for d in docs:
        if d['group'] == 'abstract':
            ss = d['sentences']
            for i, s in enumerate(ss):
                units.append({'group': 'abstract', 'doc_id': d['doc_id'], 'sentence': s, 'text_en': s, 'lang': 'en',
                              'prev': ss[i - 1] if i else '', 'next': ss[i + 1] if i + 1 < len(ss) else '', 'doc_title': ''})
        else:
            rows = d['rows']
            for i, r in enumerate(rows):
                body = d['group'] == 'body'
                units.append({'group': d['group'], 'doc_id': d['doc_id'], 'sentence': r['text_ko'], 'text_en': r['text_en'], 'lang': 'ko',
                              'prev': rows[i - 1]['text_ko'] if body and i else '', 'next': rows[i + 1]['text_ko'] if body and i + 1 < len(rows) else '',
                              'doc_title': titles.get(d['doc_id'], '') if body else ''})
    return units, {'papers': meta['papers']['n'], 'articles': meta['articles']['with_body_and_translation']}


def item_id(group, doc_id, sentence):
    return 'S5-' + group[0].upper() + hashlib.sha1(f"{doc_id}|{claims.normalize_text(sentence)}".encode()).hexdigest()[:10]


def strongest(labels):
    order = ['direct', 'possible', 'association', 'none']
    labels = [x for x in labels if x in order]
    return min(labels, key=order.index) if labels else ''


def title_census(docs, lex, known_ids=()):
    """One item per distinct title. A title that is also in the random sample keeps that item's id, so an
    answer given in either place counts once."""
    lead, items, seen = {}, [], {}
    for d in docs:
        if d['group'] == 'body':
            ko = [claims.code_sentence(r['text_ko'], None, lex, **BROAD) for r in d['rows'][:2]]
            en = [claims_en.code_sentence(r['text_en'], **BROAD) for r in d['rows'][:2]]
            lead[d['doc_id']] = {'ko': strongest(c['strength'] for c in ko if c['is_claim']), 'en': strongest(c['strength'] for c in en if c['is_claim'])}
    known = set(known_ids)
    for d in docs:
        if d['group'] != 'title' or not d['rows']:
            continue
        r = d['rows'][0]
        key = claims.normalize_text(r['text_ko'])
        if key in seen:                       # syndicated copy: same title, another article
            seen[key]['doc_ids'].append(d['doc_id'])
            seen[key]['lead'][d['doc_id']] = lead.get(d['doc_id'], {'ko': '', 'en': ''})
            continue
        ids = [item_id('title', d['doc_id'], r['text_ko'])]
        uid = next((i for i in ids if i in known), ids[0])
        codes = bundles_ko(r['text_ko'], lex) or d['bundles']
        it = {'id': uid, 'task': 'T', 'group': 'title', 'doc_id': d['doc_id'], 'doc_ids': [d['doc_id']], 'lang': 'ko', 'sentence': r['text_ko'], 'prev': '', 'next': '', 'doc_title': '',
              'bundles': [{'code': b, 'ko': GROUP_KO[b]} for b in codes], 'ko': ko_view(r['text_ko'], lex), 'en': en_view(r['text_en']),
              'lead': {d['doc_id']: lead.get(d['doc_id'], {'ko': '', 'en': ''})}}
        seen[key] = it
        items.append(it)
    return sorted(items, key=lambda x: x['id'])


def build(units, lex, per_stratum=PER_STRATUM, seed=SEED):
    strata, seen = collections.defaultdict(list), set()
    for u in units:
        key = (u['group'], claims.normalize_text(u['sentence']))
        if key in seen:                       # syndicated copy
            continue
        seen.add(key)
        en = en_view(u['text_en'])
        ko = ko_view(u['sentence'], lex) if u['lang'] == 'ko' else None
        st = stratum_of(u['group'], ko, en)
        if st is None:
            continue
        codes = bundles_ko(u['sentence'], lex) if u['lang'] == 'ko' else bundles_en(u['sentence'])
        if not codes:
            continue
        uid = item_id(u['group'], u['doc_id'], u['sentence'])
        item = {'id': uid, 'group': u['group'], 'doc_id': u['doc_id'], 'lang': u['lang'], 'sentence': u['sentence'], 'prev': u['prev'], 'next': u['next'],
                'doc_title': u['doc_title'], 'stratum': st, 'bundles': [{'code': b, 'ko': GROUP_KO[b]} for b in codes], 'ko': ko, 'en': en}
        strata[(u['group'], st)].append(item)
    rng = random.Random(seed)
    items, pool = [], collections.defaultdict(dict)
    for (g, st), group in sorted(strata.items()):
        group.sort(key=lambda x: x['id'])
        rng.shuffle(group)
        pool[g][st] = len(group)
        chosen = group[:per_stratum]
        for it in chosen:
            it['stratum_pool'], it['stratum_n'] = len(group), len(chosen)
        items += chosen
    assign(items, rng, lambda it: (it['group'], it['stratum']))
    rng.shuffle(items)                        # the position must not reveal the stratum
    return items, {g: dict(v) for g, v in pool.items()}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--per-stratum', type=int, default=PER_STRATUM)
    a = ap.parse_args(argv)
    lex = claims.load_lexicon()
    units, src = pool_units(lex)
    items, pool = build(units, lex, a.per_stratum)
    titles = title_census(A.load()[0], lex, [it['id'] for it in items])
    meta = {'round': '4-short', 'what': 'strength coding of sentences, both rulers', 'lexicon_ko_version': lex.data.get('version'), 'seed': SEED, 'slots': SLOTS,
            'overlap_share': OVERLAP, 'per_stratum': a.per_stratum, 'source': src, 'pool': pool, 'n': len(items),
            'sample': {g: dict(collections.Counter(it['stratum'] for it in items if it['group'] == g)) for g in GROUPS},
            'all_coders': sum(it['assign'] == 0 for it in items), 'titles': len(titles),
            'titles_also_in_sample': len({t['id'] for t in titles} & {it['id'] for it in items})}
    OUT.mkdir(exist_ok=True)
    (OUT / 'sample_strength.json').write_text(json.dumps({'meta': meta, 'items': items, 'titles': titles}, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(meta, ensure_ascii=False, indent=1))
    print('sentences per coder slot', {s: sum(it['assign'] in (0, s) for it in items) for s in range(1, SLOTS + 1)})
    return meta


if __name__ == '__main__':
    main()
