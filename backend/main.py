import logging
import sqlite3
from contextlib import asynccontextmanager
from threading import Lock
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from langgraph.errors import GraphRecursionError
from pydantic import BaseModel, Field

from agents.log_agent import analyze_logs
from auth.dependencies import AuthService, require
from auth.middleware import browser_security
from auth.permissions import Permission
from auth.router import router as auth_router
from auth.security import dummy_hash
from auth.settings import AuthSettings
from auth.store import AuthStore
from config import APP_NAME
from database.connection import DATA_DIR
from database.initialize import initialize_database
from graph.advanced_workflow import advanced_graph
from graph.workflow import incident_graph
from jobs.job_database import initialize_job_database
from jobs.job_repository import recover_interrupted_jobs
from jobs.worker import InvestigationWorker
from rag.vector_store import initialize_vector_store
from remediation.runner import RemediationRunner
from routes.dashboard_routes import router as dashboard_router
from routes.incident_routes import router
from routes.job_routes import router as job_router
from routes.knowledge_routes import router as knowledge_router
from routes.remediation_routes import router as remediation_router
from services.incident_service import execute_background_job
from tools.monitoring_tools import get_cpu_usage, get_disk_usage, get_memory_usage
from observability.logger import setup_logging

from observability.middleware import (
    ObservabilityMiddleware
)
from fastapi import Depends

from observability.router import (
    router as monitoring_router,
    prometheus_metrics
)

from observability.trace_repository import (
    initialize_trace_db
)


logger = logging.getLogger(__name__)
logger = setup_logging()




@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = AuthSettings.from_env()
    auth_store = AuthStore()
    auth_store.initialize()
    app.state.auth = AuthService(settings, auth_store, dummy_hash())
    initialize_database()
    initialize_vector_store()
    initialize_job_database()
    recover_interrupted_jobs()

    app.state.inference_lock = Lock()
    worker = InvestigationWorker(
        execute_investigation=execute_background_job,
        inference_lock=app.state.inference_lock
    )
    app.state.worker = worker
    remediation = RemediationRunner(DATA_DIR, app.state.inference_lock)
    app.state.remediation = remediation
    remediation.start()
    worker.start()

    try:
        yield
    finally:
        worker.stop()
        remediation.stop()


app = FastAPI(
    title="OpsGraph AI",
    version="9.0.0",
    lifespan=lifespan
)
app.middleware("http")(browser_security)
app.include_router(auth_router)
app.include_router(knowledge_router)
app.include_router(router)
app.include_router(job_router)
app.include_router(dashboard_router)
app.include_router(remediation_router)
app.add_middleware(
    ObservabilityMiddleware
)
app.include_router(
    monitoring_router,
    dependencies=[
        Depends(require(Permission.READ))
    ]
)

app.add_api_route(
    "/metrics",
    prometheus_metrics,
    methods=["GET"],
    include_in_schema=False
)


@app.exception_handler(sqlite3.OperationalError)
async def database_error_handler(
    request: Request,
    exc: sqlite3.OperationalError
):
    logger.error("Database operation failed", exc_info=exc)

    locked = "locked" in str(exc).lower()
    return JSONResponse(
        status_code=503 if locked else 500,
        content={
            "detail": (
                "Database temporarily busy"
                if locked
                else "Database operation failed"
            )
        }
    )


class LogRequest(BaseModel):

    logs: str = Field(
        min_length=1,
        max_length=6000
    )


class IncidentRequest(BaseModel):

    service_name: str = Field(
        min_length=1,
        max_length=100
    )

    logs: str = Field(
        min_length=1,
        max_length=6000
    )


@app.get("/")
def home():

    return {
        "application": APP_NAME,
        "version": app.version,
        "status": "running"
    }


@app.get("/health")
def health():

    return {
        "status": "healthy"
    }


@app.post("/analyze", dependencies=[Depends(require(Permission.INVESTIGATE))])
def analyze_incident(request: LogRequest):

    inference_lock = app.state.inference_lock
    if not inference_lock.acquire(blocking=False):

        raise HTTPException(
            status_code=429,
            detail="AI engine is busy."
        )

    try:

        result = analyze_logs(request.logs)

        return {
            "status": "success",
            "analysis": result
        }

    except Exception as exc:

        logger.exception("Log analysis failed")

        raise HTTPException(
            status_code=503,
            detail="AI analysis unavailable."
        ) from exc

    finally:

        inference_lock.release()


@app.post("/incidents/investigate", dependencies=[Depends(require(Permission.INVESTIGATE))])
def investigate_incident(
    request: IncidentRequest
):

    inference_lock = app.state.inference_lock
    if not inference_lock.acquire(blocking=False):

        raise HTTPException(
            status_code=429,
            detail="AI engine is busy."
        )

    try:

        initial_state = {
            "incident_id": f"INC-{uuid4().hex}",

            "service_name": request.service_name,

            "logs": request.logs,

            "status": "NEW"
        }

        result = incident_graph.invoke(
            initial_state
        )

        return {
            "status": "success",

            "incident_detected":
                result["incident_detected"],

            "report": result["report"]
        }

    except Exception as exc:

        logger.exception("Investigation failed")

        raise HTTPException(
            status_code=503,
            detail="Incident investigation failed."
        ) from exc

    finally:

        inference_lock.release()


@app.post("/incidents/advanced-investigate", dependencies=[Depends(require(Permission.INVESTIGATE))])
def advanced_investigation(
    request: IncidentRequest
):

    inference_lock = app.state.inference_lock
    if not inference_lock.acquire(
        blocking=False
    ):

        raise HTTPException(
            status_code=429,

            detail="AI engine is busy."
        )

    try:

        initial_state = {
            "incident_id": f"INC-{uuid4().hex}",

            "service_name": request.service_name,

            "logs": request.logs,

            "max_attempts": 2,

            "status": "NEW"
        }

        result = advanced_graph.invoke(
            initial_state,

            config={
                "recursion_limit": 30
            }
        )

        return {
            "status": "success",

            "incident_status": result["status"],

            "incident_detected":
                result["incident_detected"],

            "report": result["report"]
        }

    except GraphRecursionError:

        logger.exception(
            "Graph execution limit reached"
        )

        raise HTTPException(
            status_code=503,

            detail="Investigation execution "
                   "limit reached. Manual review required."
        )

    except Exception as exc:

        logger.exception(
            "Advanced investigation failed"
        )

        raise HTTPException(
            status_code=503,

            detail="Advanced investigation unavailable."
        ) from exc

    finally:

        inference_lock.release()


@app.get("/monitoring/system", dependencies=[Depends(require(Permission.READ))])
def system_monitoring():

    return {
        "scope": "local-development-host",

        "cpu": get_cpu_usage.invoke({}),

        "memory": get_memory_usage.invoke({}),

        "disk": get_disk_usage.invoke({})
    }

