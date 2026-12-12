"""Embedding model and Chroma vector store factories shared by ingestion and retrieval."""
import os
import re
import time

from langchain_chroma import Chroma
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from rag.config import COLLECTION_NAME, chroma_dir, embedding_model, google_api_key

_TRANSIENT = re.compile(r"RESOURCE_EXHAUSTED|UNAVAILABLE|\b429\b|\b503\b")
_RETRY_DELAY = re.compile(r"retryDelay'?\"?:\s*'?\"?(\d+(?:\.\d+)?)s")


def _is_retryable(exc: Exception) -> bool:
    message = str(exc)
    # A per-day quota will not recover within a retry window; only per-minute limits and overloads do.
    return bool(_TRANSIENT.search(message)) and "PerDay" not in message


def _with_retry(call):
    """Run `call()` and retry Gemini rate limits (429) and overloads (503) with backoff.

    The free tier limits embedding requests per minute, so back-to-back ingests can hit 429.
    Google's suggested `retryDelay` is honoured when present.
    """
    from app.config import get_poc_id
    from app.utils.logging_config import get_logger

    attempts = max(1, int(os.getenv("GEMINI_MAX_RETRIES", "5")))  # 0 means "no retries", never "no call"
    for attempt in range(1, attempts + 1):
        try:
            return call()
        except Exception as exc:
            if attempt == attempts or not _is_retryable(exc):
                raise
            match = _RETRY_DELAY.search(str(exc))
            delay = min(float(match.group(1)) + 1 if match else 2 ** attempt * 2, 65.0)
            get_logger("rag.embeddings").warning(
                "gemini_retry", operation="gemini_retry", status="retrying", attempt=attempt, delay_s=delay,
                error=str(exc)[:200], poc_id=get_poc_id(), phase=2,
            )
            time.sleep(delay)


class RetryingGoogleEmbeddings(GoogleGenerativeAIEmbeddings):
    """GoogleGenerativeAIEmbeddings with retry on transient quota/overload errors."""

    def embed_documents(self, texts, *args, **kwargs):
        return _with_retry(lambda: super(RetryingGoogleEmbeddings, self).embed_documents(texts, *args, **kwargs))

    def embed_query(self, text, *args, **kwargs):
        return _with_retry(lambda: super(RetryingGoogleEmbeddings, self).embed_query(text, *args, **kwargs))


def get_embeddings() -> GoogleGenerativeAIEmbeddings:
    return RetryingGoogleEmbeddings(model=embedding_model(), google_api_key=google_api_key())


def get_vectorstore(embeddings: GoogleGenerativeAIEmbeddings | None = None) -> Chroma:
    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings or get_embeddings(),
        persist_directory=chroma_dir(),
    )
