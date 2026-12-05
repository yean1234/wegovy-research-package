"""What does a lexicon / rule change do to real text?  Old revision vs working tree, same sentences.

    python scripts/compare_lexicon_versions.py --base <git revision>          # numbers
    python scripts/compare_lexicon_versions.py --base <git revision> --show 30  # + changed sentences on screen

The base coder is scripts/claims.py and config/lexicon_ko.yaml as they were at <git revision> (both files
are read with `git show`, so rule changes in the code are compared too, not only the YAML). The current
coder is the working tree. Example: the v2 -> v3 change is `--base ad461d7^`.

Units (whatever exists on this computer)
  title     titles in scripts/article_labels_internal.json (duplicates removed)   always available
  body      sentences of the bodies in scripts/raw_news/                           not redistributed
  abstract  Korean sentences in scripts/abstract_translations.json                 not redistributed

Every unit is coded by both coders under the narrow filter and under the broad term lists. Reported per
group and filter: claim-sentence counts, the strength transition table (base -> current), the rule that
the current coder applied to the sentences whose strength changed, hedge / booster sentence counts,
condition counts, and how often the annotations that only the current coder has (direction, attributed)
occur. Output: results/lexicon_diff.json (numbers only, no article text). `--show` prints changed
sentences to the terminal and does not save them.

This is a regression report, not a validation: it says what changed, not which version is right.
Accuracy against human coding is measured by score_lexicon_validation.py.
"""
import argparse, collections, importlib.util, json, pathlib, subprocess, sys, tempfile

import claims

ROOT = pathlib.Path(__file__).parent
REPO = ROOT.parent
FILTERS = {'narrow': {}, 'broad': {'broad_outcome': True, 'broad_drug': True}}
ANNOTATIONS = ('direction', 'attributed')


def load_base(rev, repo=REPO):
    """-> (claims module at `rev`, its lexicon). The two files are copied into a temporary directory."""
    tmp = pathlib.Path(tempfile.mkdtemp(prefix='claims_base_'))
    for rel in ('scripts/claims.py', 'config/lexicon_ko.yaml'):
        res = subprocess.run(['git', 'show', f'{rev}:{rel}'], cwd=repo, capture_output=True)
        if res.returncode:
            raise SystemExit(f'git show {rev}:{rel} failed: {res.stderr.decode(errors="replace").strip()}')
        (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp / rel).write_bytes(res.stdout)
    spec = importlib.util.spec_from_file_location('claims_base', tmp / 'scripts' / 'claims.py')
    mod = importlib.util.module_from_spec(spec)
    sys.modules['claims_base'] = mod            # dataclasses / lru_cache look the module up by name
    spec.loader.exec_module(mod)
    return mod, mod.load_lexicon(tmp / 'config' / 'lexicon_ko.yaml')


def load_units():
    """-> {'title': [(doc_id, sentence)], 'body': [...], 'abstract': [...]}; groups without data are left out."""
    units = {}
    labels = json.loads((ROOT / 'article_labels_internal.json').read_text(encoding='utf-8'))
    units['title'] = [(x['article_id'], x['title']) for x in labels if not x['duplicate_of'] and x['title']]
    dup = {x['article_id'] for x in labels if x['duplicate_of']}
    body = []
    for f in sorted((ROOT / 'raw_news').glob('*.json')):
        r = json.loads(f.read_text(encoding='utf-8'))
        if r.get('crawl_status') == 'body_extracted' and r['article_id'] not in dup:
            body += [(r['article_id'], s) for s in claims.split_sentences(r['body'])]
    if body:
        units['body'] = body
    tr = ROOT / 'abstract_translations.json'
    if tr.exists():
        units['abstract'] = [(r['pmid'], r['text_ko']) for r in json.loads(tr.read_text(encoding='utf-8'))['rows']]
    return units


def diff_units(units, code_base, code_cur):
    """units: [(doc_id, sentence)]; code_*: sentence -> code_sentence dict. -> (report, changed rows)."""
    trans, rules = collections.Counter(), collections.Counter()
    n = {'base': collections.Counter(), 'current': collections.Counter()}
    cond = {'base': collections.Counter(), 'current': collections.Counter()}
    ann, changed = collections.Counter(), []
    for doc_id, sent in units:
        b, c = code_base(sent), code_cur(sent)
        for side, r in (('base', b), ('current', c)):
            n[side]['claim_sentences'] += r['is_claim']
            n[side]['coded_claim_sentences'] += bool(r['is_claim'] and r['strength'])
            n[side]['hedge_sentences'] += bool(r['hedges'])
            n[side]['booster_sentences'] += bool(r['boosters'])
            for k, v in r['conditions'].items():
                cond[side][k] += bool(v)
        if c['is_claim'] and c['strength']:
            ann['direction_' + (c.get('direction') or 'unmarked')] += 1
            ann['attributed'] += bool(c.get('attributed'))
        sb = b['strength'] if b['is_claim'] else 'not_claim'
        sc = c['strength'] if c['is_claim'] else 'not_claim'
        if sb != sc:
            trans[f'{sb or "uncoded"} -> {sc or "uncoded"}'] += 1
            applied = sorted({q['rule'] for q in c['cues'] if q.get('rule')}) or ['(lexicon entry)']
            for rule in applied:
                rules[rule] += 1
            changed.append({'doc_id': doc_id, 'sentence': c['sentence'], 'base': sb, 'current': sc, 'rules': applied})
        elif bool(b['hedges']) != bool(c['hedges']) or bool(b['boosters']) != bool(c['boosters']):
            changed.append({'doc_id': doc_id, 'sentence': c['sentence'], 'base': f"hedge {b['hedges']} booster {b['boosters']}",
                            'current': f"hedge {c['hedges']} booster {c['boosters']}", 'rules': ['hedge/booster']})
    report = {'units': len(units), 'base': dict(n['base']), 'current': dict(n['current']),
              'strength_changed': sum(trans.values()), 'strength_transitions': dict(trans.most_common()),
              'current_rule_on_changed_sentences': dict(rules.most_common()),
              'conditions_sentences': {k: [cond['base'][k], cond['current'][k]] for k in sorted(set(cond['base']) | set(cond['current']))},
              'current_only_annotations_on_coded_claims': dict(ann)}
    return report, changed


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--base', required=True, help='git revision of the old coder, e.g. ad461d7^ (v2) or main')
    ap.add_argument('--show', type=int, default=0, metavar='N', help='print up to N changed sentences per group and filter (not saved)')
    ap.add_argument('--out', default=str(REPO / 'results' / 'lexicon_diff.json'))
    a = ap.parse_args(argv)
    base_mod, base_lex = load_base(a.base)
    lex = claims.load_lexicon()
    units = load_units()
    res = {'base_revision': a.base, 'base_lexicon_version': base_lex.data.get('version'), 'current_lexicon_version': lex.data.get('version'),
           'sentence_splitter': 'kiwi' if claims._get_kiwi() is not None else 'regex',
           'groups_without_data': [g for g in ('title', 'body', 'abstract') if g not in units], 'groups': {}}
    for g, us in units.items():
        res['groups'][g] = {}
        for name, kw in FILTERS.items():
            rep, changed = diff_units(us, lambda s: base_mod.code_sentence(s, None, base_lex, **kw), lambda s: claims.code_sentence(s, None, lex, **kw))
            res['groups'][g][name] = rep
            print(f"{g:8s} {name:6s} units {rep['units']:5d}  claim {rep['base'].get('claim_sentences', 0)} -> {rep['current'].get('claim_sentences', 0)}"
                  f"  strength changed {rep['strength_changed']}  hedge {rep['base'].get('hedge_sentences', 0)} -> {rep['current'].get('hedge_sentences', 0)}"
                  f"  booster {rep['base'].get('booster_sentences', 0)} -> {rep['current'].get('booster_sentences', 0)}")
            for row in changed[:a.show]:
                print(f"    [{row['base']} -> {row['current']}] ({', '.join(row['rules'])}) {row['sentence']}")
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    print('wrote', out)
    return res


if __name__ == '__main__':
    main()
