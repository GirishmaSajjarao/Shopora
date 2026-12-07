"""Small catalogue retrieval over live SQLite records, with no provider dependency."""
import re
import unicodedata
from collections import Counter
from functools import lru_cache
from math import log, sqrt

STOP = frozenset('a an and are best can compare does exact for have how i in is it me of on please price product products rupees show suggest the to under up what which with you'.split())
ALIASES = {'notebook': 'laptop', 'laptops': 'laptop', 'notebooks': 'laptop',
           'coding': 'programming', 'headset': 'headphones', 'earphones': 'headphones'}
BUDGET = re.compile(r'\b(under|below|less than|up to|at most|max(?:imum)?|within)\s*(?:inr|rs\.?|\u20b9)?\s*(\d[\d,]*(?:\.\d+)?)\s*(k\b|thousand\b)?', re.I)


def normalize(value):
    return unicodedata.normalize('NFKC', value).casefold()


def terms(value):
    return [ALIASES.get(word, word) for word in re.findall(r'[^\W_]+', value)
            if word not in STOP and not word.isdecimal()]


@lru_cache(maxsize=2)
def index(documents):
    vectors = [Counter(terms(' '.join((name, name, category, description))))
               for name, category, description in documents]
    frequency = Counter(word for vector in vectors for word in vector)
    weights = {word: 1 + log((1 + len(vectors)) / (1 + count))
               for word, count in frequency.items()}
    norms = [sqrt(sum((count * weights[word]) ** 2 for word, count in vector.items()))
             for vector in vectors]
    return vectors, weights, norms


def retrieve(catalogue, question, limit=6):
    query = normalize(question)
    budget = BUDGET.search(query)
    ceiling = float(budget[2].replace(',', '')) * (1000 if budget[3] else 1) if budget else None
    documents = tuple(tuple(normalize(str(product[key] or '')) for key in
                            ('name', 'category', 'description')) for product in catalogue)
    vectors, weights, norms = index(documents)
    query_vector = Counter(terms(BUDGET.sub('', query)))
    query_norm = sqrt(sum((count * weights.get(word, 1)) ** 2 for word, count in query_vector.items()))
    categories = {category for _, category, _ in documents
                  if re.search(r'(?<!\w)' + re.escape(category) + r'(?!\w)', query)}
    ranked = []
    for product, (name, category, _), vector, norm in zip(catalogue, documents, vectors, norms):
        exact = bool(name and re.search(r'(?<!\w)' + re.escape(name) + r'(?!\w)', query))
        if budget and (not product['stock'] or product['price'] > ceiling
                       or product['price'] == ceiling and budget[1] in ('under', 'below', 'less than')):
            continue
        if categories and category not in categories and not exact and not set(terms(name)).intersection(query_vector):
            continue
        overlap = vector.keys() & query_vector.keys()
        if not overlap and not exact:
            continue
        cosine = (sum(vector[word] * query_vector[word] * weights[word] ** 2 for word in overlap)
                  / (norm * query_norm)) if norm and query_norm else 0
        name_overlap = len(set(terms(name)).intersection(query_vector))
        ranked.append((exact, name_overlap + cosine, product['id'], product))
    ranked.sort(key=lambda row: (-row[0], -row[1], row[2]))
    return [row[-1] for row in ranked[:limit]]
