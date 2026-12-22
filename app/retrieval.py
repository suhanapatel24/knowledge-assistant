"""Dense, keyword and hybrid search, with filtering applied before ranking."""
import math
import re
from collections import Counter

from qdrant_client import QdrantClient, models

from ingestion.index import COLLECTION

from .ollama import embed

# name -> (use keyword search too, drop superseded versions)
CONFIGS = {"dense": (False, False), "hybrid": (True, False), "hybrid_current": (True, True)}
AUDIENCES = {"public": ["public"], "staff": ["public", "staff"]}


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text.lower())


def bm25(query: str, docs: list[str], k1: float = 1.5, b: float = 0.75) -> list[float]:
    corpus = [Counter(tokens(d)) for d in docs]
    if not corpus:
        return []
    average = sum(sum(c.values()) for c in corpus) / len(corpus)
    scores = [0.0] * len(corpus)
    for term in set(tokens(query)):
        containing = sum(term in c for c in corpus)
        idf = math.log(1 + (len(corpus) - containing + 0.5) / (containing + 0.5))
        for i, c in enumerate(corpus):
            tf = c[term]
            scores[i] += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * sum(c.values()) / average))
    return scores


def search(client: QdrantClient, question: str, role: str = "public",
           config: str = "hybrid_current", k: int = 5, embed_fn=embed) -> list[dict]:
    keyword, current_only = CONFIGS[config]
    # Unknown roles raise KeyError: fail closed, never open.
    must = [models.FieldCondition(key="audience", match=models.MatchAny(any=AUDIENCES[role]))]
    if current_only:
        must.append(models.FieldCondition(key="current", match=models.MatchValue(value=True)))
    allowed = models.Filter(must=must)

    dense = client.query_points(
        COLLECTION, query=embed_fn([question], "search_query")[0],
        query_filter=allowed, limit=20, with_payload=True,
    ).points
    if not keyword:
        return [p.payload for p in dense[:k]]

    # Keyword search sees only the same permitted passages.
    points, _ = client.scroll(COLLECTION, scroll_filter=allowed, limit=10_000, with_payload=True)
    scores = bm25(question, [p.payload["text"] for p in points])
    ranked = sorted((pair for pair in zip(scores, points) if pair[0] > 0), key=lambda x: -x[0])[:20]

    fused, payloads = Counter(), {}
    for ranking in ([p for p in dense], [p for _, p in ranked]):
        for rank, point in enumerate(ranking, start=1):
            fused[point.id] += 1 / (60 + rank)  # reciprocal rank fusion
            payloads[point.id] = point.payload
    return [payloads[i] for i, _ in fused.most_common(k)]
