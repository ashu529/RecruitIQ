import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.api.router import api_router
from app.core.config import settings


def configure_logging(debug: bool) -> None:
    """Configure standard application logging while clamping verbose third-party loggers."""
    log_level = logging.DEBUG if debug else logging.INFO
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    for third_party_logger in (
        "LiteLLM",
        "LiteLLM Router",
        "LiteLLM Proxy",
        "litellm",
        "httpx",
        "httpcore",
        "groq",
        "openai",
    ):
        logging.getLogger(third_party_logger).setLevel(logging.WARNING)


configure_logging(settings.DEBUG)
logger = logging.getLogger("recruitiq")


class RootResponse(BaseModel):
    """Public root endpoint payload."""

    name: str
    version: str
    status: str
    docs_url: str


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Log application startup and shutdown events."""
    logger.info("Starting %s v%s", settings.APP_NAME, settings.APP_VERSION)
    yield
    logger.info("Shutting down %s", settings.APP_NAME)


def create_application() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    application = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        debug=settings.DEBUG,
        lifespan=lifespan,
    )

    allow_credentials = "*" not in settings.CORS_ORIGINS
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=allow_credentials,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(api_router)

    @application.get("/", response_model=RootResponse, tags=["Root"])
    def read_root() -> RootResponse:
        """Return basic application metadata."""
        return RootResponse(
            name=settings.APP_NAME,
            version=settings.APP_VERSION,
            status="running",
            docs_url="/docs",
        )

    return application


app = create_application()
