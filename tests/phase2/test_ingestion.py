"""Phase 2 ingestion tests: TC-01-P2-ING-01..04."""
import chromadb
from langchain_community.document_loaders import TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter

from rag.config import COLLECTION_NAME, chroma_dir
from tests.phase2.conftest import requires_gemini

MANUAL = "rag/user_manual.md"


def test_tc_01_p2_ing_01_document_loads():
    """TC-01-P2-ING-01: the user manual loads as at least one non-trivial document."""
    documents = TextLoader(MANUAL, encoding="utf-8").load()

    assert len(documents) >= 1
    assert len(documents[0].page_content) > 100


def test_tc_01_p2_ing_02_chunk_sizes():
    """TC-01-P2-ING-02: 512/50 splitting yields at least 20 chunks, none longer than 600 characters."""
    documents = TextLoader(MANUAL, encoding="utf-8").load()
    chunks = RecursiveCharacterTextSplitter(chunk_size=512, chunk_overlap=50).split_documents(documents)

    assert len(chunks) >= 20
    for chunk in chunks:
        assert len(chunk.page_content) <= 600, f"Chunk too large: {len(chunk.page_content)}"


@requires_gemini
def test_tc_01_p2_ing_03_embeddings_generated():
    """TC-01-P2-ING-03: the embedding model returns a non-empty list of floats."""
    from rag.store import get_embeddings

    vector = get_embeddings().embed_query("The minimum CIBIL score for a personal loan is 650.")

    assert isinstance(vector, list)
    assert len(vector) > 0
    assert all(isinstance(x, float) for x in vector)


@requires_gemini
def test_tc_01_p2_ing_04_chromadb_persists_vectors(ingested):
    """TC-01-P2-ING-04: the persisted `poc_01_loan_manual` collection is non-empty."""
    client = chromadb.PersistentClient(path=chroma_dir())
    collection = client.get_collection(COLLECTION_NAME)

    assert collection is not None
    assert collection.count() > 0, "Collection empty: run `python rag/ingest.py` first"
