from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.api.dependencies import get_db
from backend.app.schemas.workspace import GraphVisualizationResponse
from backend.app.services.graph.graph_visualization_service import (
    get_graph_visualization,
)

router = APIRouter(prefix="/graph", tags=["graph"])


@router.get("", response_model=GraphVisualizationResponse)
def get_graph(
    db: Annotated[Session, Depends(get_db)],
) -> GraphVisualizationResponse:
    return get_graph_visualization(db)
