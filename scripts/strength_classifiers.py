"""SVM and BERT strength rulers trained on Yu, Li & Wang (2019), loaded exactly as benchmark_yu2019.py --save left them.

Rulers compared for RQ1 (Notion "RQ1 주 자 정하기 — 비교 규칙 (채점 전에 고정)", 2026-12-09):
  lex   English strength lexicon (claims_en.py, certainty_lexicon_en.json), narrow claim filter = main analysis
  svm   TF-IDF + LinearSVC   } trained on all 3,061 sentences of Yu et al. 2019, saved once (models/yu2019, meta.json)
  bert  bert-base-cased      } and never retrained after the human codes were seen
Labels use our names: direct / possible / association / no_statement (Yu's "no relationship").
Every ruler is used as in RQ1: the same narrow claim filter (drug and adverse event in the sentence) decides
whether a sentence is a claim; only claim sentences get a strength. *_raw keeps the classifier label without the
filter (reported as a reference only).

    python strength_classifiers.py validation [--sample PATH] [--models DIR] [--translation-models DIR]
      1. English text for every validation unit (132 sample sentences + 57 census titles): abstract sentences
         as shown on the site; article sentences and titles are translated now with translate_articles.Pipeline
         (the site JSON carries no translation). Cache: validation/strength_items_en.json (article text: NOT committed).
      2. lex / svm / bert on that text -> validation/strength_classifier_preds.json (item ids and labels only).
score_strength_validation.py reads the predictions file and scores the three rulers against the coders.
"""
import argparse, datetime, json, pathlib, sys

import claims_en

ROOT = pathlib.Path(__file__).parent
REPO = ROOT.parent
MODELS = REPO.parent / 'models' / 'yu2019'
TR_MODELS = REPO.parent / 'models'
VAL = REPO / 'validation'
BROAD = {'broad_outcome': True, 'broad_drug': True}
YU2OURS = {'direct': 'direct', 'possible': 'possible', 'association': 'association', 'no_relationship': 'no_statement'}


class Classifiers:
    """predict(texts) -> {'svm': [label], 'bert': [label]} in our label names."""

    def __init__(self, models=MODELS):
        import joblib
        self.dir = pathlib.Path(models)
        self.meta = json.loads((self.dir / 'meta.json').read_text(encoding='utf-8'))
        self.svm = joblib.load(self.dir / 'svm.joblib')
        self.bert = None
        if (self.dir / 'bert').exists():
            import torch
            from transformers import AutoModelForSequenceClassification, AutoTokenizer
            self.tok = AutoTokenizer.from_pretrained(str(self.dir / 'bert'))
            self.dev = 'cuda' if torch.cuda.is_available() else 'cpu'
            self.bert = AutoModelForSequenceClassification.from_pretrained(str(self.dir / 'bert')).to(self.dev).eval()

    def _bert(self, xs, max_len=96, bs=64):
        import torch
        out = []
        order = sorted(range(len(xs)), key=lambda i: len(xs[i]))
        with torch.no_grad():
            for i in range(0, len(order), bs):
                idx = order[i:i + bs]
                e = {k: v.to(self.dev) for k, v in self.tok([xs[j] for j in idx], truncation=True, max_length=max_len, padding=True, return_tensors='pt').items()}
                out += list(zip(idx, self.bert(**e).logits.argmax(-1).tolist()))
        L = self.meta['labels']
        return [YU2OURS[L[k]] for _, k in sorted(out)]

    def predict(self, texts):
        texts = [t or '' for t in texts]
        res = {'svm': [YU2OURS[x] for x in self.svm.predict(texts)]} if texts else {'svm': []}
        if self.bert is not None:
            res['bert'] = self._bert(texts) if texts else []
        return res


def lex_view(text):
    """English lexicon on one sentence, narrow (main) and broad filter."""
    n, b = claims_en.code_sentence(text), claims_en.code_sentence(text, **BROAD)
    return {'is_claim': n['is_claim'], 'strength': n['strength'], 'broad_is_claim': b['is_claim'], 'broad_strength': b['strength']}


def filtered(is_claim, label):
    """A ruler as used in RQ1: no strength outside claim sentences."""
    return label if is_claim and label not in (None, 'no_statement') else 'no_statement'


def validation(a):
    sample = json.loads(pathlib.Path(a.sample).read_text(encoding='utf-8'))
    units = {}
    for it in sample['items'] + sample['titles']:
        units.setdefault(it['id'], {'id': it['id'], 'group': it['group'], 'lang': it['lang'], 'sentence': it['sentence']})
    cache_f = VAL / 'strength_items_en.json'
    cache = json.loads(cache_f.read_text(encoding='utf-8')) if cache_f.exists() else {}
    todo = [u for u in units.values() if u['lang'] == 'ko' and (u['id'] not in cache or cache[u['id']]['text_ko'] != u['sentence'])]
    if todo:
        from translate_articles import translate_texts
        rows = translate_texts([u['sentence'] for u in todo], a.translation_models, device=a.device)
        for u, r in zip(todo, rows):
            cache[u['id']] = {'group': u['group'], **r}
        cache_f.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding='utf-8')
    text_en = {i: (u['sentence'] if u['lang'] == 'en' else cache[i]['text_en']) for i, u in units.items()}
    ids = sorted(units)
    clf = Classifiers(a.models)
    pred = clf.predict([text_en[i] for i in ids])
    out = {}
    for k, i in enumerate(ids):
        lx = lex_view(text_en[i])
        svm, bert = pred['svm'][k], pred.get('bert', [None] * len(ids))[k]
        out[i] = {'group': units[i]['group'], 'translated_now': units[i]['lang'] == 'ko',
                  'lex': {'on': lx['is_claim'], 'label': filtered(lx['is_claim'], lx['strength'])},
                  'lex_broad': {'on': lx['broad_is_claim'], 'label': filtered(lx['broad_is_claim'], lx['broad_strength'])},
                  'svm': {'on': lx['is_claim'], 'label': filtered(lx['is_claim'], svm)},
                  'bert': {'on': lx['is_claim'], 'label': filtered(lx['is_claim'], bert)} if bert else None,
                  'svm_raw': {'on': svm != 'no_statement', 'label': svm},
                  'bert_raw': {'on': bert != 'no_statement', 'label': bert} if bert else None}
    meta = {'date': datetime.date.today().isoformat(), 'sample': {'n_items': len(sample['items']), 'n_titles': len(sample['titles']), 'seed': sample['meta'].get('seed')},
            'units': len(ids), 'translated_now': sum(1 for u in units.values() if u['lang'] == 'ko'),
            'translation': 'translate_articles.Pipeline (terminology constraint + MADLAD x4 + NLLB x2 + LaBSE)',
            'models': {'dir': clf.dir.name, **{k: clf.meta[k] for k in ('svm', 'bert', 'corpus_sha256', 'trained_on', 'date')}},
            'rulers': {'lex': 'English lexicon, narrow claim filter (main)', 'svm': 'SVM label inside the narrow claim filter', 'bert': 'BERT label inside the narrow claim filter',
                       'lex_broad': 'English lexicon, broad filter (reference)', 'svm_raw': 'SVM without filter (reference)', 'bert_raw': 'BERT without filter (reference)'}}
    p = VAL / 'strength_classifier_preds.json'
    p.write_text(json.dumps({'meta': meta, 'items': out}, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(meta, ensure_ascii=False, indent=1))
    print('wrote', p)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('task', choices=['validation'])
    ap.add_argument('--sample', default=str(VAL / 'sample_strength.json'))
    ap.add_argument('--models', default=str(MODELS))
    ap.add_argument('--translation-models', default=str(TR_MODELS))
    ap.add_argument('--device', default='auto')
    a = ap.parse_args(argv)
    if a.task == 'validation':
        validation(a)


if __name__ == '__main__':
    sys.exit(main())
