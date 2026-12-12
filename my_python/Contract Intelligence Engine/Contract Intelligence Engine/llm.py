"""STEP 10 - Grounded answer generation with numbered source citations."""
from config import ANTHROPIC_API_KEY, LLM_MODEL, LLM_MAX_TOKENS

SYSTEM_PROMPT = """You are a contract analysis assistant.
Answer ONLY from the numbered contract clauses provided.
- Cite every statement with its source number like [1] or [2][3].
- If the clauses do not contain the answer, say: "The provided contracts do not address this."
- Quote exact figures, dates, notice periods and party names precisely.
- Mention conflicts between clauses if you see them.
- Use clear, plain language. Keep it concise.
- End with one line: "This is not legal advice."
"""


def build_context(chunks) -> str:
    blocks = []
    for i, c in enumerate(chunks, 1):
        title = f" ({c['heading']})" if c["heading"] else ""
        blocks.append(
            f"[{i}] Contract: {c['filename']} | Clause {c['clause_no']}{title} | Page {c['page_no']}\n{c['text']}"
        )
    return "\n\n".join(blocks)


def _extractive_fallback(chunks, note: str) -> str:
    top = chunks[0]
    excerpt = top["text"][:700]
    return (
        f"{note}\n\n**Most relevant clause** - {top['filename']}, Clause {top['clause_no']}, "
        f"Page {top['page_no']} [1]:\n\n> {excerpt}"
    )


def generate_answer(question: str, chunks) -> str:
    if not chunks:
        return "No clauses found. Please upload a contract first."

    if not ANTHROPIC_API_KEY:
        return _extractive_fallback(chunks, "_LLM key not set - showing the best matching clause instead of a written answer._")

    try:
        import anthropic
        client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
        resp = client.messages.create(
            model=LLM_MODEL,
            max_tokens=LLM_MAX_TOKENS,
            system=SYSTEM_PROMPT,
            messages=[{
                "role": "user",
                "content": f"CLAUSES:\n{build_context(chunks)}\n\nQUESTION: {question}",
            }],
        )
        return "".join(b.text for b in resp.content if b.type == "text").strip()
    except Exception as exc:  # network, quota, bad key ...
        return _extractive_fallback(chunks, f"_LLM call failed ({type(exc).__name__}) - showing best matching clause._")
