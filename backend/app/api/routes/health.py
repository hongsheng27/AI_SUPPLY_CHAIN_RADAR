from fastapi import APIRouter

from backend.app.schemas.health import HealthResponse, HealthStatus

router = APIRouter(tags=["system"])


@router.get(
    "/health",
    response_model=HealthResponse,
)
def get_health() -> HealthResponse:
    return HealthResponse(
        status=HealthStatus.OK,
        service="ai-supply-chain-radar-api",
    )
