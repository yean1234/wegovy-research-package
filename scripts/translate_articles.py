"""Korean article sentences and titles -> English, with open-source models, offline.

Why: the 'English pivot' analysis (analyze_rq_en.py) measures paper abstracts in their original English and
the Korean articles in English translation, with one English lexicon. The translation therefore has to
keep what the lexicon reads: who (drug), what (adverse event), and how strongly (modality, negation).

Procedure (docs/translation_method.md gives the sources for each step)
  1. Sentence split with claims.split_sentences (same unit as the Korean analysis); titles are one unit.
  2. Terminology constraint: drug names and the four diagnosis names are replaced by their English form
     BEFORE translation (TERMS below, from normalization.json exact aliases). Without it the model renders
     '위고비' as 'hypoglycemia' / 'whiplash' and '위마비' as 'hemorrhoids' (NLLB-200 600M, 2026-12-05).
  3. Candidates: n-best beams of MADLAD-400 3B (Apache-2.0) and of NLLB-200 distilled 1.3B (CC-BY-NC-4.0).
  4. Quality-aware selection: the candidate with the highest LaBSE cosine to the ORIGINAL Korean sentence
     (reference-free; the Korean lexicon label is NOT used, so the later label-agreement check stays
     independent of the selection).
  5. Every candidate, its score, the selected one and the first MADLAD beam (baseline) are stored.

Models (once; ~20 GB download, 4 GB after conversion):
  huggingface-cli download google/madlad400-3b-mt --local-dir models/madlad3b
  huggingface-cli download facebook/nllb-200-distilled-1.3B --local-dir models/nllb13
  ct2-transformers-converter --model models/madlad3b --output_dir models/madlad3b-ct2 --quantization int8
  ct2-transformers-converter --model models/nllb13 --output_dir models/nllb13-ct2 --quantization int8
Usage:  python translate_articles.py --models /path/to/models [--articles pivot_candidates.json] [--device auto|cuda|cpu]
        --articles takes a JSON list (article ids, or objects with article_id / canonical_url), or a corpus file
        written by build_corpus.py ({"articles": [{"doc_id": ...}]}); a relative path is read next to this script.
        translate_texts() translates a plain list of Korean units with the same procedure (used for the
        validation sentences, strength_classifiers.py). GPU (2026-12-09): CTranslate2 int8_float16 on CUDA.
Input   scripts/raw_news/<article_id>.json   Output  scripts/article_translations.json  (NOT committed: article text)
        The output is a cache over every article translated so far; analyze_rq_en.py reads only the selected ones.
"""
import argparse, datetime, html, json, pathlib, re, sys

import claims
from label_articles import paragraphs

ROOT = pathlib.Path(__file__).parent
OUT = ROOT / 'article_translations.json'
# Korean surface form -> English term. Longest first. Only proper names and the four bundle diagnoses.
TERMS = [
    (r'비동맥(?:염)?성\s*(?:전방|앞)\s*허혈(?:성)?\s*시신경\s*병증', 'non-arteritic anterior ischemic optic neuropathy'),
    (r'급성\s*췌장염', 'acute pancreatitis'), (r'췌장염', 'pancreatitis'),
    (r'위\s*마비|위장?\s*무력증', 'gastroparesis'),
    (r'세마글루[타티]이?드', 'semaglutide'), (r'[위웨]고비', 'Wegovy'), (r'오젬(?:픽|피크)', 'Ozempic'), (r'(?:리|라이)벨[서수]스', 'Rybelsus'),
    (r'삭센다', 'Saxenda'), (r'빅토자', 'Victoza'), (r'마운자로', 'Mounjaro'), (r'젭바운드', 'Zepbound'),
    (r'[티터]르?제파타이드', 'tirzepatide'), (r'리라글루[타티]이?드', 'liraglutide'),
]
_TERMS = [(re.compile(p), v) for p, v in TERMS]
OUTLET_TAIL = re.compile(r'(?:\s+[-<]\s+[^-|<│ㅣ]{1,25}|\s*[|│ㅣ]\s*[^-|<│ㅣ]{1,25}|\s*::[^:]{1,30}::)\s*$')


def constrain(s):
    for p, v in _TERMS:
        s = p.sub(lambda m, v=v: ' ' + v + ' ' if not m.group(0).isascii() else v, s)
    return ' '.join(s.split())


def clean_title(t):
    """Unescape entities and drop a trailing outlet name ('… - 코메디닷컴', '… | 연합뉴스', ':: 뉴시스 ::')."""
    t = ' '.join(html.unescape(t or '').split())
    t = re.sub(r'^\[[^\]]{1,20}\]\s*', '', t)          # leading outlet / section tag: '[약업신문]', '[단독]'
    for _ in range(2):
        m = OUTLET_TAIL.search(t)
        if m and len(t) - len(m.group(0)) >= 10 and not re.search(r'위고비|세마글루|오젬픽|췌장염|위마비|자살|NAION|실명', m.group(0)):
            t = t[:m.start()].rstrip()
    return t


def units(article_ids):
    rows = []
    for aid in article_ids:
        f = ROOT / 'raw_news' / f'{aid}.json'
        r = json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}
        if r.get('crawl_status') != 'body_extracted':
            continue
        title = r.get('title_verified') or r.get('title') or ''
        rows.append({'article_id': aid, 'unit': 'title', 'position': 0, 'text_ko': clean_title(title)})
        body = '\n'.join(p for p in paragraphs(r['body']) if p.strip() != title.strip())
        for i, s in enumerate(claims.split_sentences(body)):
            rows.append({'article_id': aid, 'unit': 'body', 'position': i, 'text_ko': s})
    for r in rows:
        r['uid'] = f"{r['article_id']}_{r['unit'][0]}{r['position']:03d}"
    return rows


def _device(device):
    if device != 'auto':
        return device
    try:
        import ctranslate2
        return 'cuda' if ctranslate2.get_cuda_device_count() > 0 else 'cpu'
    except Exception:
        return 'cpu'


def _ct2(path, device, threads):
    if device == 'cuda':
        import torch  # noqa: F401  (loads the CUDA runtime DLLs, e.g. cublas64_12.dll, that the ctranslate2 wheel uses on Windows)
    import ctranslate2
    return ctranslate2.Translator(str(path), device=device, compute_type='int8_float16' if device == 'cuda' else 'int8', intra_threads=threads)


class Madlad:
    name = 'google/madlad400-3b-mt (CTranslate2 int8)'

    def __init__(self, models, threads, device='cpu'):
        import transformers
        self.tr = _ct2(models / 'madlad3b-ct2', device, threads)
        self.tok = transformers.T5Tokenizer.from_pretrained(str(models / 'madlad3b'))

    def __call__(self, texts, n):
        src = [self.tok.convert_ids_to_tokens(self.tok.encode('<2en> ' + t)) for t in texts]
        res = self.tr.translate_batch(src, beam_size=max(5, n), num_hypotheses=n, max_decoding_length=256, repetition_penalty=1.1, max_batch_size=8)
        return [[self.tok.decode(self.tok.convert_tokens_to_ids(h), skip_special_tokens=True) for h in r.hypotheses] for r in res]


class Nllb:
    name = 'facebook/nllb-200-distilled-1.3B (CTranslate2 int8)'

    def __init__(self, models, threads, device='cpu'):
        import transformers
        self.tr = _ct2(models / 'nllb13-ct2', device, threads)
        self.tok = transformers.AutoTokenizer.from_pretrained(str(models / 'nllb13'), src_lang='kor_Hang')

    def __call__(self, texts, n):
        src = [self.tok.convert_ids_to_tokens(self.tok.encode(t)) for t in texts]
        res = self.tr.translate_batch(src, target_prefix=[['eng_Latn']] * len(src), beam_size=max(5, n), num_hypotheses=n, max_decoding_length=256, repetition_penalty=1.1, max_batch_size=8)
        return [[self.tok.decode(self.tok.convert_tokens_to_ids(h[1:]), skip_special_tokens=True) for h in r.hypotheses] for r in res]


class Pipeline:
    """Terminology constraint -> MADLAD x4 + NLLB x2 n-best -> LaBSE selection (one object, models loaded once)."""

    def __init__(self, models, threads=4, device='auto'):
        from sentence_transformers import SentenceTransformer
        self.device = _device(device)
        self.mad, self.nl = Madlad(models, threads, self.device), Nllb(models, threads, self.device)
        self.labse = SentenceTransformer('sentence-transformers/LaBSE', device='cuda' if self.device == 'cuda' else 'cpu')

    def __call__(self, part):
        """part: rows with text_ko; each row gets text_en, candidates, selection and the first-beam baseline."""
        src = [constrain(r['text_ko']) for r in part]
        c1, c2 = self.mad(src, 4), self.nl(src, 2)
        for r, s, m, n in zip(part, src, c1, c2):
            cands = [{'system': 'madlad', 'rank': k, 'text': t} for k, t in enumerate(m)] + [{'system': 'nllb', 'rank': k, 'text': t} for k, t in enumerate(n)]
            emb = self.labse.encode([r['text_ko']] + [c['text'] for c in cands], normalize_embeddings=True)
            for c, e in zip(cands, emb[1:]):
                c['labse'] = round(float(emb[0] @ e), 4)
            best = max(cands, key=lambda c: (c['labse'], -c['rank']))
            r.update(text_ko_constrained=s, candidates=cands, text_en=best['text'], selected=f"{best['system']}#{best['rank']}",
                     labse=best['labse'], text_en_baseline=m[0], labse_baseline=cands[0]['labse'])
        return part


def translate_texts(texts, models, device='auto', threads=4, chunk=24, pipe=None):
    """Translate a list of Korean units; returns one row per text (same procedure as the article run)."""
    pipe = pipe or Pipeline(pathlib.Path(models), threads, device)
    rows = [{'text_ko': t} for t in texts]
    for i in range(0, len(rows), chunk):
        pipe(rows[i:i + chunk])
    return rows


def article_ids_from(path):
    data = json.loads(path.read_text(encoding='utf-8'))
    if isinstance(data, dict) and 'articles' in data:
        return [d['doc_id'] for d in data['articles']]
    from crawl_common import article_id
    return [x if isinstance(x, str) else (x.get('article_id') or article_id(x['canonical_url'])) for x in data]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--models', required=True)
    ap.add_argument('--articles', default='pivot_candidates.json', help='JSON list with canonical_url or article_id, or a build_corpus.py corpus file')
    ap.add_argument('--threads', type=int, default=4)
    ap.add_argument('--chunk', type=int, default=24)
    ap.add_argument('--device', default='auto', choices=['auto', 'cuda', 'cpu'])
    a = ap.parse_args(argv)
    models = pathlib.Path(a.models)
    src_path = pathlib.Path(a.articles)
    ids = article_ids_from(src_path if src_path.is_absolute() else ROOT / src_path)
    rows = units(ids)
    done = {r['uid']: r for r in json.loads(OUT.read_text(encoding='utf-8'))['rows']} if OUT.exists() else {}
    todo = [r for r in rows if not (r['uid'] in done and done[r['uid']]['text_ko'] == r['text_ko'])]
    print('units', len(rows), 'cached', len(rows) - len(todo), flush=True)
    if todo:
        pipe = Pipeline(models, a.threads, a.device)
        print('device', pipe.device, flush=True)
        for i in range(0, len(todo), a.chunk):
            for r in pipe(todo[i:i + a.chunk]):
                done[r['uid']] = r
            if (i // a.chunk) % 10 == 0 or i + a.chunk >= len(todo):
                OUT.write_text(json.dumps({'method': 'terminology constraint + n-best (MADLAD-400 3B x4, NLLB-200 1.3B x2) + LaBSE selection',
                                           'systems': [Madlad.name, Nllb.name, 'sentence-transformers/LaBSE'], 'date': datetime.date.today().isoformat(),
                                           'device': pipe.device, 'rows': list(done.values())}, ensure_ascii=False, indent=1), encoding='utf-8')
            print(min(i + a.chunk, len(todo)), '/', len(todo), flush=True)
    print('written', OUT)


if __name__ == '__main__':
    sys.exit(main())
