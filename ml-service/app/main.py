"""
AI Data Analyst - ML Microservice
Upgraded from the original Streamlit utils/ logic into a stateless,
production-style FastAPI service. Spring Boot backend calls these
endpoints; this service never talks to the DB or users directly.
"""
import os
import secrets

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.routers import cleaning, stats, forecasting, insights, health, chat, inference
from app.routers import reports, profiling, imputations

MAX_PROFILE_PAYLOAD_BYTES = 32 * 1024 * 1024
MAX_IMPUTATION_REQUEST_JSON_BYTES = 33_554_432
PROFILE_ENDPOINTS = {
    "/api/ml/profiling/profile",
    "/api/ml/profiling/missingness",
}
IMPUTATION_ENDPOINT = "/api/ml/imputations"


def _profile_payload_limit_message() -> str:
    limit = MAX_PROFILE_PAYLOAD_BYTES
    displayed_limit = f"{limit // (1024 * 1024)} MiB" if limit % (1024 * 1024) == 0 else f"{limit:,} bytes"
    return f"Profiling payload exceeds the {displayed_limit} request limit."


app = FastAPI(
    title="AI Data Analyst - ML Service",
    description="Stateless ML/DL/NLP microservice for data cleaning, stats, forecasting, insights, and chat-with-data",
    version="1.0.0",
)


class InternalApiKeyMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        method = scope.get("method", "")
        if path.startswith("/api/ml/") and method != "OPTIONS":
            internal_api_key = os.getenv("INTERNAL_API_KEY")
            if not internal_api_key or len(internal_api_key.encode("utf-8")) < 32:
                await JSONResponse(
                    status_code=503,
                    content={"detail": "Internal service authentication is not configured"},
                )(scope, receive, send)
                return
            headers = {key.lower(): value for key, value in scope.get("headers", [])}
            supplied_key = headers.get(b"x-internal-key", b"").decode("latin-1")
            if not secrets.compare_digest(supplied_key, internal_api_key):
                await JSONResponse(
                    status_code=401,
                    content={"detail": "Missing or invalid internal API key"},
                )(scope, receive, send)
                return

        if path in PROFILE_ENDPOINTS:
            headers = {key.lower(): value for key, value in scope.get("headers", [])}
            content_length = headers.get(b"content-length")
            if content_length is not None:
                try:
                    declared_length = int(content_length)
                except ValueError:
                    declared_length = 0
                if declared_length > MAX_PROFILE_PAYLOAD_BYTES:
                    await JSONResponse(
                        status_code=413,
                        content={"detail": _profile_payload_limit_message()},
                    )(scope, receive, send)
                    return

            received_bytes = 0

            async def bounded_receive():
                nonlocal received_bytes
                message = await receive()
                if message["type"] == "http.request":
                    received_bytes += len(message.get("body", b""))
                    if received_bytes > MAX_PROFILE_PAYLOAD_BYTES:
                        raise StarletteHTTPException(
                            status_code=413,
                            detail=_profile_payload_limit_message(),
                        )
                return message

            await self.app(scope, bounded_receive, send)
            return

        if path == IMPUTATION_ENDPOINT and method == "POST":
            headers = {key.lower(): value for key, value in scope.get("headers", [])}
            content_encoding = headers.get(b"content-encoding", b"identity").decode("latin-1").lower()
            if content_encoding != "identity":
                await JSONResponse(
                    status_code=415,
                    content={"code": "UNSUPPORTED_CONTENT_ENCODING"},
                )(scope, receive, send)
                return

            content_length = headers.get(b"content-length")
            if content_length is not None:
                try:
                    declared_length = int(content_length)
                except ValueError:
                    await JSONResponse(
                        status_code=400,
                        content={"code": "INVALID_CONTENT_LENGTH"},
                    )(scope, receive, send)
                    return
                if declared_length < 0:
                    await JSONResponse(
                        status_code=400,
                        content={"code": "INVALID_CONTENT_LENGTH"},
                    )(scope, receive, send)
                    return
                if declared_length > MAX_IMPUTATION_REQUEST_JSON_BYTES:
                    await JSONResponse(
                        status_code=413,
                        content={"code": "IMPUTATION_REQUEST_TOO_LARGE"},
                    )(scope, receive, send)
                    return

            received_bytes = 0

            async def bounded_imputation_receive():
                nonlocal received_bytes
                message = await receive()
                if message["type"] == "http.request":
                    received_bytes += len(message.get("body", b""))
                    if received_bytes > MAX_IMPUTATION_REQUEST_JSON_BYTES:
                        raise StarletteHTTPException(
                            status_code=413,
                            detail="IMPUTATION_REQUEST_TOO_LARGE",
                        )
                return message

            await self.app(scope, bounded_imputation_receive, send)
            return

        await self.app(scope, receive, send)


app.add_middleware(InternalApiKeyMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("BACKEND_ORIGIN", "http://localhost:8080")],
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(health.router, prefix="/api/ml/health", tags=["Health & Quality"])
app.include_router(cleaning.router, prefix="/api/ml/cleaning", tags=["Cleaning"])
app.include_router(stats.router, prefix="/api/ml/stats", tags=["Statistics"])
app.include_router(forecasting.router, prefix="/api/ml/forecasting", tags=["Forecasting"])
app.include_router(insights.router, prefix="/api/ml/insights", tags=["AI Insights"])
app.include_router(chat.router, prefix="/api/ml/chat", tags=["Chat with Data"])
app.include_router(reports.router, prefix="/api/ml/reports", tags=["Reports"])
app.include_router(inference.router, prefix="/api/ml/inference", tags=["Inference"])
app.include_router(profiling.router, prefix="/api/ml/profiling", tags=["Profiling & Missingness"])
app.include_router(imputations.router, prefix="/api/ml/imputations", tags=["Imputation"])


@app.exception_handler(RequestValidationError)
async def sanitized_imputation_validation_error(request: Request, exception: RequestValidationError):
    if request.url.path == IMPUTATION_ENDPOINT:
        return JSONResponse(
            status_code=400,
            content={"code": "INVALID_IMPUTATION_REQUEST"},
        )
    return JSONResponse(
        status_code=422,
        content={"detail": exception.errors()},
    )


@app.get("/")
def root():
    return {"service": "ai-data-analyst-ml-service", "status": "up"}
