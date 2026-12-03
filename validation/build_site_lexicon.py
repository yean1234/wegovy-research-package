"""Inject sample_lexicon.json into site_template_lexicon.html -> index_lexicon.html (round-4 page: lexicon coding).

Usage: python build_site_lexicon.py [CRITERIA_URL]
CRITERIA_URL is the page the guide tab links to for the category definitions (default: docs/lexicon_changes.md on GitHub).
"""
import json
import pathlib
import sys

H = pathlib.Path(__file__).parent
URL = sys.argv[1] if len(sys.argv) > 1 else 'https://github.com/yean1234/wegovy-research-package/blob/main/docs/lexicon_changes.md'
data = json.dumps(json.loads((H / 'sample_lexicon.json').read_text(encoding='utf-8')), ensure_ascii=False).replace('</', '<\\/')
page = (H / 'site_template_lexicon.html').read_text(encoding='utf-8').replace('/*DATA*/', data).replace('/*NOTION_URL*/', URL)
(H / 'index_lexicon.html').write_text(page, encoding='utf-8')
print('index_lexicon.html', len(page) // 1024, 'KB')
