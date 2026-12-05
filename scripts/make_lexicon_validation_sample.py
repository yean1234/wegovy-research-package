"""Round-4 human-validation sample: is the lexicon coding (claims.py + config/lexicon_ko.yaml) right?

Rounds 1-3 checked which papers and articles enter the analysis. This round checks the measuring
instrument itself: the claim-sentence filter and the four strength categories that RQ1 counts, plus the
two v3 annotations (direction, attributed). The lexicon has never been scored against human coding
(docs/lexicon_changes.md 5 and 6).

Unit: one sentence (a title counts as one sentence), coded with bundle=None exactly as analyze_rq.py does.
Pool (whatever exists on this computer; groups without data are left out and listed in meta):
  title     titles in scripts/article_labels_internal.json, duplicates removed
  body      sentences of the bodies in scripts/raw_news/
  abstract  Korean sentences in scripts/abstract_translations.json
Only sentences that mention one of the four adverse events (narrow or broad terms) are in the pool; a
sentence that names no adverse event cannot be a claim about one. Identical sentences (syndicated copies)
are kept once.

Strata: group x what the computer said.
  direct / possible / association / none   claim sentence under the narrow filter, with that strength
  uncoded        claim sentence under the narrow filter, no strength cue
  broad_only     not a claim under the narrow filter, a claim under the broad term lists ('비만약', '실명')
  outcome_only   an adverse event is named but no drug term, narrow or broad (the filter rejects it:
                 these estimate what the filter misses, e.g. "이 약은 췌장염을 유발할 수 있다")
PER_STRATUM sentences are drawn from each stratum with a fixed seed (all of them when there are fewer).
Because the strata are sampled at different rates, every item carries its stratum's pool size and sample
size; score_lexicon_validation.py uses them as weights for anything that pools strata (recall, accuracy).

Assignment is the same as round 3: OVERLAP of each stratum goes to every coder (reliability sample), the
rest are dealt to SLOTS coders.

Output: validation/sample_lexicon.json (not redistributed: it contains article sentences).
    python scripts/make_lexicon_validation_sample.py [--per-stratum 12]
    python validation/build_site_lexicon.py
"""
import argparse, collections, hashlib, json, pathlib, random

import claims
from make_validation_sample_round3 import GROUP_KO, OVERLAP, SLOTS, assign

ROOT = pathlib.Path(__file__).parent
REPO = ROOT.parent
OUT = REPO / 'validation'
SEED = 20261203
PER_STRATUM = 12
GROUPS = ('title', 'body', 'abstract')
STRATA = ('direct', 'possible', 'association', 'none', 'uncoded', 'broad_only', 'outcome_only')
BROAD = {'broad_outcome': True, 'broad_drug': True}


def rule_view(r):
    """The part of a code_sentence result that is compared with the coders (no cue positions)."""
    return {'is_claim': r['is_claim'], 'strength': r['strength'], 'direction': r['direction'], 'attributed': r['attributed'],
            'rules': sorted({c['rule'] for c in r['cues'] if c['rule']}), 'cues': [c['text'] for c in r['cues'] if c['category']]}


def stratum_of(narrow, broad):
    if narrow['is_claim']:
        return narrow['strength'] or 'uncoded'
    if broad['is_claim']:
        return 'broad_only'
    return 'outcome_only' if broad['has_outcome'] else None


def bundles_in(sentence, lex):
    s = claims.normalize_text(sentence)
    return [b for b in claims.BUNDLES if claims._has_outcome(s, b, lex, broad=True)]


def pool_units(lex, root=ROOT):
    """-> [{'group','doc_id','sentence','prev','next','doc_title'}], {group: note} for groups without data."""
    units, missing = [], {}
    labels = json.loads((root / 'article_labels_internal.json').read_text(encoding='utf-8'))
    dup = {x['article_id'] for x in labels if x['duplicate_of']}
    for x in labels:
        if x['article_id'] not in dup and x['title']:
            units.append({'group': 'title', 'doc_id': x['article_id'], 'sentence': x['title'], 'prev': '', 'next': '', 'doc_title': ''})
    n_body = 0
    for f in sorted((root / 'raw_news').glob('*.json')):
        r = json.loads(f.read_text(encoding='utf-8'))
        if r.get('crawl_status') != 'body_extracted' or r['article_id'] in dup:
            continue
        n_body += 1
        sents = claims.split_sentences(r['body'])
        title = r.get('title_verified') or r.get('title') or ''
        for i, s in enumerate(sents):
            units.append({'group': 'body', 'doc_id': r['article_id'], 'sentence': s, 'prev': sents[i - 1] if i else '',
                          'next': sents[i + 1] if i + 1 < len(sents) else '', 'doc_title': title})
    if not n_body:
        missing['body'] = 'no extracted bodies in scripts/raw_news/ (run scrape_articles.py)'
    tr = root / 'abstract_translations.json'
    if tr.exists():
        by = collections.defaultdict(list)
        for r in json.loads(tr.read_text(encoding='utf-8'))['rows']:
            by[r['pmid']].append(r)
        for pmid, rows in sorted(by.items()):
            rows.sort(key=lambda r: r.get('position', 0))
            for i, r in enumerate(rows):
                units.append({'group': 'abstract', 'doc_id': pmid, 'sentence': r['text_ko'], 'prev': rows[i - 1]['text_ko'] if i else '',
                              'next': rows[i + 1]['text_ko'] if i + 1 < len(rows) else '', 'doc_title': ''})
    else:
        missing['abstract'] = 'scripts/abstract_translations.json not found (run translate_abstracts.py)'
    return units, missing


def build(units, lex, per_stratum=PER_STRATUM, seed=SEED):
    """-> (items, pool counts {group: {stratum: n}}). Deterministic for a given pool, lexicon and seed."""
    strata, seen = collections.defaultdict(list), set()
    for u in units:
        key = (u['group'], claims.normalize_text(u['sentence']))
        if key in seen:                       # syndicated copy of a sentence already in the pool
            continue
        seen.add(key)
        narrow = claims.code_sentence(u['sentence'], None, lex)
        broad = claims.code_sentence(u['sentence'], None, lex, **BROAD)
        st = stratum_of(narrow, broad)
        if st is None:
            continue
        uid = 'S4-' + u['group'][0].upper() + hashlib.sha1(f"{u['doc_id']}|{key[1]}".encode()).hexdigest()[:10]
        strata[(u['group'], st)].append({'id': uid, **u, 'sentence': key[1], 'stratum': st,
                                         'bundles': [{'code': b, 'ko': GROUP_KO[b]} for b in bundles_in(u['sentence'], lex)],
                                         'rule': rule_view(narrow), 'rule_broad': rule_view(broad)})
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
    rng.shuffle(items)                        # coders must not be able to read the stratum from the position
    return items, {g: dict(v) for g, v in pool.items()}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--per-stratum', type=int, default=PER_STRATUM)
    a = ap.parse_args(argv)
    lex = claims.load_lexicon()
    units, missing = pool_units(lex)
    items, pool = build(units, lex, a.per_stratum)
    meta = {'round': 4, 'what': 'lexicon coding of sentences', 'lexicon_version': lex.data.get('version'), 'seed': SEED, 'slots': SLOTS, 'overlap_share': OVERLAP,
            'per_stratum': a.per_stratum, 'sentence_splitter': 'kiwi' if claims._get_kiwi() is not None else 'regex',
            'pool': pool, 'groups_without_data': missing, 'n': len(items),
            'sample': {g: dict(collections.Counter(it['stratum'] for it in items if it['group'] == g)) for g in GROUPS if any(it['group'] == g for it in items)},
            'all_coders': sum(it['assign'] == 0 for it in items)}
    OUT.mkdir(exist_ok=True)
    (OUT / 'sample_lexicon.json').write_text(json.dumps({'meta': meta, 'items': items}, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(meta, ensure_ascii=False, indent=1))
    print('sentences per coder slot', {s: sum(it['assign'] in (0, s) for it in items) for s in range(1, SLOTS + 1)})
    return meta


if __name__ == '__main__':
    main()
