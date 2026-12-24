import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware

from .config import get_settings
from .database import Base, SessionLocal, engine
from .experiments.service import seed_experiments
from .models import AdminUser  # noqa: F401 - ensure model metadata is imported
from .observability import HTTP_ERROR_COUNTER, REQUEST_COUNTER
from .privacy.retention import enforce_retention
from .routers import admin, public
from .routers.public import html_page
from .security.auth import ensure_initial_admin
from .security.body_limit import RequestBodyLimitMiddleware
from .telemetry.middleware import TelemetryMiddleware

logging.basicConfig(
    level=logging.INFO, format='{"timestamp":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","message":"%(message)s"}'
)
logger = logging.getLogger("agentcanary")


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'",
        )
        if get_settings().environment == "production":
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return response


class RequestMetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        try:
            from opentelemetry import trace

            tracer = trace.get_tracer("agentcanary")
            span_context = tracer.start_as_current_span("agentcanary.http_request")
        except Exception:
            span_context = None

        if span_context is None:
            response = await call_next(request)
        else:
            with span_context as span:
                span.set_attribute("http.request.method", request.method)
                span.set_attribute("url.path", request.url.path)
                response = await call_next(request)
                span.set_attribute("http.response.status_code", response.status_code)
        REQUEST_COUNTER.labels(request.method, str(response.status_code)).inc()
        if response.status_code >= 500:
            HTTP_ERROR_COUNTER.labels(request.method, str(response.status_code)).inc()
        return response


async def retention_loop() -> None:
    while True:
        await asyncio.sleep(3600)
        try:
            db = SessionLocal()
            try:
                counts = enforce_retention(db)
                db.commit()
                if any(value for key, value in counts.items() if key != "aggregate_statistics_written"):
                    logger.info("privacy retention applied", extra={"counts": counts})
            finally:
                db.close()
        except Exception:
            logger.exception("privacy retention job failed")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_initial_admin(db, settings.admin_email, settings.admin_password)
        seed_experiments(db)
        db.commit()
    finally:
        db.close()

    retention_task = None
    if settings.environment == "production":
        retention_task = asyncio.create_task(retention_loop())
    yield
    if retention_task:
        retention_task.cancel()
        try:
            await retention_task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title="Alderline Retail",
    version="1.0.0",
    description="Retail storefront and partner integration service.",
    openapi_url=None,
    docs_url=None,
    redoc_url=None,
    lifespan=lifespan,
)

app.add_middleware(RequestBodyLimitMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestMetricsMiddleware)
app.add_middleware(TelemetryMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:8080"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["content-type", "x-csrf-token", "x-client-session"],
)

if get_settings().telemetry_enabled:
    try:
        from opentelemetry import trace
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter

        provider = TracerProvider(resource=Resource.create({"service.name": "agentcanary"}))
        provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
        trace.set_tracer_provider(provider)
    except Exception:
        logger.exception("OpenTelemetry initialization failed")


def json_safe(value):
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items() if key != "input"}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    path = request.url.path
    if exc.status_code == 404 and not path.startswith(("/api/", "/.well-known/")):
        body = """
<h1 class="page-title">Page not found</h1>
<p class="lede">The requested Alderline page does not exist or may have moved.</p>
<div class="actions"><a class="button primary" href="/products">Continue shopping</a><a class="button secondary" href="/">Return home</a></div>
"""
        return HTMLResponse(html_page("Page not found", body), status_code=404)
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail}, headers=getattr(exc, "headers", None))


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = [json_safe(error) for error in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": errors, "message": "request validation failed"})


@app.get("/internal/metrics", include_in_schema=False)
def prometheus_metrics() -> PlainTextResponse:
    return PlainTextResponse(generate_latest(), media_type=CONTENT_TYPE_LATEST)


app.include_router(public.router)
app.include_router(admin.router)
