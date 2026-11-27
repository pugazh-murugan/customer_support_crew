"""Web search tool: Serper if SERPER_API_KEY is set, with an automatic free fallback.

If Serper is not configured, or it fails (bad/expired key, quota, network), the tool
falls back to ddgs (multi-engine metasearch) so the web agent still gets real results.
"""

import os

from crewai.tools import tool

# Tried in order. "auto" lets ddgs pick; the explicit engines cover cases where it finds nothing.
_DDGS_BACKENDS = ("auto", "bing", "google", "yahoo")


def _serper_search(query: str) -> list[dict]:
    import requests

    resp = requests.post(
        "https://google.serper.dev/search",
        headers={"X-API-KEY": os.environ["SERPER_API_KEY"], "Content-Type": "application/json"},
        json={"q": query, "num": 5},
        timeout=15,
    )
    resp.raise_for_status()
    return [
        {"title": r.get("title"), "href": r.get("link"), "body": r.get("snippet")}
        for r in resp.json().get("organic", [])[:5]
    ]


def _ddgs_search(query: str) -> list[dict]:
    try:
        from ddgs import DDGS
    except ImportError:  # older package name
        from duckduckgo_search import DDGS

    last_error: Exception | None = None
    for backend in _DDGS_BACKENDS:
        try:
            results = list(DDGS().text(query, max_results=5, backend=backend))
        except TypeError:  # old duckduckgo_search has no `backend` values like "bing"
            results = list(DDGS().text(query, max_results=5))
        except Exception as e:
            last_error = e
            continue
        if results:
            return results
    if last_error:
        raise last_error
    return []


@tool("Web Search")
def web_search(query: str) -> str:
    """Search the web for the query and return the top results (title, URL, snippet)."""
    results: list[dict] = []
    errors: list[str] = []

    if os.getenv("SERPER_API_KEY"):
        try:
            results = _serper_search(query)
        except Exception as e:
            errors.append(f"Serper: {type(e).__name__}: {e}")
    if not results:
        try:
            results = _ddgs_search(query)
        except Exception as e:
            errors.append(f"ddgs: {type(e).__name__}: {e}")

    if not results:
        detail = f" ({'; '.join(errors)})" if errors else ""
        return f"Web search failed or returned nothing{detail}. No web results available."
    return "\n\n".join(
        f"Title: {r.get('title')}\nURL: {r.get('href')}\nSnippet: {r.get('body')}" for r in results
    )


def get_web_search_tool():
    if not os.getenv("SERPER_API_KEY"):
        print("[Web] SERPER_API_KEY not set - using free ddgs search.")
    return web_search
