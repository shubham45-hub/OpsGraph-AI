
from ai.llm import llm

from schemas.incident_schema import (
    RootCauseAnalysis
)


structured_llm = llm.with_structured_output(
    RootCauseAnalysis,
    method="json_schema"
)


result = structured_llm.invoke(
    """
    Analyze this production incident.

    LOG-1: Database connection pool exhausted.
    LOG-2: Payment API returned HTTP 503.

    Reference only the supplied evidence IDs.
    Distinguish symptoms from possible causes.
    """
)


print(
    result.model_dump_json(indent=4)
)
