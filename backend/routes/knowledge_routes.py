
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request
)

from auth.dependencies import require
from auth.permissions import Permission
from schemas.knowledge_schema import (
    KnowledgeSearch
)

from rag.ingestion import (
    ingest_knowledge_base
)

from rag.historical_incidents import (
    ingest_historical_incidents
)

from rag.retriever import (
    retrieve_knowledge
)

from rag.vector_store import (
    knowledge_connection
)


router = APIRouter(
    prefix="/api/knowledge",

    tags=["Knowledge Base"],
    dependencies=[Depends(require(Permission.READ))]
)


def run_exclusive(request, operation):

    lock = request.app.state.inference_lock

    if not lock.acquire(blocking=False):

        raise HTTPException(
            status_code=429,
            detail="AI engine is busy"
        )

    try:

        return operation()

    finally:

        lock.release()


@router.post("/ingest", dependencies=[Depends(require(Permission.KNOWLEDGE))])
def ingest(request: Request):

    return run_exclusive(
        request,
        ingest_knowledge_base
    )


@router.post("/ingest-history", dependencies=[Depends(require(Permission.KNOWLEDGE))])
def ingest_history(request: Request):

    return run_exclusive(
        request,
        ingest_historical_incidents
    )


@router.post("/search", dependencies=[Depends(require(Permission.INVESTIGATE))])
def search(
    body: KnowledgeSearch,
    request: Request
):

    return run_exclusive(
        request,

        lambda: retrieve_knowledge(
            query=body.query,

            top_k=body.top_k,

            source_type=body.source_type
        )
    )


@router.get("/stats")
def knowledge_stats():

    with knowledge_connection() as connection:

        rows = connection.execute(
            """
            SELECT
                source_type,
                COUNT(*) AS chunks,
                COUNT(DISTINCT source) AS sources
            FROM chunks
            GROUP BY source_type
            """
        ).fetchall()

        return [
            dict(row)
            for row in rows
        ]
