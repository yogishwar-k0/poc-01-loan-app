"""Embedding model and Chroma vector store factories shared by ingestion and retrieval."""
from langchain_chroma import Chroma
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from rag.config import COLLECTION_NAME, chroma_dir, embedding_model, google_api_key


def get_embeddings() -> GoogleGenerativeAIEmbeddings:
    return GoogleGenerativeAIEmbeddings(model=embedding_model(), google_api_key=google_api_key())


def get_vectorstore(embeddings: GoogleGenerativeAIEmbeddings | None = None) -> Chroma:
    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings or get_embeddings(),
        persist_directory=chroma_dir(),
    )
