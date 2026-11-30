from typing import Literal

from fastapi import APIRouter, Depends, Query

from auth.dependencies import require
from auth.permissions import Permission
from services.dashboard_service import (
    get_dashboard_statistics,
    search_incidents
)


router = APIRouter(
    prefix="/api/dashboard",
    tags=["Dashboard"],
    dependencies=[Depends(require(Permission.READ))]
)


@router.get("/stats")
def statistics():

    return get_dashboard_statistics()


@router.get("/incidents")
def incidents(
    search: str | None = Query(
        None,
        max_length=100
    ),

    priority: Literal[
        "P1", "P2", "P3", "P4"
    ] | None = None,

    status: str | None = Query(
        None,
        max_length=30
    ),

    limit: int = Query(
        20,
        ge=1,
        le=100
    ),

    offset: int = Query(
        0,
        ge=0
    )
):

    return search_incidents(
        search=search,
        priority=priority,
        status=status,
        limit=limit,
        offset=offset
    )