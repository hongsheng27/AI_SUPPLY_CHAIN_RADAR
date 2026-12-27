from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from backend.app.ai.providers.base import ProviderUnavailableError
from backend.app.api.routes.ask import router as ask_router
from backend.app.api.routes.capabilities import (
    router as capabilities_router,
)
from backend.app.api.routes.companies import router as companies_router
from backend.app.api.routes.dashboard import router as dashboard_router
from backend.app.api.routes.evaluation import router as evaluation_router
from backend.app.api.routes.graph import router as graph_router
from backend.app.api.routes.health import router as health_router
from backend.app.api.routes.nodes import router as nodes_router
from backend.app.api.routes.reports import router as reports_router
from backend.app.api.routes.sources import router as sources_router
from backend.app.api.routes.theses import router as theses_router
from backend.app.rag.embeddings import EmbeddingUnavailableError

app = FastAPI(
    title="AI Supply Chain Radar API",
    version="0.8.0",
    description=("Evidence-first API for source-grounded AI supply-chain research."),
)


@app.exception_handler(ProviderUnavailableError)
@app.exception_handler(EmbeddingUnavailableError)
def answer_provider_unavailable(
    _request: Request,
    error: ProviderUnavailableError | EmbeddingUnavailableError,
) -> JSONResponse:
    """A model or embedding service that is down reads the same from every route:
    502, with the reason. Routes with something to add, such as a mapping run that
    stays open, still catch it first.
    """

    return JSONResponse(
        status_code=status.HTTP_502_BAD_GATEWAY,
        content={"detail": str(error)},
    )


app.include_router(health_router)
app.include_router(capabilities_router)
app.include_router(sources_router)
app.include_router(companies_router)
app.include_router(nodes_router)
app.include_router(graph_router)
app.include_router(ask_router)
app.include_router(evaluation_router)
app.include_router(theses_router)
app.include_router(dashboard_router)
app.include_router(reports_router)
