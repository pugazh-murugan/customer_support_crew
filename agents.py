"""The three agents of the customer support crew."""

import os

from crewai import Agent

from tools import get_web_search_tool, log_support_interaction, search_knowledge_base

MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
VERBOSE = os.getenv("VERBOSE", "1") != "0"  # VERBOSE=0 hides the agent chatter in the console


def build_agents() -> tuple[Agent, Agent, Agent]:
    # Agent 1 - the RAG tool is attached here via `tools=[...]`.
    # CrewAI exposes the tool's name/docstring to the LLM, which decides when to call it.
    support_assistant = Agent(
        role="Customer Support Assistant",
        goal="Answer the customer's query accurately using the company knowledge base "
        "first, then your own knowledge to fill any gaps.",
        backstory="You are a friendly, experienced support representative. You always "
        "search the knowledge base before answering. If it has no relevant "
        "information you say so briefly and answer from general knowledge. "
        "You never browse the web.",
        tools=[search_knowledge_base],
        llm=MODEL,
        allow_delegation=False,
        verbose=VERBOSE,
    )

    web_assistant = Agent(
        role="Web Research Support Specialist",
        goal="Answer the customer's query using ONLY information found by searching the web.",
        backstory="You are a careful researcher. You search the web, base your answer "
        "strictly on the results and cite the source URLs. If the search fails or "
        "returns nothing useful, you say so honestly instead of guessing.",
        tools=[get_web_search_tool()],
        llm=MODEL,
        allow_delegation=False,
        verbose=VERBOSE,
    )

    entry_agent = Agent(
        role="Support Records & Delivery Agent",
        goal="Log the query and both answers to the support log file, then deliver both "
        "answers to the customer.",
        backstory="You are meticulous about record keeping. You never alter the content "
        "of the answers you are given; you log them verbatim and pass them on.",
        tools=[log_support_interaction],
        llm=MODEL,
        allow_delegation=False,
        verbose=VERBOSE,
    )
    return support_assistant, web_assistant, entry_agent


def build_email_agent() -> Agent:
    """Optional 4th agent: turns the approved reply into one customer-friendly email."""
    return Agent(
        role="Customer Email Writer",
        goal="Write one clear, polite email to the customer from the approved support reply.",
        backstory="You write short, warm, professional support emails. You only use facts "
        "from the approved reply, never invent order details or promises, and you "
        "sign off as 'Customer Support Team'.",
        llm=MODEL,
        allow_delegation=False,
        verbose=VERBOSE,
    )
