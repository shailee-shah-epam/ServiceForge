# Extractive, deterministic summariser (no LLM call on the hot path): keeps the highest-value sentences in original order within a token cap.
import re
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tokens import estimate, truncate

# Markdown -> plain prose. Underscores are kept (they are part of identifiers such as TRAVEL_BUFFER_MINUTES); abbreviations are protected from sentence splitting.


def unprotect(t):
    return t.replace('\u0001', '.')


def clean(t):
    t = re.sub(r'```[\s\S]*?```', ' ', t)
    t = re.sub(r'(^|\n)\s*[-*]\s+', r'\1', t)
    t = re.sub(r'[*`>#]+', '', t)
    t = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', t)
    t = re.sub(r'\b(e\.g|i\.e|etc|vs)\.(?=\s)', lambda m: m.group(1) + '\u0001', t, flags=re.I)
    t = re.sub(r'\s+', ' ', t).strip()
    return t


def summarize(text, max_tokens):
    c = clean(text)
    if estimate(c) <= max_tokens:
        return unprotect(c)
    sentences = [s for s in re.split(r'(?<=[.!?])\s+', c) if s]   # split only where punctuation is followed by whitespace (keeps `a.equals(b)` intact)
    scored = []
    for i, s in enumerate(sentences):
        score = (3 if i == 0 else 0) + (1 if re.search(r'\d', s) else 0) + \
            (1 if re.search(r'(because|must|never|rejected|instead|root cause|fix|why)', s, re.I) else 0)
        scored.append({'s': s.strip(), 'i': i, 'score': score})
    keep = []
    used = 0
    for x in sorted(scored, key=lambda a: (-a['score'], a['i'])):
        n = estimate(x['s']) + 1
        if used + n <= max_tokens:
            keep.append(x)
            used += n
    out = ' '.join(x['s'] for x in sorted(keep, key=lambda a: a['i']))
    return unprotect(out if (out and estimate(out) <= max_tokens) else truncate(c, max_tokens))
