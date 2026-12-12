"""STEP 9 - Hybrid retrieval over clauses stored in MySQL (semantic + keyword + clause-type hint)."""
import re
import numpy as np
import db
from config import TOP_K, DENSE_WEIGHT
from embeddings import embed_query, from_blob
from clause_chunker import types_in_text

_STOP = set(
    "the and for are was were this that with from have has had not but you your any all can may shall "
    "will what which who whom when where how does did into than then them their there these those under "
    "about between each such per its our out".split()
)


def _tokens(text: str):
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2 and w not in _STOP}


def retrieve(user_id: int, question: str, contract_ids=None, top_k: int = TOP_K):
    sql = (
        "SELECT cl.id, cl.clause_no, cl.section_title, cl.heading, cl.clause_type, cl.text, "
        "cl.page_no, cl.embedding, c.id AS contract_id, c.filename "
        "FROM clauses cl JOIN contracts c ON c.id = cl.contract_id WHERE c.user_id = %s"
    )
    params = [user_id]
    if contract_ids:
        sql += " AND c.id IN (" + ",".join(["%s"] * len(contract_ids)) + ")"
        params += [int(i) for i in contract_ids]

    rows = db.fetch_all(sql, tuple(params))
    if not rows:
        return []

    matrix = np.vstack([from_blob(r["embedding"]) for r in rows])
    dense = matrix @ embed_query(question)

    q_tokens = _tokens(question)
    hinted = set(types_in_text(question))
    results = []
    for r, d in zip(rows, dense):
        lex = len(q_tokens & _tokens(r["heading"] + " " + r["text"])) / max(len(q_tokens), 1)
        score = DENSE_WEIGHT * float(d) + (1 - DENSE_WEIGHT) * lex
        if r["clause_type"] in hinted:
            score += 0.05
        item = {k: v for k, v in r.items() if k != "embedding"}
        item["score"] = score
        results.append(item)

    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:top_k]
