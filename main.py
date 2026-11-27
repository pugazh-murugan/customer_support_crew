"""CLI entry point: python main.py [--review] [--email]

--review  Human-in-the-Loop: approve or correct each reply before it is logged.
--email   After the reply, draft an email to the customer. Nothing is sent
          until you approve it (send / edit / cancel).
"""

import os
import sys

from dotenv import load_dotenv

load_dotenv()  # must run before importing modules that read env vars

if not os.getenv("OPENAI_API_KEY"):
    sys.exit("ERROR: OPENAI_API_KEY is missing. Copy .env.example to .env and fill it in.")

from crew import run_query  # noqa: E402
from debug_log import log_email  # noqa: E402
from tools.email_tool import (  # noqa: E402
    is_valid_address,
    parse_email_draft,
    send_support_email,
    suggest_address_fix,
)
from tools.rag_tool import EmptyKnowledgeBaseError, build_index  # noqa: E402


def ask(prompt: str) -> str | None:
    """input() that returns None when the user presses Ctrl+C / Ctrl+D."""
    try:
        return input(prompt).strip()
    except (EOFError, KeyboardInterrupt):
        return None


def read_new_body() -> str:
    """Read a replacement email body; the user ends it with a line containing only '.'"""
    print("Type the new email body. Finish with a single '.' on its own line:")
    lines = []
    while True:
        line = ask("")
        if line is None or line == ".":
            break
        lines.append(line)
    return "\n".join(lines).strip()


def approve_and_send_email(to_email: str, draft: str) -> None:
    """Human approval gate. The email is sent ONLY if the user types 's' (send)."""
    subject, body = parse_email_draft(draft)
    while True:
        print("\n" + "-" * 60)
        print(f"EMAIL DRAFT   To: {to_email}\nSubject: {subject}\n\n{body}")
        print("-" * 60)
        choice = (ask("[s]end / [e]dit body / [c]ancel > ") or "c").lower()

        if choice in {"s", "send"}:
            status = send_support_email(to_email, subject, body)
            print(f"\n[email] {status}\n")
            action = "FAILED" if status.startswith("FAILED") else "SENT"
            log_email("DRY-RUN" if status.startswith("DRY RUN") else action, to_email, status)
            return
        if choice in {"e", "edit"}:
            new_body = read_new_body()
            if new_body:
                body = new_body
            continue
        print("\n[email] Cancelled - nothing was sent.\n")
        log_email("CANCELLED", to_email, "approval refused")
        return


def main() -> None:
    try:
        build_index()  # build / load the RAG index up front
    except EmptyKnowledgeBaseError as e:
        sys.exit(f"ERROR: {e}")
    except Exception as e:
        sys.exit(f"ERROR: could not initialise the knowledge base: {e}")

    human_review = "--review" in sys.argv or os.getenv("HUMAN_REVIEW") == "1"
    email_mode = "--email" in sys.argv
    print(
        "\nCustomer Support Crew ready.\n"
        f"  Human review of replies : {'ON' if human_review else 'off (use --review)'}\n"
        f"  Email with approval     : {'ON' if email_mode else 'off (use --email)'}\n"
        "Type 'exit' to quit.\n"
    )
    while True:
        query = ask("Customer query> ")
        if query is None or query.lower() in {"exit", "quit"}:
            break
        if not query:
            continue

        to_email = ""
        if email_mode:
            to_email = ask("Customer email (Enter to skip)> ") or ""
            if to_email and not is_valid_address(to_email):
                print(f"[email] '{to_email}' is not a valid address - skipping email.")
                to_email = ""
            elif to_email and (fixed := suggest_address_fix(to_email)):
                answer = ask(f"Did you mean {fixed}? [Y/n]> ")
                if answer is not None and answer.lower() not in {"n", "no"}:
                    to_email = fixed

        try:
            result = run_query(query, human_review, with_email=bool(to_email))
        except Exception as e:  # e.g. network / API failures
            print(f"\n[!] The crew failed: {type(e).__name__}: {e}\n")
            continue

        print("\n" + "=" * 60 + "\n" + result.reply + "\n" + "=" * 60)
        if to_email and result.email_draft:
            approve_and_send_email(to_email, result.email_draft)
        print()
    print("Goodbye!")


if __name__ == "__main__":
    main()
