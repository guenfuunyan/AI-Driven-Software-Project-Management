import math
import re
from collections import Counter
from typing import Any

from sqlmodel import Session, select

from ..models import AgentDeliberation, Comment, Risk, Task, UserStory

_STOPWORDS = {
    "và", "là", "của", "cho", "với", "các", "một", "những", "trong", "khi", "được", "này", "đó",
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "will", "have",
    "has", "into", "about", "as", "to", "in", "on", "of", "by", "at", "be", "or", "an", "is",
}


def _tokenize(text: str) -> list[str]:
    if not text:
        return []
    tokens = re.findall(r"[\wà-ỹ]+", text.lower())
    return [t for t in tokens if len(t) > 1 and t not in _STOPWORDS]


def _build_project_corpus(session: Session, project_id: int) -> list[dict[str, Any]]:
    docs: list[dict[str, Any]] = []

    for s in session.exec(
        select(UserStory).where(UserStory.project_id == project_id, UserStory.deleted_at.is_(None))
    ).all():
        docs.append(
            {
                "entity_type": "user_story",
                "entity_id": s.id,
                "title": s.title,
                "text": f"{s.title} {s.description or ''} {s.acceptance_criteria or ''}".strip(),
                "meta": {"status": s.status, "story_points": s.story_points},
            }
        )

    for t in session.exec(
        select(Task).where(Task.project_id == project_id, Task.deleted_at.is_(None))
    ).all():
        docs.append(
            {
                "entity_type": "task",
                "entity_id": t.id,
                "title": t.title,
                "text": f"{t.title} {t.description or ''}".strip(),
                "meta": {"status": t.status, "story_points": t.story_points, "assignee_id": t.assignee_id},
            }
        )

    for r in session.exec(
        select(Risk).where(Risk.project_id == project_id, Risk.deleted_at.is_(None))
    ).all():
        docs.append(
            {
                "entity_type": "risk",
                "entity_id": r.id,
                "title": r.title,
                "text": f"{r.title} {r.description or ''} {r.mitigation or ''}".strip(),
                "meta": {"category": r.category, "score": r.score, "status": r.status},
            }
        )

    for d in session.exec(
        select(AgentDeliberation).where(AgentDeliberation.project_id == project_id)
    ).all():
        docs.append(
            {
                "entity_type": "deliberation",
                "entity_id": d.id,
                "title": d.topic,
                "text": f"{d.topic} {d.consensus_summary or ''} {d.tradeoff_analysis or ''}".strip(),
                "meta": {"governance_mode": d.governance_mode, "final_decision": d.final_decision},
            }
        )

    # Include recent task/story comments for richer blocker context
    task_ids = {d["entity_id"] for d in docs if d["entity_type"] == "task"}
    if task_ids:
        for c in session.exec(select(Comment).where(Comment.deleted_at.is_(None))).all():
            if c.entity_type == "task" and c.entity_id in task_ids:
                docs.append(
                    {
                        "entity_type": "comment",
                        "entity_id": c.id,
                        "title": f"Comment on Task #{c.entity_id}",
                        "text": c.content,
                        "meta": {"task_id": c.entity_id},
                    }
                )

    return docs


def retrieve_project_context(
    session: Session,
    project_id: int,
    query: str,
    top_k: int = 5,
) -> list[dict[str, Any]]:
    """
    Lightweight 100% offline RAG retrieval using TF-IDF + cosine similarity over project entities.
    """
    docs = _build_project_corpus(session, project_id)
    q_tokens = _tokenize(query)
    if not docs or not q_tokens:
        return []

    doc_tokens = [_tokenize(d["text"]) for d in docs]
    df: Counter[str] = Counter()
    for toks in doc_tokens:
        for term in set(toks):
            df[term] += 1

    n_docs = len(docs)
    idf = {term: math.log((1 + n_docs) / (1 + count)) + 1.0 for term, count in df.items()}

    def vectorize(tokens: list[str]) -> dict[str, float]:
        tf = Counter(tokens)
        return {term: (count / max(1, len(tokens))) * idf.get(term, 1.0) for term, count in tf.items()}

    q_vec = vectorize(q_tokens)
    q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0

    scored: list[dict[str, Any]] = []
    for doc, toks in zip(docs, doc_tokens):
        if not toks:
            continue
        d_vec = vectorize(toks)
        dot = sum(val * d_vec.get(term, 0.0) for term, val in q_vec.items())
        if dot <= 0:
            continue
        d_norm = math.sqrt(sum(v * v for v in d_vec.values())) or 1.0
        sim = dot / (q_norm * d_norm)
        scored.append(
            {
                "entity_type": doc["entity_type"],
                "entity_id": doc["entity_id"],
                "title": doc["title"],
                "snippet": doc["text"][:220],
                "score": round(sim, 3),
                "meta": doc["meta"],
            }
        )

    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_k]
