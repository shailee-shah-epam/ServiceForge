import math
import re
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import CHARS_PER_TOKEN
# Conservative estimator (over-counts vs. typical tokenizers) so the ceiling is never exceeded in practice. See audit gap G4.


def estimate(text):
    return math.ceil(len(text or '') / CHARS_PER_TOKEN)


def truncate(text, max_tokens):
    if estimate(text) <= max_tokens:
        return text
    max_chars = int(max_tokens * CHARS_PER_TOKEN) - 1
    cut = text[:max_chars]
    sp = cut.rfind(' ')
    base = cut[:sp] if sp > max_chars * 0.6 else cut
    return re.sub(r'[\s,;:.\-]+$', '', base) + '…'
