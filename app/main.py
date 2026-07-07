"""QueueStorm Command Center — backend entrypoint.

Modular: each capability lives in app/modules/<name>/ and exposes an APIRouter
that is mounted here. Owners can work their module without merge collisions.
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.database import init_db
from app.modules.analytics.router import router as analytics_router
from app.modules.batch.router import router as batch_router
from app.modules.investigation.router import router as investigation_router
from app.modules.persistence.router import router as persistence_router

logger = logging.getLogger("queuestorm")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="QueueStorm Command Center", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
)


# 400 for malformed JSON / missing required fields / bad types (schema-level).
# Semantic 422s (empty complaint, batch > 20) are raised explicitly in routers
# via HTTPException(422) and are NOT caught here.
@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=400, content={"detail": "Malformed or missing required fields"})


# 500 with NO stack traces / secrets in the body (safety requirement).
@app.exception_handler(Exception)
async def unhandled_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error")  # full detail to logs only
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


app.include_router(investigation_router)
app.include_router(persistence_router)
app.include_router(batch_router)
app.include_router(analytics_router)
