# Contract Intelligence Engine - Project Plan & Flow

**Goal:** a RAG system that reads complex contracts, retrieves the right clauses, and answers questions **with the source clause, page and file cited**.
**Stack:** Python · MySQL (all data) · sentence-transformers · Claude API · bcrypt · Gradio (the only frontend).

---

## 1. System flow

```
                        ┌────────────────────────── Gradio UI (app.py) ──────────────────────────┐
                        │  Login / Register  →  Upload  →  Ask  →  Clause Explorer  →  History    │
                        └───────────┬──────────────────────────────┬──────────────────────────────┘
                                    │                              │
                         auth.py (bcrypt)                rag_pipeline.py (orchestrator)
                                    │                              │
                                    │        ┌─────────────────────┴───────────────────┐
                                    │   INGEST PATH                              QUERY PATH
                                    │   document_loader.py  (PDF/DOCX/TXT)       retriever.py
                                    │   clause_chunker.py   (clause split+tag)     ├─ embed question
                                    │   embeddings.py       (vectors)              ├─ cosine similarity (semantic)
                                    │        │                                     ├─ keyword overlap
                                    │        ▼                                     └─ clause-type boost
                                    │                                            llm.py → answer with [1][2] citations
                                    ▼                                                 │
                        ┌───────────────────────────  db.py  →  MySQL  ───────────────────────────┐
                        │ users · contracts · clauses(+embedding BLOB) · query_logs                │
                        └──────────────────────────────────────────────────────────────────────────┘
```

### Ingest path (upload)
1. User uploads PDF / DOCX / TXT in Gradio.
2. `document_loader` extracts text per page and computes a SHA-256 (duplicate protection).
3. `clause_chunker` splits on contract numbering (`1.`, `1.1`, `Section 5.2`), keeps section title, page and tags a clause type (termination, payment, liability ...). Long clauses are split with 1-sentence overlap.
4. `embeddings` converts each clause to a normalised vector.
5. `rag_pipeline` writes contract + clauses + vectors to MySQL in **one transaction**.

### Query path (ask)
1. Question → embedding.
2. `retriever` loads that user's clause vectors from MySQL and scores each:
   `score = 0.75 × semantic + 0.25 × keyword overlap (+0.05 if clause type matches question)`
3. Top-5 clauses go to `llm.py` with a strict prompt: *answer only from these clauses, cite [n], say so if not found*.
4. Answer, sources, and latency are saved in `query_logs` and shown in the UI.

### Auth flow
Register → validate → bcrypt hash (salted, cost 12) → store hash only → Login → verify → on 5 failures lock 10 min.

---

## 2. Build sequence (file order)

| # | File | Purpose |
|---|------|---------|
| 1 | `config.py` | all settings, env variables |
| 2 | `database/schema.sql` | tables: users, contracts, clauses, query_logs |
| 3 | `db.py` | MySQL connection pool, query helpers, transactions |
| 4 | `init_db.py` | creates database + tables (run once) |
| 5 | `auth.py` | register / login, bcrypt hashing, lockout |
| 6 | `document_loader.py` | PDF/DOCX/TXT → pages |
| 7 | `clause_chunker.py` | clause-aware chunking + clause-type tagging |
| 8 | `embeddings.py` | sentence-transformer vectors |
| 9 | `retriever.py` | hybrid retrieval from MySQL |
| 10 | `llm.py` | grounded answer + citations |
| 11 | `rag_pipeline.py` | ingest / ask / manage contracts |
| 12 | `app.py` | Gradio frontend (classic look) |

---

## 3. Database design

- **users** - id, username, email, `password_hash`, failed_attempts, locked_until, last_login
- **contracts** - id, user_id → users, filename, file_hash, num_pages, num_clauses
- **clauses** - id, contract_id → contracts, clause_no, section_title, heading, clause_type, text, page_no, `embedding LONGBLOB`
- **query_logs** - id, user_id → users, question, answer, sources JSON, latency_ms

All foreign keys use `ON DELETE CASCADE`. Every query is filtered by `user_id`, so users never see each other's contracts.

---

## 4. How to run

```bash
python -m venv venv && source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                  # fill MySQL password (+ ANTHROPIC_API_KEY)
python init_db.py                                     # creates DB + tables
python app.py                                         # open http://127.0.0.1:7860
```

## 5. Live presentation script (≈5 min)
1. **Register** a user → show the `users` table in MySQL Workbench: `password_hash` starts with `$2b$12$`.
2. **Login**, **upload** `sample_data/sample_contract.txt` → shows "20 clauses indexed".
3. **Clause Explorer** → filter *termination* → click a row to read the full clause.
4. **Ask** (use the example chips):
   - "What is the notice period for termination?" → 60 days / 30-day cure, cites 4.1 and 4.2
   - "Is there a liability cap?" → cap = 12 months of fees, exception in 6.3
   - "Can I sue in a US court?" → "The provided contracts do not address this" (no hallucination)
5. **History** tab + `query_logs` table → audit trail.

## 6. Security notes
- Passwords are **hashed** (one-way bcrypt), not reversibly encrypted - this is the correct practice; the original password cannot be recovered even from the DB.
- All SQL uses parameter placeholders (no SQL injection).
- Generic "invalid username or password" message + timing equalisation + account lockout.
- Per-user data isolation on every query. Upload limited to 20 MB and 3 file types.
- Keep `.env` out of git.

## 7. Known limits & next steps
- Vectors are compared in NumPy after loading from MySQL - fine up to tens of thousands of clauses; beyond that add FAISS/pgvector or MySQL 9 VECTOR type.
- Scanned PDFs need OCR (e.g. `ocrmypdf`) before upload.
- Next: cross-encoder re-ranker, clause comparison between two contracts, risk-flagging, DOCX/PDF export of answers, email verification.
