"""Shared preprocessing (step 5): sentence split, Kiwi tokenisation, article title/lead/body parts.

- Korean sentences end with a sentence-final ending + punctuation (다./요./까?) or a closing quote; paragraphs
  (lines of the extracted body) are always sentence boundaries. Kiwi's own splitter is not used because it
  attaches leading hanja such as '美' to the previous sentence.
- Tokens: Kiwi morphemes, content tags only (NNG, NNP, VV, VA, XR, SL, MAG), verbs/adjectives as lemma + '다',
  English lower-cased. Numbers and particles are dropped; the dictionaries (lexicon.py) work on the surface
  text, tokens are only for TF-IDF / Naive Bayes / LDA / log-odds.
"""
import re,functools
from label_articles import paragraphs,lead
KEEP={'NNG','NNP','VV','VA','XR','SL','MAG'}
STOP={'위고비','기자','뉴스','사진','제공','하다','되다','있다','없다','않다','이다','같다','보다','따르다','대하다','통하다','위하다','밝히다','말하다','전하다',
      'news','com','co','kr','www','http','https'}
SENT_END=re.compile(r'(?<=[다요까죠][.!?])\s+|(?<=[다요][.!?]["”’\'])\s+|(?<=[.!?])\s+(?=[A-Z"“])')
def sentences_ko(text):
 out=[]
 for para in re.split(r'\n+',text or ''):
  out+=[s.strip() for s in SENT_END.split(para) if s.strip()]
 return out
def sentences_en(text):
 return [x.strip() for x in re.split(r'(?<=[.!?])\s+(?=[A-Z0-9(\[])',text or '') if x.strip()]
@functools.lru_cache(maxsize=1)
def kiwi():
 from kiwipiepy import Kiwi
 return Kiwi()
def tokens(text):
 out=[]
 for t in kiwi().tokenize(text or ''):
  if t.tag not in KEEP:continue
  w=t.form.lower()+('다' if t.tag in ('VV','VA') else '')
  if len(w)<2 or w in STOP:continue
  out.append(w)
 return out
def article_parts(title,body):
 """title / lead (first 3 paragraphs or 4 sentences, label_articles.lead) / body paragraphs (article text only)."""
 paras=paragraphs(body or '')
 return {'title':title or '','lead':lead(body or ''),'paragraphs':paras,'body':'\n'.join(paras)}
