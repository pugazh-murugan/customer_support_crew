"""Tasks wiring the agents together. `{query}` is filled in by crew.kickoff(inputs=...)."""

from crewai import Agent, Task


def build_tasks(
    support_assistant: Agent,
    web_assistant: Agent,
    entry_agent: Agent,
    human_review: bool = False,
    email_agent: Agent | None = None,
):
    """Build the tasks (4, or 5 when an email_agent is given).

    human_review=True turns on Human-in-the-Loop: before anything is logged, the
    console shows the draft reply and waits. Press Enter to approve it, or type
    feedback and the agent rewrites the reply.
    """
    task_answer_direct = Task(
        description=(
            'A customer asked: "{query}"\n'
            "Use the Knowledge Base Search tool first. Combine what it returns with your own "
            "knowledge where needed. Do NOT use the web. Write a clear, polite, "
            "customer-friendly answer."
        ),
        expected_output="Answer 1: a concise, polite answer for the customer (plain text).",
        agent=support_assistant,
    )

    task_answer_web = Task(
        description=(
            'A customer asked: "{query}"\n'
            "Search the web for this query and write an answer based ONLY on the search "
            "results. List the source URLs you used at the end. If the search fails, say so."
        ),
        expected_output=(
            "Answer 2: a concise answer from web results, followed by a 'Sources:' list."
        ),
        agent=web_assistant,
    )

    # Human-in-the-Loop checkpoint: a person approves or corrects the reply first.
    task_review_and_deliver = Task(
        description=(
            'Original customer query: "{query}"\n'
            "You are given Answer 1 (knowledge base / own knowledge) and Answer 2 (web) from "
            "the previous tasks. Present both answers to the customer. Keep their facts "
            "unchanged, but if a human reviewer gives feedback, apply it (for example tone or "
            "wording). Always output the COMPLETE reply in the required format - never just "
            "an acknowledgement like 'Understood'. Do NOT call any tool in this task."
        ),
        expected_output=(
            "Exactly this format:\n"
            "ANSWER 1 (Knowledge Base / Own Knowledge):\n<answer 1>\n\n"
            "ANSWER 2 (Web Search):\n<answer 2>"
        ),
        agent=entry_agent,
        context=[task_answer_direct, task_answer_web],
        human_input=human_review,
    )

    # Runs after approval, so the log always contains the reply the customer actually got.
    task_log = Task(
        description=(
            'Original customer query: "{query}"\n'
            "The previous task produced the approved reply with an ANSWER 1 section and an "
            "ANSWER 2 section. 1) Call the Log Support Interaction tool once with the query, "
            "answer_1 and answer_2 copied exactly from those sections. 2) Return the approved "
            "reply followed by the log status."
        ),
        expected_output=(
            "Exactly this format:\n"
            "ANSWER 1 (Knowledge Base / Own Knowledge):\n<answer 1>\n\n"
            "ANSWER 2 (Web Search):\n<answer 2>\n\n"
            "Log status: <result from the logging tool>"
        ),
        agent=entry_agent,
        context=[task_review_and_deliver],
    )
    tasks = [task_answer_direct, task_answer_web, task_review_and_deliver, task_log]

    if email_agent is not None:
        # Only drafts the email. Sending needs a human "yes" in main.py (see email_tool.py).
        tasks.append(
            Task(
                description=(
                    'Original customer query: "{query}"\n'
                    "Write an email to the customer based ONLY on the approved reply from the "
                    "previous task. Merge Answer 1 and Answer 2 into one consistent message. "
                    "If they disagree, trust Answer 1 (company knowledge base) for company "
                    "policy and present web information only as general guidance. Be brief and "
                    "polite, add no promises or order details that are not in the reply, and "
                    "sign off as 'Customer Support Team'."
                ),
                expected_output=(
                    "Exactly this format:\n"
                    "SUBJECT: <short subject line>\n\n"
                    "<email body, starting with a greeting>"
                ),
                agent=email_agent,
                context=[task_review_and_deliver],
            )
        )
    return tasks
