from unittest.mock import patch
from langchain_core.messages import AIMessage

from agents.log_agent import analyze_logs


def test_log_analysis():

    with patch("agents.log_agent.llm") as mock_llm:

        mock_llm.invoke.return_value = AIMessage(
            content="Database connection pool exhausted."
        )

        result = analyze_logs(
            "ERROR: Database connection pool exhausted"
        )

        assert "connection pool" in result.lower()

        mock_llm.invoke.assert_called_once()