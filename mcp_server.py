"""MCP server: exposes the support tools to any MCP client (Claude Desktop, Cursor, ...).

MCP (Model Context Protocol) is a standard way to share tools with AI apps.
Run it with:  python mcp_server.py        (talks over stdio)

Tools exposed:
    search_knowledge_base(query)  - FAISS search over ./knowledge_base
    web_search(query)             - Serper / DuckDuckGo web search
"""

from dotenv import load_dotenv

load_dotenv()  # must run before importing modules that read env vars

from mcp.server.fastmcp import FastMCP  # noqa: E402

from tools.rag_tool import search_knowledge_base as _kb_tool  # noqa: E402
from tools.web_tool import web_search as _web_tool  # noqa: E402

mcp = FastMCP("customer-support-tools")


@mcp.tool()
def search_knowledge_base(query: str) -> str:
    """Search the company's support knowledge base (refunds, shipping, account help)."""
    return _kb_tool.run(query=query)


@mcp.tool()
def web_search(query: str) -> str:
    """Search the web and return the top results with titles, URLs and snippets."""
    return _web_tool.run(query=query)


if __name__ == "__main__":
    mcp.run()  # stdio transport
