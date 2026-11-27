"""Logging & debugging for the crew.

Everything the agents do is written to logs/crew_debug.log, so you can see exactly
which tool was called, with what input, and what each task produced - even when the
console output (VERBOSE=0) is switched off.
"""

import logging
from pathlib import Path

from crewai.events import (
    ToolUsageErrorEvent,
    ToolUsageFinishedEvent,
    ToolUsageStartedEvent,
    crewai_event_bus,
)

LOG_DIR = Path(__file__).resolve().parent / "logs"
LOG_FILE = LOG_DIR / "crew_debug.log"

logger = logging.getLogger("support_crew")


def setup_logging(debug: bool = False) -> None:
    """Send our log messages to logs/crew_debug.log (call once at startup)."""
    if logger.handlers:  # already set up
        return
    LOG_DIR.mkdir(exist_ok=True)
    handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.DEBUG if debug else logging.INFO)
    logger.propagate = False
    _listen_to_tool_events()


def _listen_to_tool_events() -> None:
    """CrewAI tells us about every tool call through its event bus - log them all."""

    @crewai_event_bus.on(ToolUsageStartedEvent)
    def _started(source, event):
        logger.info(
            "TOOL CALL  %s | %s | args: %s",
            event.agent_role,
            event.tool_name,
            _short(event.tool_args),
        )

    @crewai_event_bus.on(ToolUsageFinishedEvent)
    def _finished(source, event):
        logger.info("TOOL DONE  %s | %s", event.agent_role, event.tool_name)

    @crewai_event_bus.on(ToolUsageErrorEvent)
    def _failed(source, event):
        logger.error(
            "TOOL ERROR %s | %s | %s", event.agent_role, event.tool_name, _short(event.error)
        )


def _short(value, limit: int = 200) -> str:
    text = " ".join(str(value).split())
    return text if len(text) <= limit else text[:limit] + "..."


def log_step(step) -> None:
    """Called by CrewAI after every agent step (a tool call or a final answer)."""
    tool = getattr(step, "tool", None)
    if tool:  # the agent decided to call a tool
        logger.info("TOOL CALL  %s | input: %s", tool, _short(getattr(step, "tool_input", "")))
        logger.debug("THOUGHT    %s", _short(getattr(step, "thought", ""), 500))
    else:  # the agent finished with an answer
        logger.info("AGENT DONE | output: %s", _short(getattr(step, "output", step)))


def log_task(output) -> None:
    """Called by CrewAI when a whole task is finished."""
    agent = getattr(output, "agent", "?")
    logger.info("TASK DONE  %s | %s", agent, _short(getattr(output, "raw", output)))


def log_query(query: str) -> None:
    logger.info("=" * 60)
    logger.info("NEW QUERY  %s", query)


def log_error(query: str, error: Exception) -> None:
    logger.error("CREW FAILED for %r: %s: %s", query, type(error).__name__, error)


def log_email(action: str, to_email: str, detail: str) -> None:
    """Audit trail for the human-approved email step (address is masked)."""
    from tools.email_tool import mask_address

    logger.info("EMAIL %-9s to %s | %s", action, mask_address(to_email), _short(detail))
