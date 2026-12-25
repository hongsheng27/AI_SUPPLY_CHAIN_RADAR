from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy.orm import Session

from backend.app.api.dependencies import get_db
from backend.app.schemas.workspace import (
    NodeDetailResponse,
    NodeListResponse,
)
from backend.app.services.graph.graph_read_service import (
    get_node_detail,
    list_nodes,
)

router = APIRouter(prefix="/nodes", tags=["nodes"])


@router.get("", response_model=NodeListResponse)
def get_nodes(
    db: Annotated[Session, Depends(get_db)],
) -> NodeListResponse:
    return list_nodes(db)


@router.get("/{node_id}", response_model=NodeDetailResponse)
def get_node(
    node_id: Annotated[int, Path(gt=0)],
    db: Annotated[Session, Depends(get_db)],
) -> NodeDetailResponse:
    detail = get_node_detail(db, node_id)
    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Supply-chain node not found.",
        )
    return detail
