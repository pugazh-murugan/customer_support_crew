"""RAG tool: semantic search over ./knowledge_base using FAISS + OpenAI embeddings.

How it works (4 simple steps):
    1. Read every .txt / .md / .pdf file in ./knowledge_base
    2. Split the text into small overlapping chunks
    3. Turn each chunk into an embedding (a list of numbers) with OpenAI
    4. Store the embeddings in a FAISS index and search it by similarity

The index is saved to ./faiss_db so we only pay for embeddings once.
It is rebuilt automatically when the knowledge base files change
(or when you set REBUILD_INDEX=1).
"""

import json
import os
from pathlib import Path

import faiss
import numpy as np
from crewai.tools import tool
from openai import OpenAI

# ----------------------------------------------------------------------------
# Settings
# ----------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
KB_DIR = BASE_DIR / "knowledge_base"
DB_DIR = BASE_DIR / "faiss_db"
INDEX_FILE = DB_DIR / "index.faiss"  # the FAISS vectors
CHUNKS_FILE = DB_DIR / "chunks.json"  # the text of each chunk + its source + fingerprint

# ~500 tokens = about 2000 characters, ~50 tokens = about 200 characters.
CHUNK_CHARS = 2000
OVERLAP_CHARS = 200
TOP_K = 4  # how many chunks to return per search
# Cosine similarity runs from 0 (unrelated) to 1 (identical).
# Chunks scoring below this are treated as "not relevant".
MIN_SCORE = float(os.getenv("RAG_MIN_SCORE", "0.25"))
EMBED_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")

# Loaded once, then reused by every search.
_index = None  # faiss.Index
_chunks = None  # list of {"text": ..., "source": ...}


class EmptyKnowledgeBaseError(RuntimeError):
    """Raised when there is nothing to index."""


# ----------------------------------------------------------------------------
# Step 1 - read documents
# ----------------------------------------------------------------------------
def _list_documents() -> list[Path]:
    if not KB_DIR.exists():
        return []
    return sorted(p for p in KB_DIR.rglob("*") if p.suffix.lower() in {".txt", ".md", ".pdf"})


def _read_file(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader

        pages = PdfReader(str(path)).pages
        return "\n".join(page.extract_text() or "" for page in pages)
    return path.read_text(encoding="utf-8", errors="ignore")


def _fingerprint(files: list[Path]) -> str:
    """A short text that changes whenever a document is added, removed or edited."""
    return "|".join(f"{f.name}:{f.stat().st_size}:{int(f.stat().st_mtime)}" for f in files)


# ----------------------------------------------------------------------------
# Step 2 - split into chunks
# ----------------------------------------------------------------------------
def _split_into_chunks(text: str) -> list[str]:
    text = text.strip()
    chunks = []
    start = 0
    while start < len(text):
        chunks.append(text[start : start + CHUNK_CHARS])
        start += CHUNK_CHARS - OVERLAP_CHARS  # step forward, keeping a small overlap
    return chunks


# ----------------------------------------------------------------------------
# Step 3 - embeddings
# ----------------------------------------------------------------------------
def _embed(texts: list[str]) -> np.ndarray:
    """Return a (len(texts), dimensions) float32 array of L2-normalised embeddings.

    Normalising means that "inner product" == "cosine similarity".
    """
    client = OpenAI()  # reads OPENAI_API_KEY from the environment
    vectors = []
    for start in range(0, len(texts), 100):  # send in batches to respect API limits
        response = client.embeddings.create(model=EMBED_MODEL, input=texts[start : start + 100])
        vectors.extend(item.embedding for item in response.data)

    matrix = np.array(vectors, dtype="float32")
    faiss.normalize_L2(matrix)
    return matrix


# ----------------------------------------------------------------------------
# Step 4 - build / load the FAISS index
# ----------------------------------------------------------------------------
def _build_index(files: list[Path]) -> None:
    """Embed all documents and save the FAISS index to disk."""
    chunks = []
    for file in files:
        for text in _split_into_chunks(_read_file(file)):
            if text.strip():
                chunks.append({"text": text, "source": file.name})

    if not chunks:
        raise EmptyKnowledgeBaseError("Knowledge base documents contain no text.")

    vectors = _embed([c["text"] for c in chunks])
    index = faiss.IndexFlatIP(vectors.shape[1])  # exact search, inner product
    index.add(vectors)

    DB_DIR.mkdir(exist_ok=True)
    faiss.write_index(index, str(INDEX_FILE))
    saved = {"fingerprint": _fingerprint(files), "chunks": chunks}
    CHUNKS_FILE.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
    print(f"[RAG] Indexed {len(chunks)} chunks from {len(files)} files.")


def _index_is_up_to_date(files: list[Path]) -> bool:
    if os.getenv("REBUILD_INDEX") == "1":
        return False
    if not (INDEX_FILE.exists() and CHUNKS_FILE.exists()):
        return False
    saved = json.loads(CHUNKS_FILE.read_text(encoding="utf-8"))
    return saved.get("fingerprint") == _fingerprint(files)


def _load_index() -> None:
    """Make sure `_index` and `_chunks` are ready (builds the index if needed)."""
    global _index, _chunks
    if _index is not None:
        return

    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY is not set.")

    files = _list_documents()
    if not files:
        raise EmptyKnowledgeBaseError(
            f"No .txt/.md/.pdf documents found in {KB_DIR}. Add some and retry."
        )

    if not _index_is_up_to_date(files):
        _build_index(files)

    _index = faiss.read_index(str(INDEX_FILE))
    _chunks = json.loads(CHUNKS_FILE.read_text(encoding="utf-8"))["chunks"]


def document_names() -> list[str]:
    """File names in the knowledge base (for display)."""
    return [p.name for p in _list_documents()]


def build_index() -> None:
    """Call at startup so configuration problems show up before the crew runs."""
    _load_index()


# ----------------------------------------------------------------------------
# The tool the agent can call
# ----------------------------------------------------------------------------
@tool("Knowledge Base Search")
def search_knowledge_base(query: str) -> str:
    """Search the company's support knowledge base (policies, FAQs, account help).
    Input: the customer's question as a plain string.
    Returns the most relevant passages with their source file names,
    or 'No relevant information found' if nothing matches."""
    try:
        _load_index()
        scores, positions = _index.search(_embed([query]), TOP_K)
    except Exception as e:  # keep the agent running; it can fall back to its own knowledge
        return (
            f"Knowledge base unavailable ({type(e).__name__}: {e}). No relevant information found."
        )

    results = []
    for score, position in zip(scores[0], positions[0]):
        # FAISS returns -1 when there are fewer chunks than TOP_K
        if position != -1 and score >= MIN_SCORE:
            chunk = _chunks[position]
            results.append(f"[Source: {chunk['source']}]\n{chunk['text']}")

    if not results:
        return "No relevant information found"
    return "\n\n".join(results)
