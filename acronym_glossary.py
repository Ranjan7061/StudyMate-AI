"""Deterministic lookup for common computing full forms, independent of NLP matching."""
import csv
import re
from functools import lru_cache
from pathlib import Path

GLOSSARY = Path(__file__).with_name("acronyms.csv")
FULL_FORM_INTENT = re.compile(
    r"\b(?:full\s*form|full\s*name|long\s*form|expanded\s*form|stand\s+for|stands\s+for|abbreviation\s+expansion|expand\s+the\s+acronym)\b"
    r"|पूरा\s*नाम|पूर्ण\s*रूप|फुल\s*फॉर्म|फुल\s*फार्म|पूरा\s*रूप",
    re.I,
)
# Spelled-out Hindi letter names for frequent terms.
HINDI_ALIASES = {
    "डीबीएमएस":"DBMS","डी बी एम एस":"DBMS","आरडीबीएमएस":"RDBMS","आर डी बी एम एस":"RDBMS",
    "एसक्यूएल":"SQL","एस क्यू एल":"SQL","एआई":"AI","ए आई":"AI","एमएल":"ML","एम एल":"ML",
    "एनएलपी":"NLP","एन एल पी":"NLP","सीपीयू":"CPU","सी पी यू":"CPU",
    "रैम":"RAM","रोम":"ROM","एचटीएमएल":"HTML","सीएसएस":"CSS","आईपी":"IP","यूआरएल":"URL",
    "लैन":"LAN","वैन":"WAN","वीपीएन":"VPN","ओएस":"OS","एपीआई":"API","पीडीएफ":"PDF",
    "टीसीपी":"TCP","डीएनएस":"DNS","एसडीएलसी":"SDLC","आईओटी":"IOT",
}

@lru_cache(maxsize=1)
def load_glossary():
    with GLOSSARY.open(encoding="utf-8",newline="") as handle:
        return {r["acronym"].upper():r for r in csv.DictReader(handle)}

def normalize_acronym_text(text):
    # D.B.M.S. and D B M S are normal study shorthand.
    for alias,term in sorted(HINDI_ALIASES.items(),key=lambda x:-len(x[0])):
        text=text.replace(alias, " "+term+" ")
    text=re.sub(r"(?<![A-Za-z0-9])(?:[A-Za-z][.\s]){2,}[A-Za-z](?:\.)?(?![A-Za-z0-9])",
                lambda m:re.sub(r"[.\s]","",m.group()),text)
    return text

def has_full_form_intent(text):
    return bool(FULL_FORM_INTENT.search(text))

def recognized_terms(text):
    glossary=load_glossary()
    words=re.findall(r"[A-Za-z][A-Za-z0-9]*",normalize_acronym_text(text))
    return list(dict.fromkeys(w.upper() for w in words if w.upper() in glossary))

def lookup_full_form(text):
    """Returns (handled, dict/None); unknown explicit expansions never fall into fuzzy retrieval."""
    glossary=load_glossary()
    q=normalize_acronym_text(text).strip()
    # A single bare abbreviation, or an explicit request for expansion.
    bare=q.strip(" ?.!।").upper()
    explicit=has_full_form_intent(q)
    terms=recognized_terms(q) if explicit else ([bare] if bare in glossary else [])
    if not explicit and not terms:
        return False,None
    if not terms:
        return True,None
    rows=[glossary[t] for t in terms]
    english="\n".join(f"{r['acronym']} stands for {r['full_form']}." for r in rows)
    hindi="\n".join(f"{r['acronym']} का पूरा नाम {r['full_form']} है।" for r in rows)
    hinglish="\n".join(f"{r['acronym']} ka full form {r['full_form']} hai." for r in rows)
    questions=" / ".join(r["acronym"] for r in rows)
    return True,{"subject":"Acronym glossary","question":f"{questions} full form","answer":english,
                 "question_hi":f"{questions} का पूरा नाम","answer_hi":hindi,
                 "question_hinglish":f"{questions} ka full form","answer_hinglish":hinglish,
                 "source_type":"glossary"}
