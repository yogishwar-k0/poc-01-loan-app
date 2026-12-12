"""Phase 2 RAG chatbot (Streamlit, port 8501).

Run from the repo root (after `python rag/ingest.py`):  streamlit run rag/chatbot.py
Answers come only from the LAMS user manual; look and feel come from ui_kit (AGENTS.md section 12).
"""
import re
import sys
import uuid
from pathlib import Path

import streamlit as st

# `streamlit run` puts only this script's folder on sys.path; `rag` and `ui_kit` live at the repo root.
_ROOT = str(Path(__file__).resolve().parents[1])
if _ROOT not in sys.path:  # reruns re-execute this file; do not grow sys.path
    sys.path.insert(0, _ROOT)

from rag.config import chat_model, chroma_dir, embedding_model, short_model_name  # noqa: E402
from rag.rag_chain import answer_question, build_rag_chain  # noqa: E402
from rag.config import google_api_key  # noqa: E402
from rag.ingest import ensure_ingested, indexed_chunk_count  # noqa: E402
from ui_kit import LOGO, LOGO_MARK, apply_theme, card, empty_state, page_header  # noqa: E402

SAMPLE_QUESTIONS = [
    "What documents are required for a home loan?",
    "What is the minimum credit score for a personal loan?",
    "How long does loan approval take?",
    "How is my EMI calculated?",
    "What happens if my application is rejected?",
]


@st.cache_resource(show_spinner="Loading the knowledge base…")
def _cached_chain(persist_dir: str, model: str, embedder: str):
    # The arguments only key the cache, so a settings change builds a fresh chain.
    return build_rag_chain()


def load_chain():
    return _cached_chain(chroma_dir(), chat_model(), embedding_model())


def indexed_chunks() -> int:
    """Chunks in the vector store. Reads Chroma directly, so it needs no API key (unlike building the store object)."""
    return indexed_chunk_count()


def ask(question: str) -> None:
    """Answer `question`, append both turns to the history and render the assistant turn."""
    chain, retriever = load_chain()
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user", avatar=":material/person:"):
        st.markdown(question)
    with st.chat_message("assistant", avatar=":material/account_balance:"):
        with st.spinner("Searching the user manual…"):
            try:
                result = answer_question(question, chain, retriever, session_id=st.session_state.session_id)
            except Exception as exc:  # noqa: BLE001
                result = None
                st.error(
                    "The assistant could not reach the language model. Check GOOGLE_API_KEY and network access, "
                    f"then try again. ({type(exc).__name__})",
                    icon=":material/error:",
                )
        if result:
            st.markdown(result["answer"])
            _sources(result["source_documents"])
            st.session_state.messages.append(
                {"role": "assistant", "content": result["answer"], "sources": result["source_documents"]}
            )


def _clean(excerpt: str) -> str:
    """Strip markdown syntax from a raw manual chunk so the excerpt reads as plain text."""
    text = re.sub(r"^\s*(#+|---+|\|[-| ]+\|)\s*", "", excerpt, flags=re.M)
    text = text.replace("**", "").replace("`", "")
    return re.sub(r"\s*\n\s*", " ", text).strip()


def _sources(sources: list[str]) -> None:
    if not sources:
        return
    with st.expander(f"Based on {len(sources)} excerpt{'s' if len(sources) != 1 else ''} from the manual",
                     icon=":material/menu_book:"):
        for i, src in enumerate(sources, 1):
            st.caption(f"Excerpt {i}")
            st.markdown(f"> {_clean(src)}…")


def main() -> None:
    st.set_page_config(page_title="LAMS · Policy assistant", page_icon=LOGO_MARK, layout="wide")
    apply_theme()
    st.logo(LOGO, icon_image=LOGO_MARK, size="large")
    st.session_state.setdefault("messages", [])
    st.session_state.setdefault("session_id", uuid.uuid4().hex[:8])

    with st.sidebar:
        st.caption("Try asking")
        for q in SAMPLE_QUESTIONS:
            if st.button(q, key=f"sample_{q}", width="stretch", type="tertiary"):
                st.session_state.pending_question = q
        st.divider()
        if st.button("New conversation", icon=":material/refresh:", width="stretch"):
            st.session_state.messages = []
            st.session_state.session_id = uuid.uuid4().hex[:8]
            st.rerun()
        st.caption(f"Model: {short_model_name(chat_model())}  \nEmbeddings: {short_model_name(embedding_model())}  \n"
                   f"Session: {st.session_state.session_id}")

    page_header("Policy assistant", "Ask about eligibility, documents, timelines and fees. "
                "Answers come only from the LAMS user manual.")

    if not google_api_key():
        st.error("GOOGLE_API_KEY is not set. Add it to .env.local (see SETUP.md), then reload this page.",
                 icon=":material/key:")
        return

    chunks = indexed_chunks()
    if not chunks:
        # A fresh checkout has no chroma_db: build it once instead of asking the user to.
        try:
            with st.spinner("Building the knowledge base (first run only)…"):
                chunks = ensure_ingested()
            _cached_chain.clear()
        except Exception as exc:  # noqa: BLE001
            st.warning("The knowledge base could not be built. Check GOOGLE_API_KEY and network access, then run "
                       f"`python rag/ingest.py` from the repo root. ({type(exc).__name__})", icon=":material/info:")
            return

    if not st.session_state.messages and "pending_question" not in st.session_state:
        with card("welcome"):
            empty_state("How can I help?", "Pick a sample question from the sidebar or type your own below.")

    for message in st.session_state.messages:
        avatar = ":material/person:" if message["role"] == "user" else ":material/account_balance:"
        with st.chat_message(message["role"], avatar=avatar):
            st.markdown(message["content"])
            _sources(message.get("sources", []))

    question = st.chat_input("Ask about the loan application process…")
    pending = st.session_state.pop("pending_question", None)
    if question or pending:
        ask(question or pending)


def _running_in_streamlit() -> bool:
    try:
        from streamlit.runtime.scriptrunner import get_script_run_ctx

        return get_script_run_ctx(suppress_warning=True) is not None
    except Exception:  # noqa: BLE001
        return False


if _running_in_streamlit():  # importing this module (tests, tooling) must not render the page
    main()
