"""STEP 12 - Gradio frontend (classic look). Run:  python app.py"""
import html
import os
import gradio as gr

import db
import auth
import rag_pipeline as rag
from clause_chunker import CLAUSE_TYPES
from config import APP_HOST, APP_PORT

# ======================= classic look =======================
CSS = """
.gradio-container {max-width: 1150px !important; margin: auto; background:#faf7f0; font-family: Georgia, 'Times New Roman', serif;}
.banner {background:#1f2a44; color:#f5efe0; padding:22px 28px; border-bottom:4px solid #b08d57; border-radius:4px; margin-bottom:14px;}
.banner h1 {margin:0; font-size:28px; letter-spacing:1px; color:#f5efe0;}
.banner p {margin:4px 0 0; font-style:italic; color:#d9c9a3;}
.src-card {background:#fffdf7; border:1px solid #d8cdb4; border-left:5px solid #b08d57; padding:10px 14px; margin:10px 0; border-radius:3px;}
.src-head {font-size:14px; color:#1f2a44;}
.src-num {background:#1f2a44; color:#fff; padding:1px 7px; border-radius:3px; margin-right:6px;}
.src-meta {float:right; font-size:12px; color:#7a6a45; font-style:italic;}
.src-body {margin-top:8px; font-size:14px; color:#333; white-space:pre-wrap; line-height:1.5;}
button.primary {letter-spacing:0.5px;}
"""

THEME = gr.themes.Base(
    primary_hue=gr.themes.colors.slate,
    secondary_hue=gr.themes.colors.amber,
    neutral_hue=gr.themes.colors.stone,
    font=[gr.themes.GoogleFont("Libre Baskerville"), "Georgia", "serif"],
).set(
    body_background_fill="#faf7f0",
    button_primary_background_fill="#1f2a44",
    button_primary_background_fill_hover="#2e3d63",
    button_primary_text_color="white",
)

BANNER = """
<div class="banner">
  <h1>⚖ Contract Intelligence Engine</h1>
  <p>Retrieval-augmented analysis of complex contracts - every answer cites its clause.</p>
</div>
"""

EXAMPLES = [
    "What is the notice period for termination?",
    "Who is liable if there is a data breach, and is there a cap?",
    "What are the payment terms and late fees?",
    "Which law governs this agreement and how are disputes resolved?",
    "Does the contract allow assignment to a third party?",
]
TYPE_CHOICES = ["all"] + sorted(CLAUSE_TYPES.keys()) + ["general"]


# ======================= helpers =======================
def _choices(user):
    return [(f"{c['filename']}  (#{c['id']})", c["id"]) for c in rag.list_contracts(user["id"])]


def _table(user):
    return [
        [c["id"], c["filename"], c["num_pages"], c["num_clauses"], str(c["uploaded_at"])[:16]]
        for c in rag.list_contracts(user["id"])
    ]


def _sources_html(sources):
    if not sources:
        return "<p><i>No sources.</i></p>"
    esc = html.escape
    cards = []
    for i, s in enumerate(sources, 1):
        heading = f" - {esc(s['heading'])}" if s["heading"] else ""
        pct = max(0, min(1, s["score"])) * 100
        cards.append(
            f"<div class='src-card'><div class='src-head'><span class='src-num'>{i}</span>"
            f"<b>{esc(s['filename'])}</b> · Clause {esc(str(s['clause_no']))}{heading}"
            f"<span class='src-meta'>Page {s['page_no']} · {esc(s['clause_type'])} · match {pct:.0f}%</span></div>"
            f"<div class='src-body'>{esc(s['text'])}</div></div>"
        )
    return "".join(cards)


# ======================= auth handlers =======================
def _enter_app(user):
    ch = _choices(user)
    return (
        user,
        gr.update(visible=False),
        gr.update(visible=True),
        "",
        f"### Welcome, **{user['username']}**",
        gr.update(choices=ch, value=[]),
        gr.update(choices=ch, value=None),
        _table(user),
        gr.update(choices=ch, value=None),
    )


def do_login(username, password):
    user, msg = auth.login_user(username, password)
    if not user:
        return (None, gr.update(), gr.update(), f"❌ {msg}", gr.update(),
                gr.update(), gr.update(), gr.update(), gr.update())
    return _enter_app(user)


def do_register(username, email, password, confirm):
    ok, msg = auth.register_user(username, email, password, confirm)
    return ("✅ " if ok else "❌ ") + msg


def do_logout():
    return None, gr.update(visible=True), gr.update(visible=False), "You have been logged out.", "", ""


# ======================= feature handlers =======================
def do_upload(files, user, progress=gr.Progress()):
    if not user:
        return "🔒 Please log in.", gr.update(), gr.update(), gr.update(), gr.update()
    if not files:
        return "Select at least one file.", gr.update(), gr.update(), gr.update(), gr.update()

    log = []
    for f in progress.tqdm(files, desc="Reading, chunking, embedding"):
        path = f if isinstance(f, str) else getattr(f, "name", str(f))
        name = os.path.basename(path)
        try:
            r = rag.ingest_contract(user["id"], path, name)
            log.append(f"✅ **{r['filename']}** - {r['pages']} pages, {r['clauses']} clauses indexed")
        except Exception as exc:
            log.append(f"❌ **{name}** - {exc}")

    ch = _choices(user)
    return ("\n\n".join(log), _table(user),
            gr.update(choices=ch), gr.update(choices=ch), gr.update(choices=ch))


def do_delete(contract_id, user):
    if not user or not contract_id:
        return "Select a contract first.", gr.update(), gr.update(), gr.update(), gr.update()
    ok = rag.delete_contract(user["id"], int(contract_id))
    ch = _choices(user)
    return ("🗑 Deleted." if ok else "Not found."), _table(user), \
        gr.update(choices=ch, value=[]), gr.update(choices=ch, value=None), gr.update(choices=ch, value=None)


def do_ask(question, contract_ids, user):
    if not user:
        return "🔒 Please log in.", ""
    if not question or not question.strip():
        return "Type a question first.", ""
    try:
        res = rag.ask(user["id"], question.strip(), contract_ids or None)
    except Exception as exc:
        return f"⚠ Error: {exc}", ""
    footer = f"\n\n---\n*⏱ {res['latency_ms']} ms · {len(res['sources'])} clauses retrieved*"
    return res["answer"] + footer, _sources_html(res["sources"])


def do_explore(contract_id, ctype, user):
    if not user or not contract_id:
        return [], [], "Select a contract."
    clauses = rag.list_clauses(user["id"], int(contract_id), None if ctype in (None, "all") else ctype)
    rows = [[c["clause_no"], c["heading"], c["clause_type"], c["page_no"],
             (c["text"][:120] + "…") if len(c["text"]) > 120 else c["text"]] for c in clauses]
    return rows, clauses, f"{len(clauses)} clause(s). Click a row to read it in full."


def show_clause(clauses, evt: gr.SelectData):
    idx = evt.index[0]
    if not clauses or idx >= len(clauses):
        return ""
    c = clauses[idx]
    return (f"#### Clause {c['clause_no']} - {c['heading']}\n"
            f"*Type: {c['clause_type']} · Page {c['page_no']}*\n\n{c['text']}")


def do_history(user):
    if not user:
        return []
    return [[str(h["created_at"])[:19], h["question"],
             h["answer"][:220] + ("…" if len(h["answer"]) > 220 else ""), h["latency_ms"]]
            for h in rag.get_history(user["id"])]


# ======================= UI =======================
with gr.Blocks(theme=THEME, css=CSS, title="Contract Intelligence Engine") as demo:
    user_state = gr.State(None)
    clauses_state = gr.State([])

    gr.HTML(BANNER)

    # ---------- login / register ----------
    with gr.Column(visible=True) as auth_col:
        with gr.Tabs():
            with gr.Tab("🔑 Login"):
                li_user = gr.Textbox(label="Username or email")
                li_pass = gr.Textbox(label="Password", type="password")
                li_btn = gr.Button("Login", variant="primary")
            with gr.Tab("📝 Register"):
                rg_user = gr.Textbox(label="Username")
                rg_mail = gr.Textbox(label="Email")
                rg_pass = gr.Textbox(label="Password", type="password",
                                     info="8+ chars, upper + lower case, digit. Stored only as a bcrypt hash.")
                rg_conf = gr.Textbox(label="Confirm password", type="password")
                rg_btn = gr.Button("Create account", variant="primary")
        auth_msg = gr.Markdown("")

    # ---------- main app ----------
    with gr.Column(visible=False) as main_col:
        with gr.Row():
            welcome = gr.Markdown("")
            logout_btn = gr.Button("Logout", size="sm", scale=0)

        with gr.Tabs():
            # ---- upload ----
            with gr.Tab("📄 Upload Contracts"):
                files = gr.File(label="PDF / DOCX / TXT", file_count="multiple",
                                file_types=[".pdf", ".docx", ".txt"], type="filepath")
                up_btn = gr.Button("Index contracts", variant="primary")
                up_status = gr.Markdown("")
                contracts_table = gr.Dataframe(
                    headers=["ID", "File", "Pages", "Clauses", "Uploaded"], interactive=False, wrap=True)
                with gr.Row():
                    del_contract = gr.Dropdown(label="Delete a contract", choices=[])
                    del_btn = gr.Button("Delete", size="sm")

            # ---- ask ----
            with gr.Tab("💬 Ask Questions"):
                ask_contracts = gr.Dropdown(label="Search in (empty = all my contracts)",
                                            multiselect=True, choices=[])
                question = gr.Textbox(label="Your question", lines=2,
                                      placeholder="e.g. What is the notice period for termination?")
                ask_btn = gr.Button("Ask", variant="primary")
                gr.Examples(examples=EXAMPLES, inputs=question, label="Try one of these")
                answer = gr.Markdown(label="Answer")
                gr.Markdown("#### 📚 Source clauses")
                sources = gr.HTML()

            # ---- explorer ----
            with gr.Tab("🔍 Clause Explorer"):
                with gr.Row():
                    exp_contract = gr.Dropdown(label="Contract", choices=[])
                    exp_type = gr.Dropdown(label="Clause type", choices=TYPE_CHOICES, value="all")
                    exp_btn = gr.Button("Show clauses", variant="primary", scale=0)
                exp_info = gr.Markdown("")
                exp_table = gr.Dataframe(
                    headers=["No.", "Heading", "Type", "Page", "Preview"], interactive=False, wrap=True)
                exp_detail = gr.Markdown("")

            # ---- history ----
            with gr.Tab("🕘 History"):
                hist_btn = gr.Button("Refresh history")
                hist_table = gr.Dataframe(
                    headers=["Time", "Question", "Answer (preview)", "ms"], interactive=False, wrap=True)

    # ---------- wiring ----------
    login_outputs = [user_state, auth_col, main_col, auth_msg, welcome,
                     ask_contracts, exp_contract, contracts_table, del_contract]
    li_btn.click(do_login, [li_user, li_pass], login_outputs)
    li_pass.submit(do_login, [li_user, li_pass], login_outputs)
    rg_btn.click(do_register, [rg_user, rg_mail, rg_pass, rg_conf], auth_msg)
    logout_btn.click(do_logout, None, [user_state, auth_col, main_col, auth_msg, li_pass, answer])

    list_outputs = [up_status, contracts_table, ask_contracts, exp_contract, del_contract]
    up_btn.click(do_upload, [files, user_state], list_outputs)
    del_btn.click(do_delete, [del_contract, user_state], list_outputs)

    ask_btn.click(do_ask, [question, ask_contracts, user_state], [answer, sources])
    question.submit(do_ask, [question, ask_contracts, user_state], [answer, sources])

    exp_btn.click(do_explore, [exp_contract, exp_type, user_state], [exp_table, clauses_state, exp_info])
    exp_table.select(show_clause, [clauses_state], exp_detail)

    hist_btn.click(do_history, [user_state], hist_table)


if __name__ == "__main__":
    db.ping()   # fail fast if MySQL is not reachable
    print("[OK] MySQL connected")
    demo.queue().launch(server_name=APP_HOST, server_port=APP_PORT)
