"""Round-trip check: selected English translation -> Korean again -> Korean lexicon.

Why: the label comparison in analyze_rq_en.preservation (Korean lexicon on the source vs English lexicon
on the translation) mixes two things - what the translation changed, and what the two lexicons code
differently. The round trip holds the lexicon fixed (Korean lexicon v3 on both sides), so what is left
is translation shift, counted over TWO passes (ko->en and en->ko); it is an upper bound for the one pass
the analysis uses. Round-trip agreement as a meaning check: Moon, Cho & Park 2020 (EAMT); Zhuo et al. 2023
(Findings of ACL). The back-translation is a diagnostic only; nothing in the analysis reads it.

Usage:  python roundtrip_check.py --models /path/to/models [--all]
        Default scope: titles + body sentences that pass the broad claim filter in the source or the translation
        (the strength comparison only needs these). --all adds every sentence and the condition comparison.
Input   scripts/article_translations.json   Output  adds `text_ko_roundtrip` to each row (same file, NOT committed)
        results/roundtrip_results.json (numbers only)
"""
import argparse, collections, json, pathlib, sys

from sklearn.metrics import cohen_kappa_score

import claims, claims_en

ROOT = pathlib.Path(__file__).parent
F = ROOT / 'article_translations.json'
CATS = ['direct', 'possible', 'association', 'none', 'uncoded']


def back_translate(rows, models, threads, chunk=32, device='auto'):
    import transformers
    from translate_articles import _ct2, _device
    tr = _ct2(models / 'madlad3b-ct2', _device(device), threads)
    tok = transformers.T5Tokenizer.from_pretrained(str(models / 'madlad3b'))
    todo = [r for r in rows if r.get('roundtrip_of') != r['text_en']]
    todo.sort(key=lambda r: len(r['text_en']))        # similar lengths in one batch
    for i in range(0, len(todo), chunk):
        part = todo[i:i + chunk]
        src = [tok.convert_ids_to_tokens(tok.encode('<2ko> ' + r['text_en'])) for r in part]
        res = tr.translate_batch(src, beam_size=4, max_decoding_length=256, repetition_penalty=1.1, max_batch_size=8)
        for r, x in zip(part, res):
            r['text_ko_roundtrip'] = tok.decode(tok.convert_tokens_to_ids(x.hypotheses[0]), skip_special_tokens=True)
            r['roundtrip_of'] = r['text_en']
        yield min(i + chunk, len(todo)), len(todo)


def relevant(rows):
    """Titles, and body sentences that the broad claim filter accepts in the source or in the translation."""
    lex = claims.load_lexicon()
    return [r for r in rows if r['unit'] == 'title' or claims.code_sentence(r['text_ko'], None, lex, broad_drug=True, broad_outcome=True)['is_claim']
            or claims_en.is_claim(r['text_en'], True, True)]


def compare(rows):
    lex = claims.load_lexicon()
    complete = all('text_ko_roundtrip' in r for r in rows)
    rows = [r for r in rows if 'text_ko_roundtrip' in r]
    out = {}
    for unit in ('body', 'title', 'all'):
        rs = [r for r in rows if unit == 'all' or r['unit'] == unit]
        a = [claims.code_sentence(r['text_ko'], None, lex) for r in rs]
        b = [claims.code_sentence(r['text_ko_roundtrip'], None, lex) for r in rs]
        ac, bc = [bool(x['is_claim']) for x in a], [bool(x['is_claim']) for x in b]
        both = [(x['strength'] or 'uncoded', y['strength'] or 'uncoded') for x, y in zip(a, b) if x['is_claim'] and y['is_claim']]
        allu = [(x['strength'] or 'uncoded', y['strength'] or 'uncoded') for x, y in zip(a, b)]
        kap = lambda p: round(float(cohen_kappa_score([x for x, _ in p], [y for _, y in p], labels=CATS)), 3) if len(p) > 1 else None
        rank = {c: i for i, c in enumerate(CATS)}
        out[unit] = {
            'n': len(rs),
            'claim_filter': {'source_only': sum(x and not y for x, y in zip(ac, bc)), 'roundtrip_only': sum(y and not x for x, y in zip(ac, bc)), 'both': sum(x and y for x, y in zip(ac, bc)),
                             'kappa': round(float(cohen_kappa_score(ac, bc)), 3) if len(set(ac)) > 1 and len(set(bc)) > 1 else None},
            'strength_on_shared_claims': {'n': len(both), 'agree': sum(x == y for x, y in both), 'kappa': kap(both), 'categories': CATS,
                                          'rows_source_cols_roundtrip': [[sum(1 for x, y in both if x == i and y == j) for j in CATS] for i in CATS],
                                          'roundtrip_stronger': sum(1 for x, y in both if 'uncoded' not in (x, y) and rank[y] < rank[x]),
                                          'roundtrip_weaker': sum(1 for x, y in both if 'uncoded' not in (x, y) and rank[y] > rank[x])},
            'strength_all_units': {'n': len(allu), 'agree': sum(x == y for x, y in allu), 'kappa': kap(allu)},
        }
    out['scope'] = 'all units' if complete else 'titles + body sentences passing the broad claim filter in source or translation'
    if not complete:
        return out
    byart = collections.defaultdict(list)
    for r in rows:
        if r['unit'] == 'body':
            byart[r['article_id']].append(r)
    cond = {}
    for k in ('population', 'dose', 'duration', 'design', 'limitation'):
        x = [any(claims.find_conditions(r['text_ko'], lex).get(k) for r in rs) for rs in byart.values()]
        y = [any(claims.find_conditions(r['text_ko_roundtrip'], lex).get(k) for r in rs) for rs in byart.values()]
        cond[k] = {'source_docs': sum(x), 'roundtrip_docs': sum(y), 'agree': sum(p == q for p, q in zip(x, y)),
                   'kappa': round(float(cohen_kappa_score(x, y)), 3) if len(set(x)) > 1 and len(set(y)) > 1 else None}
    out['conditions_doc_level'] = {'n_docs': len(byart), **cond}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--models', required=True)
    ap.add_argument('--threads', type=int, default=4)
    ap.add_argument('--device', default='auto', choices=['auto', 'cuda', 'cpu'])
    ap.add_argument('--all', action='store_true', help='back-translate every unit (needed for the condition comparison); default: claim-relevant units and titles')
    a = ap.parse_args(argv)
    data = json.loads(F.read_text(encoding='utf-8'))
    for done, n in back_translate(data['rows'] if a.all else relevant(data['rows']), pathlib.Path(a.models), a.threads, device=a.device):
        if done == n or (done // 32) % 10 == 0:
            F.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
        print(done, '/', n, flush=True)
    res = compare(data['rows'])
    out = ROOT.parent / 'results'
    out.mkdir(exist_ok=True)
    (out / 'roundtrip_results.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(res['all'], ensure_ascii=False, indent=1))


if __name__ == '__main__':
    sys.exit(main())
