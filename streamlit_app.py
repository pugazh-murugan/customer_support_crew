"""Streamlit web app for the customer support crew.

Run with:  streamlit run streamlit_app.py
"""

import os

from dotenv import load_dotenv

os.environ.setdefault("VERBOSE", "0")  # keep the server console quiet; details go to logs/
load_dotenv()  # must run before importing modules that read env vars

import streamlit as st  # noqa: E402

st.set_page_config(
    page_title="Customer support crew",
    page_icon=":material/support_agent:",
    layout="wide",
)

from crew import run_query  # noqa: E402
from debug_log import LOG_FILE as DEBUG_LOG  # noqa: E402
from debug_log import log_email  # noqa: E402
from tools.email_tool import (  # noqa: E402
    DEFAULT_SUBJECT,
    is_dry_run,
    is_valid_address,
    parse_email_draft,
    send_support_email,
    suggest_address_fix,
)
from tools.file_tool import read_log_entries  # noqa: E402
from tools.rag_tool import EmptyKnowledgeBaseError, build_index, document_names  # noqa: E402

EXAMPLES = {
    ":material/undo: Returns and refunds": (
        "How long do I have to return an item and when will I get my money back?"
    ),
    ":material/lock_reset: Password reset": (
        "I forgot my password and the reset email never arrived."
    ),
    ":material/local_shipping: Express shipping": (
        "How much does express shipping cost and how many days does it take?"
    ),
    ":material/public: Not in the knowledge base": (
        "What is the capital gains tax rate on crypto in India?"
    ),
    ":material/merge: Both sources": (
        "Do you ship to Germany, and what are the customs rules for importing electronics there?"
    ),
}


# --- startup ---------------------------------------------------------------------------------
@st.cache_resource(show_spinner="Loading the knowledge base...")
def load_knowledge_base() -> list[str]:
    """Build / load the FAISS index once per server and return the document names."""
    build_index()
    return document_names()


if not os.getenv("OPENAI_API_KEY"):
    st.error(
        "OPENAI_API_KEY is missing. Copy `.env.example` to `.env`, add your key and restart.",
        title="Setup needed",
    )
    st.stop()

try:
    kb_files = load_knowledge_base()
except EmptyKnowledgeBaseError as e:
    st.error(str(e), title="Knowledge base is empty")
    st.stop()
except Exception as e:
    st.error(f"{type(e).__name__}: {e}", title="Could not start the knowledge base")
    st.stop()

st.session_state.setdefault("query", "")
st.session_state.setdefault("customer_email", "")
st.session_state.setdefault("result", None)
st.session_state.setdefault("email_outcome", None)
st.session_state.setdefault("email_error", "")


# --- callbacks -------------------------------------------------------------------------------
def use_example(text: str) -> None:
    st.session_state.query = text


def use_suggested_address(address: str) -> None:
    st.session_state.draft_to = address


def approve_email() -> None:
    """Runs only when the human presses 'Approve and send'."""
    to_email = st.session_state.draft_to.strip()
    subject = st.session_state.draft_subject.strip() or DEFAULT_SUBJECT
    status = send_support_email(to_email, subject, st.session_state.draft_body.strip())

    if status.startswith("FAILED"):
        st.session_state.email_error = status
        log_email("FAILED", to_email, status)
        return
    st.session_state.email_error = ""
    kind = "dry" if status.startswith("DRY RUN") else "sent"
    st.session_state.email_outcome = (kind, status)
    log_email("DRY-RUN" if kind == "dry" else "SENT", to_email, status)


def discard_email() -> None:
    st.session_state.email_error = ""
    st.session_state.email_outcome = ("cancelled", "Discarded - nothing was sent.")
    log_email("CANCELLED", st.session_state.draft_to, "approval refused")


# --- sidebar ---------------------------------------------------------------------------------
with st.sidebar:
    st.header("Try an example")
    for label, text in EXAMPLES.items():
        st.button(label, on_click=use_example, args=(text,), width="stretch")

    st.divider()
    st.subheader("Status")
    st.markdown(f":material/menu_book: Knowledge base: **{len(kb_files)} documents**")
    for name in kb_files:
        st.caption(f"• {name}")
    if is_dry_run():
        st.markdown(":material/mail: Email: **dry run** (saved to `outbox/`)")
    else:
        st.markdown(f":material/mail: Email: **live** via {os.getenv('SMTP_HOST')}")

# --- main page -------------------------------------------------------------------------------
st.title(":material/support_agent: Customer support crew")
st.caption(
    "Three AI agents answer every question two ways - from the company knowledge base and "
    "from the web - and log it. Any email to the customer is sent only after you approve it."
)

ask_tab, log_tab, debug_tab = st.tabs(
    [
        ":material/forum: Ask the crew",
        ":material/receipt_long: Support log",
        ":material/bug_report: Debug log",
    ]
)

with ask_tab:
    with st.form("ask_form"):
        st.text_area(
            "Customer question",
            key="query",
            height=110,
            placeholder="e.g. How long do I have to return an item?",
        )
        email_cols = st.columns([1, 2], vertical_alignment="bottom")
        want_email = email_cols[0].toggle(
            "Draft an email reply", key="want_email", help="You approve it before it is sent."
        )
        email_cols[1].text_input(
            "Customer email (needed for the email reply)",
            key="customer_email",
            placeholder="customer@example.com",
        )
        submitted = st.form_submit_button(
            "Ask the crew", type="primary", icon=":material/send:", width="content"
        )

    if submitted:
        query = st.session_state.query.strip()
        to_email = st.session_state.customer_email.strip() if want_email else ""
        if not query:
            st.warning("Type a customer question first.")
        elif want_email and not is_valid_address(to_email):
            st.error("Enter a valid customer email address, or turn off the email reply.")
        else:
            with st.status("The crew is working on it...", expanded=True) as run_status:
                st.write(":material/menu_book: Support assistant searches the knowledge base")
                st.write(":material/travel_explore: Web specialist searches the web")
                st.write(":material/edit_note: Records agent logs the reply")
                if to_email:
                    st.write(":material/mail: Email writer drafts a reply")
                st.caption("This usually takes 30 to 60 seconds.")
                try:
                    result = run_query(query, with_email=bool(to_email))
                except Exception as e:  # e.g. network / API failures
                    run_status.update(label="The crew failed", state="error")
                    st.error(f"{type(e).__name__}: {e}")
                    result = None
                else:
                    run_status.update(label="The crew is done", state="complete", expanded=False)

            if result:
                st.session_state.result = result
                st.session_state.result_query = query
                subject, body = parse_email_draft(result.email_draft or "")
                st.session_state.draft_to = to_email
                st.session_state.draft_subject = subject
                st.session_state.draft_body = body
                st.session_state.email_outcome = None
                st.session_state.email_error = ""

    result = st.session_state.result
    if result:
        st.subheader(f"“{st.session_state.result_query}”")
        left, right = st.columns(2)
        with left, st.container(border=True, height="stretch"):
            st.markdown("##### :material/menu_book: Answer 1 - knowledge base")
            st.caption("Company documents first, then the model's own knowledge")
            st.markdown(result.answer_1)
        with right, st.container(border=True, height="stretch"):
            st.markdown("##### :material/travel_explore: Answer 2 - web search")
            st.caption("Only from live search results, with sources")
            st.markdown(result.answer_2)

        log_line = result.reply.strip().splitlines()[-1] if result.reply.strip() else ""
        if log_line.startswith("Log status:"):
            st.caption(f":material/check_circle: {log_line}")

        with st.expander("How the crew got here"):
            for role, output in result.steps:
                st.markdown(f"**{role}**")
                st.text(output)

        # --- human approval for the email -------------------------------------------------
        if result.email_draft:
            st.divider()
            st.subheader(":material/mail: Email to the customer")
            outcome = st.session_state.email_outcome
            if outcome:
                kind, message = outcome
                if kind == "sent":
                    st.success(message, icon=":material/check_circle:")
                elif kind == "dry":
                    st.info(message, title="Dry run - nothing was sent")
                else:
                    st.warning(message)
            else:
                st.caption("Review and edit the draft. Nothing is sent until you approve it.")
                st.text_input("To", key="draft_to")
                suggestion = suggest_address_fix(st.session_state.draft_to)
                if suggestion:
                    st.warning(f"Did you mean **{suggestion}**?")
                    st.button(
                        f"Use {suggestion}",
                        on_click=use_suggested_address,
                        args=(suggestion,),
                        icon=":material/edit:",
                    )
                st.text_input("Subject", key="draft_subject")
                st.text_area("Message", key="draft_body", height=280)
                if st.session_state.email_error:
                    st.error(st.session_state.email_error, title="The email was not sent")
                with st.container(horizontal=True):
                    st.button(
                        "Approve and send",
                        type="primary",
                        icon=":material/send:",
                        on_click=approve_email,
                    )
                    st.button("Discard", icon=":material/delete:", on_click=discard_email)

with log_tab:
    st.caption("Every answered question is saved to `support_logs.txt` (newest first).")
    entries = read_log_entries(limit=20)
    if not entries:
        st.info("No questions logged yet. Ask the crew something first.")
    for entry in entries:
        with st.expander(f"{entry['time']} - {entry['query']}"):
            first, second = st.columns(2)
            first.markdown("**Answer 1 - knowledge base**")
            first.markdown(entry["answer_1"])
            second.markdown("**Answer 2 - web search**")
            second.markdown(entry["answer_2"])

with debug_tab:
    st.caption(
        "Technical trace in `logs/crew_debug.log`: tool calls, tasks, email decisions, errors."
    )
    if DEBUG_LOG.exists():
        lines = DEBUG_LOG.read_text(encoding="utf-8", errors="ignore").splitlines()
        st.code("\n".join(lines[-80:]), language=None, wrap_lines=True)
    else:
        st.info("No debug log yet. Ask the crew something first.")
    st.button("Refresh", icon=":material/refresh:")
