"""Assembles the crew."""

import os
from typing import NamedTuple

from crewai import Crew, Process

from agents import VERBOSE, build_agents, build_email_agent
from debug_log import log_error, log_query, log_step, log_task, setup_logging
from tasks import build_tasks


class CrewResult(NamedTuple):
    reply: str  # the approved reply (Answer 1 + Answer 2 + log status)
    email_draft: str | None  # "SUBJECT: ...\n\nbody" - only when an email was requested
    answer_1: str = ""  # knowledge base / own knowledge answer
    answer_2: str = ""  # web search answer
    steps: tuple[tuple[str, str], ...] = ()  # (agent role, output) for every task, in order


def build_crew(human_review: bool = False, with_email: bool = False) -> Crew:
    support, web, entry = build_agents()
    agents = [support, web, entry]
    email_agent = None
    if with_email:
        email_agent = build_email_agent()
        agents.append(email_agent)
    return Crew(
        agents=agents,
        tasks=build_tasks(support, web, entry, human_review=human_review, email_agent=email_agent),
        process=Process.sequential,
        verbose=VERBOSE,
        step_callback=log_step,  # Logging & debugging: every tool call / answer
        task_callback=log_task,  # Logging & debugging: every finished task
    )


def run_query(query: str, human_review: bool = False, with_email: bool = False) -> CrewResult:
    setup_logging(debug=os.getenv("DEBUG") == "1")
    log_query(query)
    try:
        output = build_crew(human_review, with_email).kickoff(inputs={"query": query})
    except Exception as e:
        log_error(query, e)
        raise
    tasks = output.tasks_output
    # Task order: answer 1, answer 2, review/deliver, log, [email draft]
    reply = tasks[3].raw
    email_draft = tasks[4].raw if with_email and len(tasks) > 4 else None
    steps = tuple((str(t.agent), t.raw) for t in tasks)
    return CrewResult(reply, email_draft, tasks[0].raw, tasks[1].raw, steps)
