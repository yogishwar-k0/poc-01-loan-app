"""Phase 2 RAG chain: similarity retrieval over the manual + grounded Gemini answers."""
import time

import rag  # noqa: F401  (puts the Phase 1 backend on sys.path)
from rag.config import (
    LANGSMITH_PROJECT, NO_ANSWER, chat_model, chat_rate_limiter, google_api_key, short_model_name, top_k,
)

from app.config import get_poc_id
from app.utils.logging_config import get_logger
from app.utils.otel_config import get_tracer
from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable, RunnableLambda
from langchain_core.vectorstores import VectorStoreRetriever
from langchain_google_genai import ChatGoogleGenerativeAI
from langsmith import traceable

from rag.store import get_vectorstore

RAG_PROMPT_TEMPLATE = f"""You are a helpful assistant for the Loan Application Management System (LAMS).
Answer the user's question using ONLY the context from the user manual below.
The system offers exactly three loan products: personal, home and auto loans. If the question is about
anything the context does not cover (including any other loan product, such as gold or education loans),
reply with exactly this sentence and nothing else: "{NO_ANSWER}"
Never invent figures, rates, timelines or documents that are not in the context.
Keep answers short and specific, but always answer in at least one complete sentence that restates what
the question asks about (for example "The minimum ... for a ... loan is ...", never a bare number or word).
Use a bulleted list when listing items, and keep document names as written
in the context (for example id_proof, income_proof, bank_statement, property_docs, employment_letter).

Context from user manual:
{{context}}

Question: {{question}}

Answer:"""


class SafeRetriever(VectorStoreRetriever):
    """Similarity retriever that returns no documents for a blank query instead of calling the embedder."""

    def _get_relevant_documents(self, query: str, *, run_manager: CallbackManagerForRetrieverRun, **kwargs):
        if not (query or "").strip():
            return []
        return super()._get_relevant_documents(query, run_manager=run_manager, **kwargs)

    async def _aget_relevant_documents(self, query: str, *, run_manager, **kwargs):
        if not (query or "").strip():
            return []
        return await super()._aget_relevant_documents(query, run_manager=run_manager, **kwargs)


def format_docs(docs: list[Document]) -> str:
    return "\n\n".join(doc.page_content for doc in docs)


def build_rag_chain() -> tuple[Runnable, VectorStoreRetriever]:
    """Return `(chain, retriever)`.

    `chain.invoke("question")` retrieves and answers. `answer_question` instead passes
    `{"question": ..., "docs": [...]}` so it can retrieve once and time each stage separately.
    """
    from rag.ingest import ensure_ingested

    if google_api_key():
        ensure_ingested()  # an empty store would silently answer every question with "I don't have information"
    retriever = SafeRetriever(vectorstore=get_vectorstore(), search_type="similarity", search_kwargs={"k": top_k()})
    llm = ChatGoogleGenerativeAI(
        model=chat_model(), google_api_key=google_api_key(), temperature=0.1, rate_limiter=chat_rate_limiter(),
    )
    prompt = ChatPromptTemplate.from_template(RAG_PROMPT_TEMPLATE)

    def prepare(inputs: str | dict) -> dict:
        if isinstance(inputs, dict):
            question, docs = inputs["question"], inputs.get("docs")
        else:
            question, docs = inputs, None
        if docs is None:
            docs = retriever.invoke(question)
        return {"context": format_docs(docs), "question": question}

    chain = (RunnableLambda(prepare, name="retrieve_context") | prompt | llm | StrOutputParser()).with_config(
        run_name="loan_rag_chain", tags=["phase-2", "rag"], metadata={"poc_id": get_poc_id(), "phase": 2},
    )
    return chain, retriever


@traceable(
    name="loan_rag_query",
    tags=["phase-2", "rag", "loan-app"],
    metadata={"poc_id": "POC-01", "phase": 2},
    project_name=LANGSMITH_PROJECT,
)
def answer_question(question: str, chain: Runnable, retriever: VectorStoreRetriever, session_id: str | None = None) -> dict:
    """Answer one question from the manual, with OTel spans per stage and a `question_answered` log line."""
    tracer = get_tracer("rag.query")
    log = get_logger("rag.query").bind(poc_id=get_poc_id(), phase=2, session_id=session_id)
    start = time.perf_counter()
    log.info("question_received", operation="question_received", question_length=len(question or ""))

    if not (question or "").strip():
        answer, docs = "Please type a question about loan applications, eligibility or documents.", []
    else:
        try:
            with tracer.start_as_current_span("rag.retrieve") as span:
                span.set_attribute("rag.query", question)
                span.set_attribute("rag.top_k", top_k())
                retrieve_start = time.perf_counter()
                docs = retriever.invoke(question)
                span.set_attribute("rag.retrieved_count", len(docs))
            log.info("retrieval_complete", operation="retrieval_complete", retrieved_count=len(docs),
                     duration_ms=round((time.perf_counter() - retrieve_start) * 1000, 2))

            with tracer.start_as_current_span("rag.generate") as span:
                span.set_attribute("rag.model", short_model_name(chat_model()))
                span.set_attribute("rag.context_chunks", len(docs))
                answer = chain.invoke({"question": question, "docs": docs})
                span.set_attribute("rag.answer_length", len(answer))
        except Exception as exc:
            log.error("llm_error", operation="llm_error", error_type=type(exc).__name__, error=str(exc)[:500],
                      question=question, duration_ms=round((time.perf_counter() - start) * 1000, 2))
            raise

    log.info(
        "question_answered", operation="question_answered", question_length=len(question or ""),
        retrieved_docs=len(docs), answer_length=len(answer),
        duration_ms=round((time.perf_counter() - start) * 1000, 2), status="success",
    )
    return {
        "answer": answer,
        "source_documents": [doc.page_content[:200] for doc in docs],
        "num_sources": len(docs),
    }
