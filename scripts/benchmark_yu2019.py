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
  3. bert      optional (--bert MODEL): fine-tunes a BERT-family model; 5-fold stratified CV with the SVM's
               folds (--bert-cv, default) or one 80/20 split (--bert-split, the 2026-12-06 setting).
  5. save      (--save DIR) the SVM and the BERT model refit on all 3,061 sentences, plus meta.json, so that
               strength_classifiers.py can code any sentence later with exactly these models (2026-12-09).
  4. apply     codes the claim sentences of the English-pivot analysis (analyze_rq_en.load) with the trained
               classifier(s): the RQ1 table under a second ruler, and its agreement with the lexicon.
               The classifier was trained on conclusion sentences of abstracts; article sentences translated
               from Korean and non-conclusion sentences are OUT OF DOMAIN for it. Its numbers on our data are
               a robustness check, not a validated measurement.

Usage:  python benchmark_yu2019.py --corpus /path/to/pubmed_causal_language_use.csv [--bert bert-base-cased]
                                  [--save ../../models/yu2019] [--no-apply]
Output: results/yu2019_benchmark.json (numbers only)
"""
import argparse, collections, csv, datetime, hashlib, json, pathlib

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


def _device():
    import torch
    return 'cuda' if torch.cuda.is_available() else 'cpu'


def bert_fit(model_name, sents, y, epochs=3, max_len=96, bs=16, threads=4, log=''):
    """Fine-tune on (sents, y); same recipe as 2026-12-06 (AdamW 3e-5, warm-up 10 %, linear decay, class weights)."""
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    torch.manual_seed(SEED); torch.set_num_threads(threads)
    dev = _device()
    tok = AutoTokenizer.from_pretrained(model_name)
    model = AutoModelForSequenceClassification.from_pretrained(model_name, num_labels=len(L)).to(dev)
    w = torch.tensor([len(y) / (len(L) * max(1, y.count(i))) for i in range(len(L))], dtype=torch.float, device=dev)
    opt = torch.optim.AdamW(model.parameters(), lr=3e-5, weight_decay=.01)
    steps, done = epochs * ((len(sents) + bs - 1) // bs), 0
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1.0, (s + 1) / (.1 * steps)) * max(0.0, (steps - s) / steps))
    enc = lambda xs: {k: v.to(dev) for k, v in tok(xs, truncation=True, max_length=max_len, padding=True, return_tensors='pt').items()}
    rng = np.random.default_rng(SEED)
    for ep in range(epochs):
        model.train()
        order = rng.permutation(len(sents))
        for i in range(0, len(order), bs):
            idx = order[i:i + bs]
            out = model(**enc([sents[j] for j in idx]))
            loss = torch.nn.functional.cross_entropy(out.logits, torch.tensor([y[j] for j in idx], device=dev), weight=w)
            loss.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0); opt.step(); sched.step(); opt.zero_grad()
            done += 1
            if done % 100 == 0:
                print(f'bert{log} step {done}/{steps} loss {loss.item():.3f}', flush=True)
    return tok, model


def bert_predict(tok, model, xs, max_len=96):
    import torch
    dev = next(model.parameters()).device
    model.eval(); out = []
    order = sorted(range(len(xs)), key=lambda i: len(xs[i]))
    with torch.no_grad():
        for i in range(0, len(order), 64):
            idx = order[i:i + 64]
            e = {k: v.to(dev) for k, v in tok([xs[j] for j in idx], truncation=True, max_length=max_len, padding=True, return_tensors='pt').items()}
            out += list(zip(idx, model(**e).logits.argmax(-1).tolist()))
    return [L[k] for _, k in sorted(out)]


def bert_eval(model_name, sents, gold, cv=True):
    """Held-out performance: 5-fold stratified CV on the SVM's folds (cv=True) or one stratified 80/20 split."""
    y = [L.index(g) for g in gold]
    if cv:
        pred = np.empty(len(sents), dtype=object)
        for k, (tr, te) in enumerate(StratifiedKFold(5, shuffle=True, random_state=SEED).split(sents, gold)):
            tok, model = bert_fit(model_name, [sents[i] for i in tr], [y[i] for i in tr], log=f' fold {k + 1}/5')
            pred[te] = bert_predict(tok, model, [sents[i] for i in te])
            del model
        out = report(gold, list(pred)); out['split'] = '5-fold stratified CV, same folds as the SVM (paper Table 4 setup)'
        return out
    tr, te = train_test_split(range(len(sents)), test_size=.2, random_state=SEED, stratify=y)
    tok, model = bert_fit(model_name, [sents[i] for i in tr], [y[i] for i in tr], log=' 80/20')
    out = report([gold[i] for i in te], bert_predict(tok, model, [sents[i] for i in te])); out['split'] = 'one stratified 80/20 split'
    return out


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
    ap.add_argument('--bert', default=None, help="e.g. bert-base-cased (GPU: minutes; CPU: about an hour per fit)")
    ap.add_argument('--bert-split', action='store_true', help='evaluate BERT on one 80/20 split instead of 5-fold CV')
    ap.add_argument('--save', default=None, help='directory for the refit SVM / BERT models (outside the repo)')
    ap.add_argument('--no-apply', action='store_true', help='skip step 4 (needs the internal data files)')
    a = ap.parse_args(argv)
    raw = pathlib.Path(a.corpus).read_bytes()
    rows = list(csv.DictReader(open(a.corpus, encoding='utf-8')))
    sents, gold = [r['sentence'] for r in rows], [YU[r['label']] for r in rows]
    res = {'corpus': {'n': len(rows), 'labels': dict(collections.Counter(gold)), 'sha256': hashlib.sha256(raw).hexdigest(),
                      'source': 'Yu, Li & Wang 2019 (EMNLP-IJCNLP), github.com/junwang4/causal-language-use-in-science'},
           'paper_reported': {'LinearSVM': {'accuracy': .772, 'macro_f1': .722}, 'BioBERT': {'accuracy': .901, 'macro_f1': .881}, 'setup': '5-fold stratified CV (paper Table 4)'},
           'lexicon': score_lexicon(sents, gold), 'svm_cv': cv_svm(sents, gold)}
    if a.bert:
        res['bert_cv' if not a.bert_split else 'bert_heldout'] = {**bert_eval(a.bert, sents, gold, cv=not a.bert_split), 'model': a.bert, 'device': _device()}
    final_svm = svm().fit(sents, gold)
    final_bert = None
    if a.bert and (a.save or not a.no_apply):
        final_bert = bert_fit(a.bert, sents, [L.index(g) for g in gold], log=' final (all 3,061)')
    if a.save:
        import joblib
        d = pathlib.Path(a.save); d.mkdir(parents=True, exist_ok=True)
        joblib.dump(final_svm, d / 'svm.joblib')
        if final_bert:
            final_bert[1].save_pretrained(d / 'bert'); final_bert[0].save_pretrained(d / 'bert')
        meta = {'labels': L, 'seed': SEED, 'corpus_sha256': res['corpus']['sha256'], 'trained_on': 'all 3,061 sentences', 'date': datetime.date.today().isoformat(),
                'svm': 'TF-IDF (1-2 grams, sublinear) + LinearSVC (C=1, balanced)', 'bert': a.bert, 'bert_recipe': 'AdamW 3e-5, 3 epochs, batch 16, max_len 96, class weights',
                'cv': {k: {kk: res[k][kk] for kk in ('accuracy', 'macro_f1', 'kappa')} for k in ('svm_cv', 'bert_cv', 'bert_heldout') if k in res}}
        (d / 'meta.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding='utf-8')
        res['saved_models'] = {'dir': d.name, 'svm': 'svm.joblib', 'bert': 'bert/' if final_bert else None}
    claim_rows, texts = [], []
    if not a.no_apply:
        import analyze_rq_en as A
        docs, _, _ = A.load()
        for d in A.code(docs):
            for s, c in zip(d['sentences'], d['coded']):
                if c['is_claim']:
                    claim_rows.append((d['group'], d['doc_id'], {'none': 'no_relationship', None: 'no_relationship'}.get(c['strength'], c['strength'])))
                    texts.append(s)
    if texts:
        preds = {'svm': list(final_svm.predict(texts))}
        if final_bert:
            preds['bert'] = bert_predict(*final_bert, texts)
        res['applied_to_english_pivot_claim_sentences'] = apply(claim_rows, preds)
    out = ROOT.parent / 'results'
    out.mkdir(exist_ok=True)
    (out / 'yu2019_benchmark.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    show = {k: ({kk: vv for kk, vv in v.items() if kk in ('n', 'accuracy', 'macro_f1', 'kappa', 'strength_when_both', 'relation_statement_detected', 'majority_baseline_accuracy', 'lexicon_none_by_gold', 'split')} if isinstance(v, dict) and 'accuracy' in v else v)
            for k, v in res.items() if k != 'corpus'}
    print(json.dumps(show, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
