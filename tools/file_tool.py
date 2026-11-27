"""File tool: appends each support interaction to support_logs.txt."""

import re
import threading
import time
from datetime import datetime
from pathlib import Path

from crewai.tools import tool

LOG_FILE = Path(__file__).resolve().parent.parent / "support_logs.txt"

# The LLM sometimes asks for the same tool call several times at once, and CrewAI runs those
# calls in parallel threads. The lock + time window make sure each query is logged only once.
DUPLICATE_WINDOW_SECONDS = 60
_lock = threading.Lock()
_last_logged: dict[str, float] = {}  # query -> time it was last logged


@tool("Log Support Interaction")
def log_support_interaction(query: str, answer_1: str, answer_2: str) -> str:
    """Append the customer query, Answer 1 (knowledge base / own knowledge) and
    Answer 2 (web search) to support_logs.txt. All three arguments are required strings."""
    key = " ".join(query.lower().split())
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    entry = (
        f"===== [{stamp}] =====\n"
        f"QUERY: {query}\n"
        f"ANSWER 1 (Knowledge Base / Own Knowledge): {answer_1}\n"
        f"ANSWER 2 (Web Search): {answer_2}\n"
        f"========================\n\n"
    )

    with _lock:  # only one thread at a time can check and write
        if time.time() - _last_logged.get(key, 0) < DUPLICATE_WINDOW_SECONDS:
            return f"Logged successfully to {LOG_FILE.name}"  # already logged by a parallel call
        try:
            with LOG_FILE.open("a", encoding="utf-8") as f:
                f.write(entry)
        except OSError as e:
            return f"FAILED to write log: {e}"
        _last_logged[key] = time.time()
    return f"Logged successfully to {LOG_FILE.name}"


_ENTRY = re.compile(
    r"===== \[(?P<time>[^\]]+)\] =====\n"
    r"QUERY: (?P<query>.*?)\n"
    r"ANSWER 1 \([^)]*\): (?P<answer_1>.*?)\n"
    r"ANSWER 2 \([^)]*\): (?P<answer_2>.*?)\n"
    r"========================",
    re.DOTALL,
)


def read_log_entries(limit: int = 20) -> list[dict[str, str]]:
    """Return the newest log entries (newest first) as dicts: time, query, answer_1, answer_2."""
    if not LOG_FILE.exists():
        return []
    text = LOG_FILE.read_text(encoding="utf-8", errors="ignore")
    entries = [m.groupdict() for m in _ENTRY.finditer(text)]
    return entries[::-1][:limit]
