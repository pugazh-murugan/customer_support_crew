# Customer Support Crew (CrewAI)

A multi-agent customer support assistant built with [CrewAI](https://www.crewai.com/).
For every customer question, **three agents** (plus an optional fourth, the email writer) work one after another:

1. one answers from the **company knowledge base** (RAG with a FAISS vector database),
2. one answers from a **live web search** (with source links),
3. one **shows both answers to a human for approval**, then **logs** them to a file,
4. *(optional)* an email writer drafts a reply email that is **only sent after a human approves it**.

```
Customer query
      │
      ▼
┌───────────────────┐   ┌───────────────────┐   ┌─────────────────────────┐   ┌──────────────┐
│ 1. Support        │ → │ 2. Web Research   │ → │ 3. Records & Delivery   │ → │ 4. Log       │
│    Assistant      │   │    Specialist     │   │    (human review)       │   │    (file)    │
│ FAISS knowledge   │   │ Serper/DuckDuckGo │   │ approve or give         │   │ support_     │
│ base → Answer 1   │   │ search → Answer 2 │   │ feedback                │   │ logs.txt     │
└───────────────────┘   └───────────────────┘   └─────────────────────────┘   └──────┬───────┘
                                                                                      ▼
                                          (--email)  5. Email Writer drafts → YOU approve → send
```

## Table of contents
1. [Features](#1-features)
2. [Project structure](#2-project-structure)
3. [Prerequisites](#3-prerequisites)
4. [Setup, step by step](#4-setup-step-by-step)
5. [Run the app](#5-run-the-app)
6. [Sample queries to try](#6-sample-queries-to-try)
7. [How each feature works](#7-how-each-feature-works)
8. [Configuration reference](#8-configuration-reference)
9. [Use your own knowledge base](#9-use-your-own-knowledge-base)
10. [Troubleshooting](#10-troubleshooting)

---

## 1. Features

| Feature | What it does |
|---|---|
| **Vector database (FAISS)** | Knowledge-base files are split into chunks, embedded with OpenAI, and searched by similarity. |
| **Multi-agent crew** | Three agents with different roles and tools run in sequence, plus an optional email-writer agent. |
| **Web research assistant** | Answers from live search results and lists its sources. Uses Serper if you have a key, otherwise free DuckDuckGo. |
| **Human in the Loop** | With `--review`, a person approves or corrects the reply before it is delivered and logged. |
| **Email with human approval** | With `--email`, the crew drafts an email to the customer. You choose **send / edit / cancel**; nothing is sent without your explicit "send". |
| **Logging & debugging** | Every query, tool call, task and error is written to `logs/crew_debug.log`. |
| **Web app (Streamlit)** | `streamlit run streamlit_app.py` gives a browser UI: ask a question, see both answers side by side, approve the email with buttons, browse the support and debug logs. |
| **Docker** | `docker compose up --build` runs the web app in a container, with the index and logs kept on a volume. |
| **MCP server** | Exposes the knowledge-base search and web search as tools for Claude Desktop, Cursor, etc. |
| **Error handling** | Missing API key, empty knowledge base, failed web search and API errors are all handled without crashing. |

## 2. Project structure

```
customer_support_crew/
├── streamlit_app.py     # Web UI (streamlit run streamlit_app.py)
├── main.py              # CLI entry point (the chat loop)
├── crew.py              # Assembles the crew and runs a query
├── agents.py            # The 3 agents + the optional email writer (role, goal, backstory, tools)
├── tasks.py             # The 4 tasks (5 with --email) and how they pass data to each other
├── debug_log.py         # Logging & debugging (logs/crew_debug.log)
├── mcp_server.py        # MCP server exposing the tools
├── tools/
│   ├── rag_tool.py      # Knowledge Base Search (FAISS + OpenAI embeddings)
│   ├── web_tool.py      # Web Search (Serper, with DuckDuckGo fallback)
│   ├── file_tool.py     # Log Support Interaction (writes support_logs.txt)
│   └── email_tool.py    # Sends the email (only called after human approval)
├── knowledge_base/      # Your documents (.txt / .md / .pdf)
├── tests/               # Automated tests for the web app (pytest)
├── .streamlit/config.toml  # Streamlit settings (usage stats off)
├── requirements.txt     # Python dependencies (what the app needs)
├── requirements-dev.txt # + pytest, for running the tests
├── Dockerfile           # Container image for the web app
├── docker-compose.yml   # One-command run with a persistent data volume
├── .dockerignore        # Keeps .env and local data out of the image
├── paths.py             # Where runtime files go (DATA_DIR)
├── .env.example         # Template for your settings
│
│  Created when you run the app (git-ignored):
├── .env                 # Your real settings and API keys
├── faiss_db/            # Saved FAISS index
├── outbox/              # Emails saved instead of sent (dry-run mode)
├── support_logs.txt     # Customer queries and the answers they received
└── logs/crew_debug.log  # Debug log
```

## 3. Prerequisites
- **Python 3.10 or newer** (tested on 3.12)
- An **OpenAI API key** – <https://platform.openai.com/api-keys>
- *(Optional)* a **Serper API key** for Google search results – <https://serper.dev>. Without one, free DuckDuckGo search is used.

## 4. Setup, step by step

**Step 1 – Open a terminal in the project folder**
```bash
cd customer_support_crew
```

**Step 2 – Create a virtual environment**
```bash
python -m venv .venv
```

**Step 3 – Activate it**
```bash
# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# Windows (Git Bash)
source .venv/Scripts/activate
# macOS / Linux
source .venv/bin/activate
```

**Step 4 – Install the dependencies**
```bash
pip install -r requirements.txt
```

**Step 5 – Create your `.env` file from the template**
```bash
# Windows (PowerShell)
copy .env.example .env
# macOS / Linux / Git Bash
cp .env.example .env
```

**Step 6 – Add your OpenAI key**
Open `.env` and replace the placeholder (no quotes, no spaces around `=`):
```
OPENAI_API_KEY=sk-your-real-key
```
`SERPER_API_KEY` can stay empty. Never commit `.env` – it is already in `.gitignore`.

**Step 7 – Check the knowledge base**
The `knowledge_base/` folder already contains three sample files (refund policy, shipping FAQ, account help) for a fictional store called "Acme Store".

## 5. Run the app

**Normal mode**
```bash
python main.py
```

**With human review (Human in the Loop)**
```bash
python main.py --review
```

**With email + human approval**
```bash
python main.py --email            # or: python main.py --review --email
```
You will be asked for the customer's email address after each question (press Enter to skip).

What happens, step by step:
1. **Startup** – the FAISS index is built from `knowledge_base/` (first run only; later runs load it from `faiss_db/`).
2. **Prompt** – type a customer question at `Customer query>`.
3. **Crew runs** – Answer 1 (knowledge base) → Answer 2 (web) → delivery → logging.
4. **Review (only with `--review`)** – the draft reply is shown. Press **Enter** to approve, or type feedback such as *"make it shorter"* and the agent rewrites it. You can give several rounds of feedback.
5. **Result** – both answers are printed, with `Log status: Logged successfully`.
6. **Email (only with `--email`)** – the Email Writer drafts a message. Choose **`s`** to send, **`e`** to replace the body (type it, finish with a line containing only `.`), or **`c`** to cancel. Anything other than `s`/`e` cancels.
7. Type `exit` to quit.

**Web app (Streamlit)**
```bash
streamlit run streamlit_app.py
```
Open <http://localhost:8501> if the browser does not open by itself. See [7.9](#79-streamlit-web-app-streamlit_apppy) for how to use it.

Run quietly (no agent chatter in the console – everything is still in `logs/crew_debug.log`):
```bash
# Windows (PowerShell)
$env:VERBOSE="0"; python main.py
# macOS / Linux / Git Bash
VERBOSE=0 python main.py
```

## 6. Sample queries to try

| # | Query | What it shows |
|---|---|---|
| 1 | How long do I have to return an item and when will I get my money back? | Knowledge base: 30 days, refund in 5–7 business days |
| 2 | I forgot my password and the reset email never arrived. | Knowledge base: reset link valid 30 min, check spam |
| 3 | My account got locked after I typed the wrong password. How long until I can log in again? | Knowledge base: 15-minute lock |
| 4 | How much does express shipping cost and how many days does it take? | Knowledge base: $12.99, 2–3 business days |
| 5 | I received a damaged item. Who pays for return shipping? | Knowledge base: free for damaged items |
| 6 | Can I get a refund on a gift card? | Knowledge base: non-refundable |
| 7 | What is the capital gains tax rate on crypto in India? | **Not** in the knowledge base → Answer 1 from the model, Answer 2 from the web with sources |
| 8 | Do you ship to Germany, and what are the customs rules for importing electronics there? | Both sources combined |

**Suggested demo:** run queries 1, 7 and 8 with `python main.py --review`.

## 7. How each feature works

### 7.1 Vector database – FAISS (`tools/rag_tool.py`)
1. Read every `.txt`, `.md`, `.pdf` file in `knowledge_base/`.
2. Split into chunks of ~2000 characters (≈500 tokens) with 200 characters (≈50 tokens) overlap.
3. Embed each chunk with OpenAI (`text-embedding-3-small`) and normalise the vectors.
4. Store them in a FAISS `IndexFlatIP` index (inner product on normalised vectors = cosine similarity), saved in `faiss_db/`.
5. On each question, embed the question, fetch the top 4 chunks, and keep those with similarity ≥ `RAG_MIN_SCORE` (0.25). If none qualify the tool returns `No relevant information found`, and the agent answers from its own knowledge.

The index rebuilds automatically when you add, remove or edit a knowledge-base file.

### 7.2 The agents (`agents.py`)
| Agent | Tool | Job |
|---|---|---|
| Customer Support Assistant | `Knowledge Base Search` | Answer 1 – knowledge base first, then its own knowledge. Never browses the web. |
| Web Research Support Specialist | `Web Search` | Answer 2 – only from web results, cites source URLs, admits when search fails. |
| Support Records & Delivery Agent | `Log Support Interaction` | Presents both answers, then logs them. |
| Customer Email Writer *(only with `--email`)* | none | Writes one short email from the approved reply. It cannot send anything. |

### 7.3 The tasks (`tasks.py`)
1. `task_answer_direct` – Support Assistant writes Answer 1.
2. `task_answer_web` – Web Specialist writes Answer 2.
3. `task_review_and_deliver` – Delivery agent combines both answers. **Human checkpoint** (`human_input=True` when `--review` is on).
4. `task_log` – writes the *approved* reply to `support_logs.txt`.
5. *Email draft task (only with `--email`)* – the Email Writer turns the approved reply into `SUBJECT:` + body. Sending is handled by `main.py`, not by a task.

Tasks run in sequence (`Process.sequential`); `context=[...]` passes earlier outputs to later tasks.

### 7.4 Web search (`tools/web_tool.py`)
Serper is used if `SERPER_API_KEY` is set. If Serper is missing, returns an error (bad key, no credits) or no results, the tool automatically falls back to `ddgs` (DuckDuckGo / Bing / Google / Yahoo). If everything fails, the tool returns a clear message and the agent tells the customer instead of guessing.

### 7.5 Human in the Loop
Enable with `--review` or `HUMAN_REVIEW=1`. Logging happens in a *separate task after* the review, so `support_logs.txt` always contains exactly what the customer received.

### 7.6 Email with human approval (`--email`)
1. After the question you enter the customer's address. Invalid ones are skipped, and common typos are caught (`gmai.com` → `Did you mean ...@gmail.com? [Y/n]`).
2. The **Customer Email Writer** agent (no tools) turns the approved reply into one short, polite email with a subject line.
3. The draft is shown and **you decide**: `s` send, `e` edit, `c` cancel (the default).
4. Only on `s` does `tools/email_tool.py` send it.

**Why the approval is safe:** the send function is *not* an agent tool, and it is called from `main.py` only after you type `s`. The AI can draft an email but has no way to send one.

**Dry run:** if `SMTP_HOST` is empty, or `EMAIL_MODE=dry` is set, nothing is sent. The email is saved to `outbox/*.eml` (open it with any mail app). This is ideal for demos.

**Sending for real** – add SMTP settings to `.env`, for example Gmail (create an [App Password](https://myaccount.google.com/apppasswords); your normal password will not work):
```
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=you@gmail.com
SMTP_PASSWORD=your-16-char-app-password
EMAIL_FROM=you@gmail.com
```
**Security:** `.env` is git-ignored, so your App Password is never committed. Never paste it into chats or screenshots; if it leaks, revoke it on the App Passwords page and create a new one. Port 587 uses STARTTLS and port 465 uses SSL. The sender refuses to transmit your password over an unencrypted connection. Every approve/cancel decision is recorded in `logs/crew_debug.log` with the address masked (`j***@example.com`).

### 7.7 Logging & debugging (`debug_log.py`)
| File | Contains |
|---|---|
| `support_logs.txt` | Each query with Answer 1 and Answer 2 (the business record). |
| `logs/crew_debug.log` | Technical trace: new query, every tool call with arguments, finished tasks, errors. |

Example of `logs/crew_debug.log`:
```
INFO    NEW QUERY  Do you ship to Germany, ...?
INFO    TOOL CALL  Customer Support Assistant | knowledge_base_search | args: {'query': 'Do you ship to Germany?'}
INFO    TOOL DONE  Customer Support Assistant | knowledge_base_search
INFO    TOOL CALL  Web Research Support Specialist | web_search | args: {...}
INFO    TASK DONE  Support Records & Delivery Agent | ANSWER 1 ...
INFO    EMAIL SENT      to c***@example.com | Email sent to customer@example.com
```
Email lines are `SENT`, `DRY-RUN`, `CANCELLED` or `FAILED`, and the address is always masked.
Set `DEBUG=1` to also record the agents' reasoning. The logger tool ignores a repeated call for the same query within 60 seconds, because the model sometimes fires the same tool call twice at once.

### 7.8 MCP server (`mcp_server.py`)
MCP (Model Context Protocol) is a standard way to share tools with AI apps. Start it with:
```bash
python mcp_server.py
```
It exposes two tools: `search_knowledge_base(query)` and `web_search(query)`. Logging and email are deliberately **not** exposed, so an MCP client can read but cannot write or send anything.

Connect it to Claude Desktop or Cursor by adding this to their MCP config (use your real paths):
```json
{
  "mcpServers": {
    "customer-support": {
      "command": "C:/path/to/customer_support_crew/.venv/Scripts/python.exe",
      "args": ["C:/path/to/customer_support_crew/mcp_server.py"],
      "env": { "OPENAI_API_KEY": "sk-..." }
    }
  }
}
```

### 7.9 Streamlit web app (`streamlit_app.py`)
A browser version of the same crew. It uses the same agents, tools, logs and email rules as the command line.

**How to use it**
1. Start it: `streamlit run streamlit_app.py` (it opens <http://localhost:8501>).
2. Type a question, or click an example in the sidebar.
3. *(Optional)* turn on **Draft an email reply** and enter the customer's address.
4. Press **Ask the crew** and wait 30–60 seconds while the status box shows the agents working.
5. Read **Answer 1** (knowledge base) next to **Answer 2** (web search). Open *How the crew got here* to see each agent's output.
6. If you asked for an email, an approval panel appears. You can edit the address, subject and message. Nothing is sent until you press **Approve and send**; **Discard** cancels it. The address typo check (`gmai.com`) works here too.

**Tabs:** *Ask the crew*, *Support log* (every logged question, newest first) and *Debug log* (the last 80 lines of `logs/crew_debug.log`).

**Sidebar:** example questions, the knowledge-base documents, and whether email is **live** or a **dry run**.

**Differences from the command line**
- The web app has no `--review` pause for the reply itself, because that pause needs a terminal. The human approval in the web app is the email step.
- It starts quietly (`VERBOSE=0`); the full trace is in the *Debug log* tab.
- The knowledge base is loaded once when the server starts. Restart the app after changing documents.

**Look and feel.** The colours live in `.streamlit/config.toml`: a calm blue brand, a soft tinted page background, a navy sidebar in light mode, and a matching dark mode that users can pick in the app's Settings menu. To rebrand, change `primaryColor` and `backgroundColor` under `[theme.light]` and `[theme.dark]`. No external fonts are loaded, so nothing is fetched from third-party servers. All text colours meet the WCAG AA contrast ratio (4.5:1). A background *image* was deliberately not used: Streamlit has no native support for one, it needs custom CSS, and it makes text harder to read.

**Run the automated tests** (the crew is faked, so no OpenAI calls are made and no email can be sent):
```bash
pip install -r requirements-dev.txt
python -m pytest tests -q
```

### 7.10 Docker
The image runs the Streamlit web app as a non-root user. **Secrets are never copied into the image**: `.dockerignore` excludes `.env`, and you pass the values when you start the container.

**Easiest: Docker Compose** (reads your local `.env`):
```bash
docker compose up --build
```
Open <http://localhost:8501>. Stop it with `Ctrl+C` (or `docker compose down`).

**Plain Docker:**
```bash
docker build -t customer-support-crew .
docker run -p 8501:8501 --env-file .env -v support_data:/data customer-support-crew
```

**Run the command-line version in the container** (interactive):
```bash
docker compose run --rm web python main.py --email
```

**Where data is kept:** inside the container, the FAISS index, `support_logs.txt`, `logs/` and `outbox/` are written to `/data` (set by `DATA_DIR`), which is a Docker volume named `support_data`, so they survive restarts and image updates. To see them: `docker compose run --rm web ls /data`. To start fresh, run `docker compose down -v` (this deletes the volume).

**Good to know**
- Changing `knowledge_base/` needs a rebuild (`docker compose up --build`), because the documents are copied into the image. The index then rebuilds itself on first start.
- Run-data upload to third-party services (CrewAI tracing) is switched off in the image (`CREWAI_TRACING_ENABLED=false`).
- A health check calls Streamlit's `/_stcore/health`; `docker ps` shows `healthy` once the app is up.
- To deploy, push the image to your registry and set the same variables from `.env` as secrets on your host. See 7.11 for the production checklist.

### 7.11 Deploying the web app to production
Checklist before you put it on a public URL:
1. **Add a login first.** The app has no sign-in. Anyone who has the URL can run the crew (this spends your OpenAI and Serper credits) and can approve emails sent from *your* mail account. Restrict access with Streamlit's `st.login` (OpenID Connect), or put the app behind your company's SSO or a private network.
2. **Never upload `.env`.** It is git-ignored on purpose. On your host, set the same values as environment variables or secrets (`OPENAI_API_KEY`, `SMTP_*`, and so on). On Streamlit Community Cloud, top-level secrets are also available as environment variables.
3. **Start in dry run** (leave `SMTP_HOST` empty, or set `EMAIL_MODE=dry`) until you have tested the deployed app, then switch to live email.
4. **Plan for storage.** `faiss_db/`, `support_logs.txt`, `logs/` and `outbox/` are local files. Many hosts reset the disk on every restart, so use a persistent volume, or move the logs to a database if you need to keep them.
5. **The first start is slower.** The server builds the FAISS index (OpenAI embedding calls) once, then reuses it.
6. **Use a new App Password** for production, and revoke any password that was ever pasted into a chat or screenshot.

## 8. Configuration reference
Set in `.env` (or as environment variables):

| Variable | Default | Meaning |
|---|---|---|
| `OPENAI_API_KEY` | – (**required**) | Your OpenAI key |
| `SERPER_API_KEY` | empty | Optional. Empty → free DuckDuckGo search |
| `OPENAI_MODEL` | `gpt-4o-mini` | Model used by the agents |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | Model used for embeddings |
| `HUMAN_REVIEW` | `0` | `1` = same as `--review` |
| `SMTP_HOST` | empty | Mail server. Empty → dry run (emails saved to `outbox/`) |
| `SMTP_PORT` | `587` | `587` (STARTTLS) or `465` (SSL) |
| `SMTP_USER` / `SMTP_PASSWORD` | empty | Mail login (Gmail: use an App Password) |
| `EMAIL_FROM` | `SMTP_USER` | Sender address |
| `EMAIL_MODE` | empty | `dry` = never send, always save to `outbox/`. Leave it out to send for real (when `SMTP_HOST` is set) |
| `VERBOSE` | `1` | `0` = hide agent output in the console |
| `DEBUG` | `0` | `1` = also log agent reasoning to the debug log |
| `DATA_DIR` | the project folder | Where the FAISS index, logs and outbox are written (Docker sets `/data`) |
| `RAG_MIN_SCORE` | `0.25` | Minimum similarity (0–1) for a knowledge-base chunk to count as relevant. Raise for stricter matching |
| `REBUILD_INDEX` | – | `1` = force a rebuild of the FAISS index |

## 9. Use your own knowledge base
1. Put your `.txt`, `.md` or `.pdf` files in `knowledge_base/` (sub-folders are fine).
2. Run `python main.py` – the index rebuilds automatically.
3. Ask a question about your documents.

To force a rebuild manually: delete the `faiss_db/` folder, or run with `REBUILD_INDEX=1`.

## 10. Troubleshooting

| Problem | Fix |
|---|---|
| `ERROR: OPENAI_API_KEY is missing` | Create `.env` from `.env.example` and add your key (Steps 5–6). |
| `ModuleNotFoundError` | Activate the virtual environment (Step 3), then `pip install -r requirements.txt`. |
| `ERROR: No .txt/.md/.pdf documents found` | Add at least one document to `knowledge_base/`. |
| Answer 2 says it could not search | Check your internet. If you set `SERPER_API_KEY`, make sure it is valid (a 403 means invalid or no credits) – the tool then falls back to DuckDuckGo automatically. |
| Answer 1 ignores the knowledge base | The question may not be similar enough. Lower `RAG_MIN_SCORE` (e.g. `0.15`) or add more detail to your documents. |
| Knowledge base changes are not picked up | Delete `faiss_db/` or set `REBUILD_INDEX=1`. |
| Strange characters in the Windows console | Run `$env:PYTHONIOENCODING="utf-8"` first, or use Windows Terminal. |
| `FAILED to send email (SMTPAuthenticationError ...)` | Wrong login. For Gmail use an App Password (2-step verification must be on). |
| Email says `DRY RUN - nothing was sent` although SMTP is set | `.env` contains `EMAIL_MODE=dry`. Delete that line, save, restart the app. |
| Email never arrives | Check the address for typos (the app suggests fixes for common ones like `gmai.com`), look in the spam folder, and check `logs/crew_debug.log`. |
| Want to test emails safely | Leave `SMTP_HOST` empty or set `EMAIL_MODE=dry`, then open the `.eml` file in `outbox/`. |
| `streamlit` is not recognised | Activate the virtual environment (Step 3) and run `pip install -r requirements.txt`. You can also run `python -m streamlit run streamlit_app.py`. |
| The web page shows `Setup needed` or `Knowledge base is empty` | Add `OPENAI_API_KEY` to `.env`, or add documents to `knowledge_base/`, then restart Streamlit. |
| `docker compose up` says `env file .env not found` | Create `.env` first (Step 5). |
| Docker container is `unhealthy` or restarts | Run `docker compose logs web`. A missing `OPENAI_API_KEY` in `.env` is the usual cause. |
| Port 8501 is already in use | Run `streamlit run streamlit_app.py --server.port 8502`. |
| Need to see what the agents did | Open `logs/crew_debug.log` (set `DEBUG=1` for more detail). |
