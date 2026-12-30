from fastapi import FastAPI

from app.api.v1.router import api_router
from app.core.config import settings


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Multi-Agent Corporate Workflow Engine "
        "for EnterpriseOS AI"
    ),
    debug=settings.DEBUG,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.include_router(
    api_router,
    prefix=settings.API_V1_PREFIX,
)


@app.get("/", tags=["System"])
def root() -> dict[str, str]:
    return {
        "message": "EnterpriseOS AI Backend is running",
        "version": settings.APP_VERSION,
        "documentation": "/docs",
    }