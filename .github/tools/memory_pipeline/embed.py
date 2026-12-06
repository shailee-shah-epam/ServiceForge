# Local, dependency-free "embedding": signed feature hashing of word stems + character trigrams into 64 dims.
# It is a stand-in for a real embedding model/pgvector (see audit gap G2). The store records EMBEDDER so a swap forces a re-index.
import re

DIM = 64
STOP = set('the a an and or of to in on for with is are was were be been it this that these those as at by from into '
            'than then so if not no can will would should must may might do does did has have had its their there here '
            'which who what when where how why about after before over under also only more most any all each other such'.split(' '))


def fnv(s):
    h = 0x811c9dc5
    for ch in s:
        h ^= ord(ch)
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h & 0xFFFFFFFF


def stem(w):
    m = re.search(r'(ing|ed|es|s)$', w)
    if m and len(w) - len(m.group(0)) >= 3:
        return w[:m.start()]
    return w


# camelCase / snake / SCREAMING_CASE identifiers are split into sub-words so `bookJob` matches "booking a job".
def tokenize(text):
    spaced = re.sub(r'([a-z0-9])([A-Z])', r'\1 \2', text or '')
    spaced = re.sub(r'[_\-/.]+', ' ', spaced)
    words = re.findall(r'[a-z0-9]{3,}', spaced.lower())
    return [stem(w) for w in words if w not in STOP and len(stem(w)) >= 2]


def embed_tokens(weighted):   # dict/list of (token, weight) pairs -> unit vector
    v = [0.0] * DIM
    items = weighted.items() if hasattr(weighted, 'items') else weighted

    def add(feat, wgt):
        h = fnv(feat)
        v[h % DIM] += (1 if (h >> 8) & 1 else -1) * wgt

    for t, w in items:
        add('w:' + t, w)
        for i in range(0, len(t) - 3 + 1):
            add('g:' + t[i:i + 3], w * 0.35)
    n = sum(x * x for x in v) ** 0.5 or 1
    return [round((x / n) * 1000) / 1000 for x in v]


def embed_text(text):
    m = {}
    for t in tokenize(text):
        m[t] = m.get(t, 0) + 1
    return embed_tokens(m)


def cosine(a, b):
    s = 0
    for i in range(DIM):
        s += (a[i] if i < len(a) else 0) * (b[i] if i < len(b) else 0)
    return s
