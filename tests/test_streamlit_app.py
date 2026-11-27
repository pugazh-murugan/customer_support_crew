"""Headless tests for the Streamlit app. The crew is faked, so no OpenAI calls are made and no
real email can be sent (emails are forced into dry-run mode and saved to a temp folder).

Run with:  python -m pytest tests -q
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from crew import CrewResult

APP = str(Path(__file__).resolve().parent.parent / "streamlit_app.py")
SUBMIT = "FormSubmitter:ask_form-Ask the crew"

FAKE_RESULT = CrewResult(
    reply="ANSWER 1 ...\n\nLog status: Logged successfully to support_logs.txt",
    email_draft="SUBJECT: About your gift card\n\nDear Customer,\n\nGift cards are non-refundable.",
    answer_1="Gift cards are non-refundable (knowledge base).",
    answer_2="Most retailers do not refund gift cards (web).",
    steps=(("Customer Support Assistant", "a1"), ("Web Research Support Specialist", "a2")),
)


@pytest.fixture
def app(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("EMAIL_MODE", "dry")  # never send a real email from a test
    monkeypatch.setattr("tools.email_tool.OUTBOX_DIR", tmp_path)

    def fake_run_query(query, human_review=False, with_email=False):
        # like the real run_query: an email draft exists only if an email was requested
        return FAKE_RESULT if with_email else FAKE_RESULT._replace(email_draft=None)

    monkeypatch.setattr("crew.run_query", fake_run_query)
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    return at


def button(at: AppTest, label: str):
    return next(b for b in at.button if b.label == label)


def ask(at: AppTest, query: str, email: str | None = None) -> AppTest:
    at.text_area(key="query").set_value(query)
    if email is not None:
        at.toggle(key="want_email").set_value(True)
        at.text_input(key="customer_email").set_value(email)
    return at.button(key=SUBMIT).click().run()


def test_page_loads_without_errors(app):
    assert not app.exception
    assert app.text_area(key="query").value == ""


def test_empty_question_shows_warning(app):
    ask(app, "   ")
    assert any("Type a customer question" in w.value for w in app.warning)


def test_invalid_email_address_is_rejected(app):
    ask(app, "Can I refund a gift card?", email="not-an-address")
    assert any("valid customer email" in e.value for e in app.error)
    assert not app.exception


def test_answers_are_shown_side_by_side(app):
    ask(app, "Can I refund a gift card?")
    markdown = " ".join(m.value for m in app.markdown)
    assert "non-refundable (knowledge base)" in markdown
    assert "do not refund gift cards (web)" in markdown
    assert not [t for t in app.text_input if t.key == "draft_to"]  # no email requested


def test_typo_in_address_is_flagged_and_can_be_fixed(app):
    ask(app, "Can I refund a gift card?", email="me@gmai.com")
    assert any("me@gmail.com" in w.value for w in app.warning)
    button(app, "Use me@gmail.com").click().run()
    assert app.text_input(key="draft_to").value == "me@gmail.com"


def test_approve_and_send_saves_edited_email_in_dry_run(app, tmp_path):
    ask(app, "Can I refund a gift card?", email="me@example.com")
    assert app.text_input(key="draft_subject").value == "About your gift card"
    assert not list(tmp_path.glob("*.eml"))  # nothing is sent before approval

    app.text_area(key="draft_body").set_value("My edited message.")
    button(app, "Approve and send").click().run()

    files = list(tmp_path.glob("*.eml"))
    assert len(files) == 1
    content = files[0].read_text()
    assert "To: me@example.com" in content and "My edited message." in content
    assert any("nothing was sent" in i.value or "Dry run" in (i.title or "") for i in app.info)
    assert not [b for b in app.button if b.label == "Approve and send"]  # can't send twice


def test_discard_sends_nothing(app, tmp_path):
    ask(app, "Can I refund a gift card?", email="me@example.com")
    button(app, "Discard").click().run()
    assert not list(tmp_path.glob("*.eml"))
    assert any("nothing was sent" in w.value for w in app.warning)
