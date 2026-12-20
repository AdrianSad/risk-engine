"""FastAPI application of the risk engine."""

import logging

from fastapi import FastAPI

from risk_engine import __version__, settings
from risk_engine.admin.thresholds import router as admin_router
from risk_engine.api.assessments import router as assessments_router


def health() -> dict[str, str]:
    return {"status": "ok", "service": settings.SERVICE_NAME, "modelVersion": settings.MODEL_VERSION}


def create_app() -> FastAPI:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    app = FastAPI(title="PayFlow risk engine", version=__version__)
    app.include_router(assessments_router)
    app.include_router(admin_router)
    app.add_api_route("/health", health, methods=["GET"], include_in_schema=False)
    return app


app = create_app()
