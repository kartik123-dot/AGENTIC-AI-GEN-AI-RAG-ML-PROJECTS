"""STEP 11 - Orchestration: ingest contracts and answer questions. Every call is scoped to a user_id."""
import json
import os
import time
import db
from document_loader import load_document, file_sha256
from clause_chunker import chunk_pages
from embeddings import embed_texts, to_blob
from retriever import retrieve
from llm import generate_answer


# ---------------- ingestion ----------------
def ingest_contract(user_id: int, path: str, display_name: str = None):
    filename = display_name or os.path.basename(path)
    file_hash = file_sha256(path)

    if db.fetch_one("SELECT id FROM contracts WHERE user_id=%s AND file_hash=%s", (user_id, file_hash)):
        raise ValueError("This contract is already uploaded.")

    pages = load_document(path)
    clauses = chunk_pages(pages)
    if not clauses:
        raise ValueError("No clauses could be extracted from this document.")

    vectors = embed_texts([c.embed_text for c in clauses])

    with db.transaction() as cur:
        cur.execute(
            "INSERT INTO contracts (user_id, filename, file_hash, num_pages, num_clauses) VALUES (%s,%s,%s,%s,%s)",
            (user_id, filename, file_hash, len(pages), len(clauses)),
        )
        contract_id = cur.lastrowid
        cur.executemany(
            "INSERT INTO clauses (contract_id, clause_no, section_title, heading, clause_type, text, page_no, embedding) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
            [
                (contract_id, c.clause_no, c.section_title[:255], c.heading[:255], c.clause_type,
                 c.text, c.page_no, to_blob(v))
                for c, v in zip(clauses, vectors)
            ],
        )
    return {"contract_id": contract_id, "filename": filename, "pages": len(pages), "clauses": len(clauses)}


# ---------------- question answering ----------------
def ask(user_id: int, question: str, contract_ids=None):
    start = time.time()
    chunks = retrieve(user_id, question, contract_ids)
    answer = generate_answer(question, chunks)
    latency_ms = int((time.time() - start) * 1000)

    sources_log = [
        {"contract": c["filename"], "clause_no": c["clause_no"], "page": c["page_no"], "score": round(c["score"], 4)}
        for c in chunks
    ]
    db.execute(
        "INSERT INTO query_logs (user_id, question, answer, sources, latency_ms) VALUES (%s,%s,%s,%s,%s)",
        (user_id, question, answer, json.dumps(sources_log), latency_ms),
    )
    return {"answer": answer, "sources": chunks, "latency_ms": latency_ms}


# ---------------- contract management ----------------
def list_contracts(user_id: int):
    return db.fetch_all(
        "SELECT id, filename, num_pages, num_clauses, uploaded_at FROM contracts "
        "WHERE user_id=%s ORDER BY uploaded_at DESC",
        (user_id,),
    )


def delete_contract(user_id: int, contract_id: int) -> bool:
    row = db.fetch_one("SELECT id FROM contracts WHERE id=%s AND user_id=%s", (contract_id, user_id))
    if not row:
        return False
    db.execute("DELETE FROM contracts WHERE id=%s", (contract_id,))   # clauses removed by ON DELETE CASCADE
    return True


def list_clauses(user_id: int, contract_id: int, clause_type: str = None):
    sql = (
        "SELECT cl.clause_no, cl.section_title, cl.heading, cl.clause_type, cl.text, cl.page_no "
        "FROM clauses cl JOIN contracts c ON c.id = cl.contract_id "
        "WHERE c.id=%s AND c.user_id=%s"
    )
    params = [contract_id, user_id]
    if clause_type:
        sql += " AND cl.clause_type=%s"
        params.append(clause_type)
    return db.fetch_all(sql + " ORDER BY cl.id", tuple(params))


def get_history(user_id: int, limit: int = 50):
    return db.fetch_all(
        "SELECT question, answer, latency_ms, created_at FROM query_logs "
        "WHERE user_id=%s ORDER BY id DESC LIMIT %s",
        (user_id, limit),
    )
