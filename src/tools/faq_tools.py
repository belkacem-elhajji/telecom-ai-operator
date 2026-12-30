"""
src/tools/faq_tools.py
-----------------------
Tiny BM25 retriever over a local JSON FAQ file. No external service needed.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import List

from rank_bm25 import BM25Okapi

from config import logger
from src.schemas.tools import FaqHit, RetrieveFaqInput, RetrieveFaqOutput

FAQ_PATH = Path(__file__).resolve().parents[2] / "data" / "faq" / "telecom_faq.json"


def _tokenize(text: str) -> List[str]:
    """Lightweight tokenizer (lowercase, keep alphanumerics)."""
    import re
    return re.findall(r"[a-zA-Zà-ÿÀ-Ÿ0-9]+", text.lower())


@lru_cache(maxsize=1)
def _load_faq() -> tuple[list[dict], BM25Okapi]:
    if not FAQ_PATH.exists():
        logger.warning(f"FAQ file not found at {FAQ_PATH}; returning empty retriever.")
        return [], BM25Okapi([[""]])
    with FAQ_PATH.open("r", encoding="utf-8") as f:
        items = json.load(f)
    corpus = [_tokenize(f"{item['question']} {item['answer']}") for item in items]
    return items, BM25Okapi(corpus)


def retrieve_faq(payload: RetrieveFaqInput) -> RetrieveFaqOutput:
    items, bm25 = _load_faq()
    if not items:
        return RetrieveFaqOutput(hits=[])
    query_tokens = _tokenize(payload.query)
    if not query_tokens:
        return RetrieveFaqOutput(hits=[])
    scores = bm25.get_scores(query_tokens)
    ranked = sorted(zip(items, scores), key=lambda x: x[1], reverse=True)
    hits = [
        FaqHit(question=item["question"], answer=item["answer"], score=float(score))
        for item, score in ranked[: payload.top_k]
        if score > 0
    ]
    return RetrieveFaqOutput(hits=hits)
