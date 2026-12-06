"""English-side coder for the 'English pivot' analysis (analyze_rq_en.py).

One English ruler for all three groups: paper abstracts in the original English, and article bodies /
titles machine-translated from Korean into English (translate_articles.py).

  claim filter   drug term AND adverse-event term in the same sentence. The terms are the English side of
                 config/lexicon_ko.yaml (drug_terms, outcome_terms, and the *_broad lists used only in the
                 sensitivity run), so the filter means the same thing in both languages.
  strength       preprocess_abstracts.score_sentence with scripts/certainty_lexicon_en.json (Sumner 2014
                 levels 0-6), collapsed to direct / possible / association / none exactly as the Korean
                 lexicon does (6 / 5,4 / 3,2 / 1; docs/certainty_lexicon_source.md section 7).
  conditions     MAIN: config/lexicon_en_conditions.yaml, the English condition lexicon the team already
                 had (copied unchanged from yean1234/TextMining-med-claim-trace config/lexicon_en.yaml):
                 population / dose / duration / design / limitation / sample_size.
                 `population_specific` is the same population list without the bare words 'patients',
                 'participants', 'adults' (the Korean lexicon v2 dropped 환자·참가자·성인 for the same
                 reason: they occur in almost every text and cannot tell groups apart).
                 SENSITIVITY (`conditions_ext`): COND below, a PROJECT OPERATIONALISATION that renders the
                 entries of config/lexicon_ko.yaml `conditions` in English. Not validated against human coding.
"""
import functools, pathlib, re

import yaml

import preprocess_abstracts as pa

ROOT = pathlib.Path(__file__).parent
STRENGTHS = ['direct', 'possible', 'association', 'none']
CONDITIONS = ['population', 'dose', 'duration', 'design', 'sample_size', 'limitation']
COLLAPSE = {6: 'direct', 5: 'possible', 4: 'possible', 3: 'association', 2: 'association', 1: 'none', 0: None}

DRUG = r'\b(?:wegovy|semaglutide|ozempic|rybelsus)\b'
DRUG_BROAD = (r'\bGLP[-\s]?1|\b(?:anti[-\s]?)?obesity\s+(?:drugs?|medications?|medicines?|treatments?|pills?|injections?|shots?)'
              r'|\bweight[-\s]?loss\s+(?:drugs?|medications?|medicines?|treatments?|pills?|injections?|shots?|jabs?)'
              r'|\bdiabetes\s+(?:drugs?|medications?|medicines?)|\bdiet\s+(?:drugs?|pills?|injections?|shots?)|\bslimming\s+(?:drugs?|pills?|jabs?)')
OUTCOME = {
    'NAION': r'\bNAION\b|non[-\s]?arteritic|isch(?:a)?emic\s+optic\s+neuropath',
    'GASTROPARESIS': r'gastroparesis|(?:stomach|gastric)\s+paralysis',
    'PANCREATITIS': r'pancreatitis',
    'SUICIDALITY': r'suicid|self[-\s]?harm|self[-\s]?injur',
}
OUTCOME_BROAD = {'NAION': r'optic\s+nerve|blind(?:ness)?\b|(?:vision|sight|visual)\s+loss|loss\s+of\s+(?:vision|sight)'}

COND = {
    'population': [
        r'\b(?:aged?|ages)\s*(?:≥|>=|>|<|≤|<=)?\s*\d{1,3}\b', r'\b\d{1,3}\s*(?:years?|yrs?)[-\s]?(?:old|of\s+age)\b', r'\b(?:over|under|above|below)\s+(?:the\s+age\s+of\s+)?\d{2}\b',
        r'\bolder\s+(?:adults?|people|patients?|persons?|individuals?)\b', r'\belderly\b', r'\bseniors?\b', r'\bmiddle[-\s]aged\b',
        r'\bchildren\b', r'\bpa?ediatric\b', r'\badolescents?\b', r'\bteen(?:ager)?s?\b', r'\binfants?\b',
        r'\bpregnan(?:t|cy)\b', r'\bchildbearing\b', r'\b(?:wo)?men\b', r'\b(?:fe)?males?\b',
        r'\bnon[-\s]?diabetic\b', r'\bwithout\s+(?:type\s+2\s+)?diabetes\b', r'\bno\s+diabetes\b',
        r'\btype\s*[12]\s*diabet(?:es|ic)(?!\s+(?:drug|medication|medicine|treatment|therapy))', r'\bT[12]DM?\b',
        r'\b(?:medical\s+)?history\s+of\b', r'\bpre[-\s]?existing\b', r'\bunderlying\s+(?:disease|condition)s?\b', r'\bcomorbidit',
        r'\bhigh[-\s]risk\s+(?:group|patients?|individuals?|population)s?\b', r'\b(?:Koreans?|Asians?|Caucasians?|Western(?:ers)?|white|black)\s+(?:patients?|people|adults?|population|participants?|individuals?)\b',
    ],
    'dose': [r'\b\d+(?:\.\d+)?\s*(?:mg|μg|mcg|IU|milligrams?)\b', r'\bdos(?:e|es|age|ing)\b'],
    'duration': [
        r'\b\d{1,3}(?:\.\d+)?\s*(?:[-\s]?)(?:years?|months?|weeks?)\b(?!\s*(?:old|of\s+age|ago|(?:or|and)\s+(?:older|younger|over|above|under)))', r'\blong[-\s]term\b', r'\bshort[-\s]term\b',
        r'\bfollow(?:ed)?[-\s]?up\b', r'\bfollowed\s+(?:for|over|up)\b', r'\bcumulative\s+(?:dose|use|exposure|duration)\b', r'\bfor\s+a\s+long\s+(?:time|period)\b',
    ],
    'design': [
        r'\bcohort\b', r'\bobservational\b', r'\bretrospective', r'\bprospective', r'\brandomi[sz]ed\b', r'(?-i:\bRCTs?\b)', r'\b(?:clinical|controlled)\s+trials?\b',
        r'\bplacebo\b', r'\bdouble[-\s]blind', r'\bmeta[-\s]?analys[ei]s\b', r'\bsystematic\s+review', r'\bcase[-\s]control', r'\bcase\s+(?:report|series|stud(?:y|ies))',
        r'\bsingle[-\s](?:cent(?:er|re)|institution)', r'\bdatabases?\b', r'\bbig\s+data\b', r'\b(?:health\s+)?insurance\s+(?:claims|data|records?)', r'\bclaims\s+data',
        r'\belectronic\s+(?:health|medical)\s+records?\b', r'(?-i:\bEHRs?\b)', r'\badverse\s+event\s+reporting', r'(?-i:\bFAERS\b)', r'\bpharmacovigilance\b', r'\bdisproportionality\b',
        r'\breal[-\s]world\b', r'\bsurvey', r'\bquestionnaire', r'\b(?:propensity[-\s]score\s+)?match(?:ed|ing)\b',
    ],
    'limitation': [
        r'\b(?:causal(?:ity)?|cause[-\s]and[-\s]effect|causal\s+relationship|causation)\b[^.]{0,60}\b(?:not|cannot|can\'t|could\s+not|unable|unclear|uncertain|unproven|yet\s+to|remains?\s+to\s+be|difficult)\b',
        r'\b(?:not|cannot|can\'t|could\s+not|does\s+not|did\s+not|doesn\'t|didn\'t|unable\s+to)\b[^.]{0,40}\b(?:prove|establish|demonstrate|confirm|determine|conclude|infer|mean)\w*\s[^.]{0,30}\b(?:caus|causal)',
        r'\b(?:further|additional|more|future|follow[-\s]up|larger)\s+(?:\w+\s+){0,2}?(?:research|stud(?:y|ies)|investigations?|trials?|verification|work)\b[^.]{0,30}\b(?:need|requir|warrant|necessary|should)',
        r'\b(?:need|requir|warrant)\w*\s+(?:further|additional|more|future)\s+(?:\w+\s+){0,2}?(?:research|stud(?:y|ies)|investigations?|trials?)',
        r'\blimitations?\b', r'\blimited\s+by\b', r'\bcannot\s+be\s+(?:concluded|generali[sz]ed|ruled\s+out)\b', r'\b(?:hard|difficult|premature|too\s+early)\s+to\s+(?:conclude|generali[sz]e|say)',
        r'\b(?:interpret\w*|interpretation)\b[^.]{0,30}\b(?:caution|cautious|careful)', r'\bcaution\w*\b[^.]{0,30}\binterpret', r'\bover[-\s]?interpret', r'\bgenerali[sz](?:e|ed|ation|ability|able)\b',
        r'\b(?:does|do|did)\s+not\s+(?:necessarily\s+)?mean\b', r'\bconfound(?:ing|ers?|ed)\b(?![^.]{0,30}\b(?:adjust|control))', r'\b(?:only|merely|just)\s+an?\s+associat', r'\bassociation,?\s+not\s+(?:causation|a\s+caus)',
        r'\bshould\s+not\s+(?:stop|discontinue)\b', r'\bresidual\s+confounding\b',
    ],
    'sample': [r'\b[nN]\s*=\s*\d', r'\b\d[\d,]*(?:\.\d+)?\s*(?:million\s+|thousand\s+)?(?:patients?|participants?|people|persons?|adults?|users?|individuals?|subjects?|cases?|women|men|recipients?|pairs?)\b',
               r'\b(?:hundreds|thousands|millions)\s+of\s+(?:patients?|people|users?|participants?)'],
}
_C = {k: [re.compile(p, re.I) for p in v] for k, v in COND.items()}
_RE = {'drug': re.compile(DRUG, re.I), 'drug_broad': re.compile(DRUG + '|' + DRUG_BROAD, re.I),
       'out': {g: re.compile(p, re.I) for g, p in OUTCOME.items()},
       'out_broad': {g: re.compile(OUTCOME[g] + ('|' + OUTCOME_BROAD[g] if g in OUTCOME_BROAD else ''), re.I) for g in OUTCOME}}


@functools.lru_cache(maxsize=1)
def lexicon():
    return pa.load_lexicon()


def is_claim(sentence, broad_drug=False, broad_outcome=False):
    d = _RE['drug_broad' if broad_drug else 'drug'].search(sentence)
    o = any(p.search(sentence) for p in _RE['out_broad' if broad_outcome else 'out'].values())
    return bool(d and o)


def conditions_ext(sentence):
    return {('sample_size' if k == 'sample' else k): bool(any(p.search(sentence) for p in pats)) for k, pats in _C.items()}


@functools.lru_cache(maxsize=1)
def _uploaded():
    d = yaml.safe_load((ROOT.parent / 'config' / 'lexicon_en_conditions.yaml').read_text(encoding='utf-8'))['conditions']
    comp = {k: [re.compile(e[3:] if e.startswith('re:') else re.escape(e), re.I) for e in v] for k, v in d.items()}
    comp['population_specific'] = [re.compile(r'\baged?\s+\d', re.I), re.compile(r'\b(children|adolescents?|pregnan\w*|women|men|older)\b', re.I)]
    return comp


def conditions(sentence):
    """Uploaded English condition lexicon (main)."""
    return {k: bool(any(p.search(sentence) for p in pats)) for k, pats in _uploaded().items()}


# Effect-measure rule (2026-12-05, OPTIONAL, off by default; the main analysis does not use it until the
# human validation has scored these sentences). A claim sentence with no strength cue that reports a relative
# effect measure is counted as `association`:
#   - an N-fold / N-times expression together with a risk noun ("a 4.28-fold risk", "nine times as likely"), or
#   - a ratio measure (hazard / odds / risk / rate ratio, relative risk, HR / OR / RR ... followed by a number).
# Grounds: ratio measures are "measures of association" (CDC, Principles of Epidemiology, lesson 3 section 5);
# Sumner 2014 level 2 lists 'have higher/lower rates of'; Yu, Li & Wang 2019 label "have an elevated risk of"
# correlational. The rule only fills sentences that have no cue, so a stronger verb still wins ("raises the risk
# ninefold" stays direct - Sumner: "stronger statements trumped weaker ones"). Both forms must be switched on
# together: articles say "N배" where abstracts say "HR 4.28", and adding one form alone tilts the comparison
# (results/rq_en_results.json -> sensitivity_effect_measure). The Korean lexicon has had the N배 form since v2.
_NUM = r'(?:\d+(?:\.\d+)?|two|three|four|five|six|seven|eight|nine|ten)'
NFOLD = re.compile(rf'\b{_NUM}[-\s]?(?:fold|times)\b|\b(?:twice|doubl(?:e[ds]?|ing)|tripl(?:e[ds]?|ing))\b', re.I)
RISK_NOUN = re.compile(r'\b(?:risks?|rates?|incidence|likelihood|odds|chance|likely|hazard|cases)\b', re.I)
RATIO = re.compile(r'\b(?:hazard|odds|risk|rate|prevalence)\s+ratios?\b|\brelative\s+risk\b|(?-i:\ba?(?:HR|OR|RR|IRR|ROR|PRR)\b)\s*[=:,(]?\s*\d', re.I)


def effect_measure(sentence):
    """'nfold' / 'ratio' / None: which relative effect measure the sentence reports."""
    if NFOLD.search(sentence) and RISK_NOUN.search(sentence):
        return 'nfold'
    return 'ratio' if RATIO.search(sentence) else None


def code_sentence(sentence, broad_drug=False, broad_outcome=False, effect_measure_rule=False, forms=('nfold', 'ratio')):
    """-> {'is_claim', 'strength' (None when no cue), 'level', 'hedges', 'boosters', 'conditions', 'question',
    'effect_measure' (form found, whatever the rule setting), 'by_effect_measure_rule'}."""
    s = pa.score_sentence(sentence, lexicon())
    strength, em = COLLAPSE[s['level']], effect_measure(sentence)
    filled = bool(effect_measure_rule and s['level'] == 0 and em in forms)
    return {'is_claim': is_claim(sentence, broad_drug, broad_outcome), 'level': s['level'], 'strength': 'association' if filled else strength,
            'effect_measure': em, 'by_effect_measure_rule': filled,
            'hedges': s['hedges'], 'boosters': s['boosters'], 'conditions': conditions(sentence), 'conditions_ext': conditions_ext(sentence),
            'question': sentence.rstrip().rstrip('"\'”’').endswith('?'), 'cues': [m['cue'] for m in s['matched_cues']]}
