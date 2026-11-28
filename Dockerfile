# Customer Support Crew - Streamlit web app
#
#   docker build -t customer-support-crew .
#   docker run -p 8501:8501 --env-file .env -v support_data:/data customer-support-crew
#
# Secrets are NOT baked into the image: pass them at run time (--env-file / -e).
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONIOENCODING=utf-8 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    # Runtime files (FAISS index, logs, outbox) go to the /data volume, not into the image.
    DATA_DIR=/data \
    # Quiet console; the full trace is in /data/logs/crew_debug.log.
    VERBOSE=0 \
    # Never upload run data (customer questions and answers) to third-party services.
    CREWAI_TRACING_ENABLED=false \
    OTEL_SDK_DISABLED=true

# Run as a normal user, not root.
RUN useradd --create-home --uid 10001 app \
    && mkdir /app /data \
    && chown app:app /app /data

WORKDIR /app

# Install dependencies first so Docker can cache this layer when only the code changes.
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY --chown=app:app . .

USER app
VOLUME /data
EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=3).read() == b'ok' else 1)"

CMD ["streamlit", "run", "streamlit_app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
