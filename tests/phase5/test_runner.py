"""Extra Phase 5 tests (beyond the 25 contract cases): the command-line runner and the Streamlit page.

They run with the `no_llm` fixture, so they check the runner and page behaviour, not Gemini.
"""
from streamlit.testing.v1 import AppTest

from multi_agent import main as runner


def test_cli_prints_recommendation_and_exits_zero(running_api, no_llm, capsys):
    code = runner.cli([str(running_api["application_id"])])
    out = capsys.readouterr().out

    assert code == 0
    assert "Decision:" in out and "[Risk assessor]" in out and "Risk score:" in out


def test_cli_reports_missing_application_with_nonzero_exit(running_api, no_llm, capsys):
    code = runner.cli(["99999"])
    out = capsys.readouterr().out

    assert code == 1
    assert "not found" in out.lower()


def test_streamlit_page_evaluates_an_application(running_api, no_llm):
    at = AppTest.from_file(str(runner.__file__), default_timeout=90).run()
    assert not at.exception
    assert at.selectbox, "the application picker should list the seeded applications"

    at.button[0].click().run()

    assert not at.exception
    state = at.session_state["underwriting"]
    assert state["final_decision"] in ("APPROVE", "REJECT", "REQUEST_MORE_INFO") and state["errors"] == []
    # Section titles are rendered as HTML (ui_kit), so inspect every element rather than only Markdown.
    page = " ".join(str(getattr(element, "proto", "")) for element in at.main)
    for section in ("Recommendation", "Risk assessment", "Compliance", "Agent trace"):
        assert section in page, f"{section!r} missing from the page"
    assert runner.DECISION_LABELS[state["final_decision"]] in page
