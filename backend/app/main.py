from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import inspect, text

from app import models  # noqa: F401 - registers SQLAlchemy tables
from app.config import get_settings
from app.database import Base, engine
from app.ml.predict import initialize_model, model_status
from app.routes.auth import router as auth_router
from app.routes.scans import router as scans_router


settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Convenient for the local demo. Use schema migrations for deployments.
    Base.metadata.create_all(bind=engine)
    # Add the Phase 3 result fields to local Phase 2 databases without losing scans.
    scan_columns = {column["name"] for column in inspect(engine).get_columns("scans")}
    additions = {
        "recommendation_actions": "JSON",
        "prediction_mode": "VARCHAR(16) NOT NULL DEFAULT 'demo'",
        "is_confident": "BOOLEAN DEFAULT FALSE",
        "explanation": "TEXT",
    }
    with engine.begin() as connection:
        for name, sql_type in additions.items():
            if name not in scan_columns:
                connection.execute(text(f"ALTER TABLE scans ADD COLUMN {name} {sql_type}"))
    initialize_model()
    yield


app = FastAPI(
    title="Smart Agriculture Assistant API",
    version="0.1.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Cache-Control"] = "no-store"
    if settings.auth_cookie_secure:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "model": model_status()}


@app.exception_handler(Exception)
async def unexpected_error_handler(_, __: Exception):
    # Keep internal exception details out of browser responses.
    return JSONResponse(status_code=500, content={"detail": "Something went wrong. Please try again."})


app.include_router(auth_router)
app.include_router(scans_router)
