"""Where the app keeps the files it writes while running.

By default everything lives next to the code. Set DATA_DIR (for example to a Docker volume)
to keep the FAISS index, support log, debug log and email outbox somewhere else.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv("DATA_DIR") or BASE_DIR)
