"""Inject sample_strength.json into site_template_strength.html -> index_strength.html (strength-lexicon validation page).

Usage: python build_site_strength.py [CRITERIA_URL]
CRITERIA_URL is the page the guide tab links to for the coding criteria and their sources
(default: docs/strength_validation.md on GitHub).
"""
import json
import pathlib
import sys

H = pathlib.Path(__file__).parent
URL = sys.argv[1] if len(sys.argv) > 1 else 'https://github.com/yean1234/wegovy-research-package/blob/main/docs/strength_validation.md'
data = json.dumps(json.loads((H / 'sample_strength.json').read_text(encoding='utf-8')), ensure_ascii=False).replace('</', '<\\/')
page = (H / 'site_template_strength.html').read_text(encoding='utf-8').replace('/*DATA*/', data).replace('/*NOTION_URL*/', URL)
(H / 'index_strength.html').write_text(page, encoding='utf-8')
print('index_strength.html', len(page) // 1024, 'KB')
