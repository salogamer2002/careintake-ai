"""FastAPI application factory: middleware, error envelope, routers, startup."""
from __future__ import annotations

import time
import uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import func, select
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.routes import api, public
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.db import Base, SessionLocal, engine
from app.models import Patient
from app.schemas import FieldValidationError
from app.services.patients import NotFound
from app.voice.vapi import router as vapi_router

configure_logging()
log = get_logger("app")

ERROR_CODES = {400: "BAD_REQUEST", 401: "UNAUTHORIZED", 403: "FORBIDDEN", 404: "NOT_FOUND",
               409: "CONFLICT", 422: "VALIDATION_ERROR", 429: "RATE_LIMITED", 500: "INTERNAL_ERROR"}


def error_response(status: int, message: str, details: list | None = None) -> JSONResponse:
    return JSONResponse(status_code=status, content={
        "data": None,
        "error": {"code": ERROR_CODES.get(status, "ERROR"), "message": message, "details": details or []},
    })


def seed(db) -> None:
    """Two clearly-fictional demo patients so the API isn't empty on first review."""
    if db.scalar(select(func.count()).select_from(Patient)):
        return
    now = datetime.now(timezone.utc)
    db.add_all([
        Patient(first_name="Jane", last_name="Doe", date_of_birth=date(1992, 3, 15), sex="Female",
                phone_number="2025550147", email="jane.doe@example.com", address_line_1="1600 Pennsylvania Ave NW",
                city="Washington", state="DC", zip_code="20500", insurance_provider="Aetna",
                insurance_member_id="W123456789", preferred_language="English",
                emergency_contact_name="John Doe", emergency_contact_phone="2025550199",
                source="seed", created_at=now - timedelta(days=3), updated_at=now - timedelta(days=3)),
        Patient(first_name="Carlos", last_name="Rivera", date_of_birth=date(1985, 11, 2), sex="Male",
                phone_number="3055550123", address_line_1="200 Biscayne Blvd", address_line_2="Apt 12B",
                city="Miami", state="FL", zip_code="33131", preferred_language="Spanish",
                source="seed", created_at=now - timedelta(days=1), updated_at=now - timedelta(days=1)),
    ])
    db.commit()
    log.info("seed.inserted", extra={"count": 2})


@asynccontextmanager
async def lifespan(_: FastAPI):
    # create_all is idempotent; for a 3-hour build it replaces a migration tool.
    # (Next step in README: Alembic for versioned migrations.)
    Base.metadata.create_all(engine)
    if get_settings().seed_demo_data:
        with SessionLocal() as db:
            seed(db)
    log.info("app.started", extra={"version": get_settings().app_version})
    yield


settings = get_settings()
app = FastAPI(
    title="CareIntake AI — Patient Registration API",
    version=settings.app_version,
    description=(
        "REST API behind the CareIntake voice agent. Every response uses the envelope "
        "`{\"data\": ..., \"error\": null}`. Patient data in this demo is fictional.\n\n"
        "Authenticate data endpoints with the `X-API-Key` header."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# ── Lightweight per-IP rate limit for mutating requests (no Redis needed at this scale)
_WINDOW, _LIMIT = 60.0, 120
_hits: dict[str, deque] = defaultdict(deque)


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    if request.method in ("POST", "PUT", "DELETE") and not request.url.path.startswith("/webhooks"):
        ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "?").split(",")[0]
        q, now = _hits[ip], time.monotonic()
        while q and now - q[0] > _WINDOW:
            q.popleft()
        if len(q) >= _LIMIT:
            return error_response(429, "Too many requests, slow down.")
        q.append(now)
    started = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    if request.url.path not in ("/health",):
        log.info("http.request", extra={"request_id": request_id, "method": request.method, "path": request.url.path,
                                        "status": response.status_code, "ms": round((time.perf_counter() - started) * 1000, 1)})
    return response


@app.exception_handler(FieldValidationError)
async def field_errors(_: Request, exc: FieldValidationError):
    return error_response(422, "Invalid patient information",
                          [{"field": f, "message": m} for f, m in exc.errors.items()])


@app.exception_handler(RequestValidationError)
async def request_errors(_: Request, exc: RequestValidationError):
    errs = exc.errors()
    if any(e.get("type") == "json_invalid" for e in errs):
        return error_response(400, "Malformed JSON body")
    details = [{"field": ".".join(str(p) for p in e.get("loc", [])[1:]) or None, "message": e.get("msg")} for e in errs]
    status = 400 if all(e.get("loc", [""])[0] in ("query", "path") for e in errs) else 422
    return error_response(status, "Invalid request", details)


@app.exception_handler(NotFound)
async def not_found(_: Request, exc: NotFound):
    return error_response(404, str(exc))


@app.exception_handler(StarletteHTTPException)
async def http_errors(_: Request, exc: StarletteHTTPException):
    return error_response(exc.status_code, str(exc.detail))


@app.exception_handler(Exception)
async def unhandled(_: Request, exc: Exception):
    log.exception("unhandled_error", extra={"error": type(exc).__name__})
    return error_response(500, "Something went wrong on our side.")


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/docs")


app.include_router(public)
app.include_router(api)
app.include_router(vapi_router)
