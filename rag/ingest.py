"""Ingest the user manual into ChromaDB: load -> chunk -> embed -> store.

Run from the repo root:  python rag/ingest.py   (or  python -m rag.ingest)
"""
import os
import sys
from pathlib import Path

if __package__ in (None, ""):  # executed as a script: make `rag` importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import rag  # noqa: E402,F401  (puts the Phase 1 backend on sys.path)
from rag.config import (  # noqa: E402
    COLLECTION_NAME, chunk_overlap, chunk_size, embedding_model, short_model_name,
)

from app.config import get_poc_id  # noqa: E402
from app.utils.logging_config import get_logger, log_operation  # noqa: E402
from app.utils.otel_config import get_tracer  # noqa: E402
from langchain_community.document_loaders import TextLoader  # noqa: E402
from langchain_text_splitters import RecursiveCharacterTextSplitter  # noqa: E402

from rag.store import get_vectorstore  # noqa: E402

DEFAULT_MANUAL = "rag/user_manual.md"


def _resolve(manual_path: str) -> Path:
    path = Path(manual_path)
    if not path.exists() and not path.is_absolute():
        path = rag.ROOT / manual_path  # allow running from outside the repo root
    return path


def ingest_manual(manual_path: str = DEFAULT_MANUAL) -> int:
    """Embed the manual into the `poc_01_loan_manual` collection and return the chunk count.

    Chunk IDs are deterministic (`chunk_{i}`), so re-running updates vectors in place instead of
    duplicating them; IDs left over from a previously longer manual are removed.
    """
    tracer = get_tracer("rag.ingest")
    poc_id = get_poc_id()
    log = get_logger("rag.ingest").bind(poc_id=poc_id, phase=2)
    path = _resolve(manual_path)
    log.info("ingestion_started", operation="ingestion_started", file_path=str(manual_path))

    with log_operation("ingest_manual", poc_id=poc_id, phase=2, collection=COLLECTION_NAME) as result:
        with tracer.start_as_current_span("rag.document_load") as span:
            file_size = os.path.getsize(path)
            span.set_attribute("rag.source", str(manual_path))
            span.set_attribute("rag.file_size_bytes", file_size)
            documents = TextLoader(str(path), encoding="utf-8").load()
            span.set_attribute("rag.document_count", len(documents))
            log.info("document_loaded", operation="document_loaded", doc_count=len(documents),
                     file_size_bytes=file_size)

        with tracer.start_as_current_span("rag.chunk") as span:
            size, overlap = chunk_size(), chunk_overlap()
            span.set_attribute("rag.chunk_size", size)
            span.set_attribute("rag.chunk_overlap", overlap)
            splitter = RecursiveCharacterTextSplitter(
                chunk_size=size, chunk_overlap=overlap, separators=["\n\n", "\n", ". ", " ", ""],
            )
            chunks = splitter.split_documents(documents)
            for i, chunk in enumerate(chunks):
                chunk.metadata["chunk_index"] = i
            span.set_attribute("rag.chunk_count", len(chunks))
            log.info("document_chunked", operation="document_chunked", chunk_count=len(chunks),
                     chunk_size=size, chunk_overlap=overlap)

        with tracer.start_as_current_span("rag.embed") as span:
            span.set_attribute("rag.embedding_model", short_model_name(embedding_model()))
            ids = [f"chunk_{i}" for i in range(len(chunks))]
            vectorstore = get_vectorstore()
            stale = set(vectorstore.get(include=[])["ids"]) - set(ids)
            if stale:
                vectorstore.delete(ids=sorted(stale))
            vectorstore.add_documents(chunks, ids=ids)
            span.set_attribute("rag.vectors_stored", len(chunks))
            log.info("vectors_stored", operation="vectors_stored", collection_name=COLLECTION_NAME,
                     vector_count=len(chunks))

        result["chunks_created"] = len(chunks)
    return len(chunks)


def indexed_chunk_count() -> int:
    """Chunks currently stored for the manual (0 if the store does not exist yet). Needs no API key."""
    import chromadb

    from rag.config import chroma_dir

    try:
        return chromadb.PersistentClient(chroma_dir()).get_collection(COLLECTION_NAME).count()
    except Exception:  # noqa: BLE001  (no collection yet)
        return 0


def ensure_ingested() -> int:
    """Build the vector store if it is empty and a Gemini key is configured. Returns the chunk count."""
    from rag.config import google_api_key

    count = indexed_chunk_count()
    if count == 0 and google_api_key():
        get_logger("rag.ingest").info("auto_ingest", operation="auto_ingest", poc_id=get_poc_id(), phase=2)
        count = ingest_manual()
    return count


if __name__ == "__main__":
    count = ingest_manual()
    print(f"Ingestion complete: {count} chunks stored in ChromaDB collection '{COLLECTION_NAME}'.")
