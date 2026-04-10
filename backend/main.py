import os
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from routers import schedule_adherence, trip_cancellation, survey, buswise_metrics, ops_planning, historical_import, forecast
from routers import auth_router
from ops_db import init_ops_db
from auth import get_current_user
from db import set_query_user

app = FastAPI(title="Customer Impact Scorecard API")

# CORS
cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:5174,http://localhost:5175")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in cors_origins.split(",")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Public paths that don't require auth
PUBLIC_PATHS = {"/api/health", "/api/auth/config", "/api/auth/google", "/docs", "/openapi.json"}


@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    path = request.url.path

    # Skip auth for preflight, public paths, non-API routes, and ops-plan endpoints
    if request.method == "OPTIONS" or path in PUBLIC_PATHS or not path.startswith("/api/") or path.startswith("/api/ops-plan") or path.startswith("/api/forecast"):
        return await call_next(request)

    # Skip auth if no Google client ID configured (dev mode)
    if not os.getenv("GOOGLE_CLIENT_ID"):
        return await call_next(request)

    try:
        user = get_current_user(request)
        set_query_user(user.get("email", "unknown"))
    except Exception as e:
        return JSONResponse(status_code=401, content={"detail": str(e)})

    return await call_next(request)


# Routers
app.include_router(auth_router.router)
app.include_router(schedule_adherence.router)
app.include_router(trip_cancellation.router)
app.include_router(survey.router)
app.include_router(buswise_metrics.router)
app.include_router(ops_planning.router)
app.include_router(historical_import.router)
app.include_router(forecast.router)


@app.on_event("startup")
def startup():
    try:
        init_ops_db()
    except Exception as e:
        print(f"[ops-planning] DB init skipped: {e}")


@app.get("/api/health")
def health():
    return {"status": "ok"}
