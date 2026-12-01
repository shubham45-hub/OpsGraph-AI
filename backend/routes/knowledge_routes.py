
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request
)

from auth.dependencies import require
from cloud import database as postgres
from cloud.catalog import search as cloud_search
from cloud.fixtures import CASES
from cloud.provider import ProviderUnavailable, vector_model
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
    if postgres.enabled():
        raise HTTPException(403, "Cloud runbooks are managed through the synthetic catalog command.")

    return run_exclusive(
        request,
        ingest_knowledge_base
    )


@router.post("/ingest-history", dependencies=[Depends(require(Permission.KNOWLEDGE))])
def ingest_history(request: Request):
    if postgres.enabled():
        raise HTTPException(403, "Historical incident indexing is available in local mode.")

    return run_exclusive(
        request,
        ingest_historical_incidents
    )


@router.post("/search", dependencies=[Depends(require(Permission.INVESTIGATE))])
def search(
    body: KnowledgeSearch,
    request: Request
):

    if postgres.enabled():
        if body.query not in {item.query for item in CASES}:
            raise HTTPException(422, "Select a bundled synthetic search topic.")
        try:
            return cloud_search(body.query, body.top_k, body.source_type)
        except ProviderUnavailable as exc:
            raise HTTPException(503, "Embeddings are currently unavailable.") from exc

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

    connect = (lambda: postgres.connection(postgres.CATALOG)) if postgres.enabled() else knowledge_connection
    with connect() as connection:

        rows = connection.execute(
            """
            SELECT
                source_type,
                COUNT(*) AS chunks,
                COUNT(DISTINCT source) AS sources
            FROM chunks
            WHERE (CAST(? AS TEXT) IS NULL OR embedding_model = ?)
            GROUP BY source_type
            """,
            (vector_model(), vector_model()) if postgres.enabled() else (None, None),
        ).fetchall()

        return [
            dict(row)
            for row in rows
        ]
