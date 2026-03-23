from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routers import schedule_adherence, trip_cancellation, survey

app = FastAPI(title="Customer Impact Scorecard API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:5174", "http://localhost:5175"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(schedule_adherence.router)
app.include_router(trip_cancellation.router)
app.include_router(survey.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
