"""External check of the English strength lexicon, and a second ruler, with the corpus of Yu, Li & Wang (2019).

Yu B, Li Y, Wang J. Detecting Causal Language Use in Science Findings. EMNLP-IJCNLP 2019, 4664-4674.
Corpus: 3,061 conclusion sentences of PubMed structured abstracts, each labelled by trained annotators as
  0 no relationship / 1 direct causal / 2 conditional causal / 3 correlational
(their taxonomy is "a simplified combination" of Kilicoglu et al. 2015 and Sumner et al. 2014).
The corpus is NOT copied into this repository:
    git clone https://github.com/junwang4/causal-language-use-in-science  ->  data/pubmed_causal_language_use.csv

What this script does
  1. lexicon   scores scripts/certainty_lexicon_en.json (the lexicon the English-pivot analysis uses) on the
               3,061 human-labelled sentences. Mapping: direct -> direct causal, possible -> conditional causal,
               association -> correlational, none / no cue -> no relationship.
               CAVEAT, visible in the output: Yu et al. label a negated claim by its relation type ("did not
               affect" = direct causal), Sumner (and our lexicon) give it its own level ("statement of no
               relationship"). `strength_when_both` therefore reports agreement only on sentences where both
               the annotators and the lexicon see a positive relation statement.
  2. svm       TF-IDF (1-2 grams) + LinearSVC, 5-fold stratified CV - the paper's own baseline (acc .772).
  3. bert      optional (--bert MODEL): fine-tunes a BERT-family model on 80 % and reports the held-out 20 %.
  4. apply     codes the claim sentences of the English-pivot analysis (analyze_rq_en.load) with the trained
               classifier(s): the RQ1 table under a second ruler, and its agreement with the lexicon.
               The classifier was trained on conclusion sentences of abstracts; article sentences translated
               from Korean and non-conclusion sentences are OUT OF DOMAIN for it. Its numbers on our data are
               a robustness check, not a validated measurement.

Usage:  python benchmark_yu2019.py --corpus /path/to/pubmed_causal_language_use.csv [--bert bert-base-cased]
Output: results/yu2019_benchmark.json (numbers only)
"""
import argparse, collections, csv, json, pathlib

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, cohen_kappa_score, confusion_matrix, f1_score, precision_recall_fscore_support
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.svm import LinearSVC

import claims_en
import preprocess_abstracts as pa

ROOT = pathlib.Path(__file__).parent
YU = {'0': 'no_relationship', '1': 'direct', '2': 'possible', '3': 'association'}
L = ['direct', 'possible', 'association', 'no_relationship']
SEED = 20261205


def lexicon_label(sentence, lex):
    return claims_en.COLLAPSE[pa.score_sentence(sentence, lex)['level']] or 'no_relationship'


def report(gold, pred):
    p, r, f, n = precision_recall_fscore_support(gold, pred, labels=L, zero_division=0)
    return {'n': len(gold), 'accuracy': round(float(accuracy_score(gold, pred)), 3), 'macro_f1': round(float(f1_score(gold, pred, labels=L, average='macro', zero_division=0)), 3),
            'kappa': round(float(cohen_kappa_score(gold, pred, labels=L)), 3),
            'per_category': {c: {'precision': round(float(p[i]), 3), 'recall': round(float(r[i]), 3), 'f1': round(float(f[i]), 3), 'n': int(n[i])} for i, c in enumerate(L)},
            'labels': L, 'rows_gold_cols_pred': confusion_matrix(gold, pred, labels=L).tolist()}


def score_lexicon(sents, gold):
    lex = pa.load_lexicon()
    raw = [claims_en.COLLAPSE[pa.score_sentence(s, lex)['level']] for s in sents]
    pred = [{'none': 'no_relationship', None: 'no_relationship'}.get(x, x) for x in raw]
    out = report(gold, pred)
    out['majority_baseline_accuracy'] = round(max(collections.Counter(gold).values()) / len(gold), 3)
    pos = ('direct', 'possible', 'association')
    both = [(g, p) for g, p in zip(gold, raw) if g in pos and p in pos]
    out['strength_when_both'] = {'n': len(both), 'agree': sum(g == p for g, p in both), 'kappa': round(float(cohen_kappa_score([g for g, _ in both], [p for _, p in both])), 3)}
    rel = [g in pos for g in gold]
    out['relation_statement_detected'] = {'gold_relation': sum(rel), 'lexicon_gives_strength': sum(1 for g, p in zip(rel, raw) if g and p in pos),
                                          'gold_no_relation': len(rel) - sum(rel), 'lexicon_gives_strength_anyway': sum(1 for g, p in zip(rel, raw) if not g and p in pos)}
    out['lexicon_none_by_gold'] = dict(collections.Counter(g for g, p in zip(gold, raw) if p == 'none'))
    return out


def svm():
    return make_pipeline(TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1), LinearSVC(C=1.0, class_weight='balanced'))


def cv_svm(sents, gold):
    pred = np.empty(len(sents), dtype=object)
    for tr, te in StratifiedKFold(5, shuffle=True, random_state=SEED).split(sents, gold):
        pred[te] = svm().fit([sents[i] for i in tr], [gold[i] for i in tr]).predict([sents[i] for i in te])
    return report(gold, list(pred))


def bert(model_name, sents, gold, apply_to, epochs=3, max_len=96, bs=16, threads=4):
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    torch.manual_seed(SEED); torch.set_num_threads(threads)
    tok = AutoTokenizer.from_pretrained(model_name)
    model = AutoModelForSequenceClassification.from_pretrained(model_name, num_labels=len(L))
    y = [L.index(g) for g in gold]
    tr, te = train_test_split(range(len(sents)), test_size=.2, random_state=SEED, stratify=y)
    w = torch.tensor([len(y) / (len(L) * y.count(i)) for i in range(len(L))], dtype=torch.float)
    opt = torch.optim.AdamW(model.parameters(), lr=3e-5, weight_decay=.01)
    steps, done = epochs * ((len(tr) + bs - 1) // bs), 0
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1.0, (s + 1) / (.1 * steps)) * max(0.0, (steps - s) / steps))
    enc = lambda xs: tok(xs, truncation=True, max_length=max_len, padding=True, return_tensors='pt')
    rng = np.random.default_rng(SEED)
    for ep in range(epochs):
        model.train()
        order = rng.permutation(tr)
        for i in range(0, len(order), bs):
            idx = order[i:i + bs]
            out = model(**enc([sents[j] for j in idx]))
            loss = torch.nn.functional.cross_entropy(out.logits, torch.tensor([y[j] for j in idx]), weight=w)
            loss.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0); opt.step(); sched.step(); opt.zero_grad()
            done += 1
            if done % 20 == 0:
                print(f'bert step {done}/{steps} loss {loss.item():.3f}', flush=True)

    def predict(xs):
        model.eval(); out = []
        order = sorted(range(len(xs)), key=lambda i: len(xs[i]))
        with torch.no_grad():
            for i in range(0, len(order), 32):
                idx = order[i:i + 32]
                out += list(zip(idx, model(**enc([xs[j] for j in idx])).logits.argmax(-1).tolist()))
        return [L[k] for _, k in sorted(out)]
    held = report([gold[i] for i in te], predict([sents[i] for i in te]))
    held['split'] = 'one stratified 80/20 split (the paper reports 5-fold CV)'
    return held, predict(apply_to)


def apply(claim_rows, preds):
    """claim_rows: [(group, doc_id, lexicon_label)], preds: {ruler: [label]} -> RQ1 table per ruler + agreement with the lexicon."""
    from analyze_rq_en import chi2
    out = {}
    for name, pr in preds.items():
        tab = {g: dict(collections.Counter(p for (grp, _, _), p in zip(claim_rows, pr) if grp == g)) for g in ('abstract', 'body', 'title')}
        row = lambda g: [tab[g].get(c, 0) for c in L]
        lex = [r[2] for r in claim_rows]
        pos = ('direct', 'possible', 'association')
        both = [(a, b) for a, b in zip(lex, pr) if a in pos and b in pos]
        out[name] = {'counts': tab, 'n': {g: sum(tab[g].values()) for g in tab}, 'abstract_vs_body': chi2([row('abstract'), row('body')]),
                     'vs_lexicon': {'same_label': sum(a == b for a, b in zip(lex, pr)), 'n': len(pr), 'kappa': round(float(cohen_kappa_score(lex, pr, labels=L)), 3),
                                    'strength_when_both': {'n': len(both), 'agree': sum(a == b for a, b in both)}}}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--corpus', required=True)
    ap.add_argument('--bert', default=None, help="e.g. bert-base-cased (CPU: about an hour)")
    ap.add_argument('--no-apply', action='store_true', help='skip step 4 (needs the internal data files)')
    a = ap.parse_args(argv)
    rows = list(csv.DictReader(open(a.corpus, encoding='utf-8')))
    sents, gold = [r['sentence'] for r in rows], [YU[r['label']] for r in rows]
    res = {'corpus': {'n': len(rows), 'labels': dict(collections.Counter(gold)), 'source': 'Yu, Li & Wang 2019 (EMNLP-IJCNLP), github.com/junwang4/causal-language-use-in-science'},
           'paper_reported': {'LinearSVM': {'accuracy': .772, 'macro_f1': .722}, 'BioBERT': {'accuracy': .901, 'macro_f1': .881}, 'setup': '5-fold stratified CV (paper Table 4)'},
           'lexicon': score_lexicon(sents, gold), 'svm_cv': cv_svm(sents, gold)}
    claim_rows, texts = [], []
    if not a.no_apply:
        import analyze_rq_en as A
        lex = pa.load_lexicon()
        docs, _, _ = A.load()
        for d in A.code(docs):
            for s, c in zip(d['sentences'], d['coded']):
                if c['is_claim']:
                    claim_rows.append((d['group'], d['doc_id'], {'none': 'no_relationship', None: 'no_relationship'}.get(c['strength'], c['strength'])))
                    texts.append(s)
    preds = {}
    if texts:
        preds['svm'] = list(svm().fit(sents, gold).predict(texts))
    if a.bert:
        res['bert_heldout'], bp = bert(a.bert, sents, gold, texts or sents[:1])
        res['bert_heldout']['model'] = a.bert
        if texts:
            preds['bert'] = bp
    if texts:
        res['applied_to_english_pivot_claim_sentences'] = apply(claim_rows, preds)
    out = ROOT.parent / 'results'
    out.mkdir(exist_ok=True)
    (out / 'yu2019_benchmark.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    show = {k: ({kk: vv for kk, vv in v.items() if kk in ('n', 'accuracy', 'macro_f1', 'kappa', 'strength_when_both', 'relation_statement_detected', 'majority_baseline_accuracy', 'lexicon_none_by_gold')} if isinstance(v, dict) and 'accuracy' in v else v)
            for k, v in res.items() if k != 'corpus'}
    print(json.dumps(show, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
